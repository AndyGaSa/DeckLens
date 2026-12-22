# DeckLens on Azure Container Apps — target architecture and spec

Status: **Proposal (design only)**. No infrastructure or code changes are included.
Scope: decide whether to split the web/API from background workers, and define the target
topology, scaling, networking, config, storage, observability, CI/CD and migration.

## 0. Target in one page

**Principle: pay only while scanning.** Everything that is not a user-facing page scales to zero.

| Layer | Choice | Why it is scalable and cheap |
| --- | --- | --- |
| Web + API | Container App, external HTTPS, HTTP scaler, small (0.5 vCPU/1 GiB) | Cheap always-on (or min 0 in staging); scans no longer size it. |
| Scan workers | Container App, **KEDA `azure-queue` scaler**, min 0 → max N, 1 scan per replica | Scale-out is queue-driven and linear; zero cost when the queue is empty; `maxReplicas` is a hard cost cap. |
| Background jobs | Container Apps **Jobs** (cron/manual) | Billed only for run time; replace always-on threads. |
| Work buffer | Azure **Storage Queue** (+ poison queue) | Pennies per million ops; native KEDA support; no broker to run. |
| Objects | Azure **Blob** (uploads, results, catalog) with lifecycle TTL | Cheapest durable store; TTL caps storage growth and privacy exposure. |
| Relational state | Small managed DB (see §8 options) | Replaces node-local SQLite so replicas share state. |
| Immutable assets | FAISS index, models, `.npz` **baked into the image** | No runtime download or file share on the hot path. |
| Identity/secrets | Managed identities + RBAC, Key Vault only if needed | No keys to rotate. |
| Observability | Log Analytics + App Insights, capped retention/sampling | Queue age and scan latency drive scaling and alerts. |

Cost shape: fixed floor ≈ API min replica + DB + ACR + storage; variable cost ≈
scan-seconds × worker size. See §10b.

## 1. Current state (as inspected)

| Aspect | Today |
| --- | --- |
| Packaging | One image (`Dockerfile`: `python:3.12-slim` + tesseract, curl, OpenCV, FAISS, numpy, zxing-cpp). `prepare.py` runs at build time; `bootstrap.py` runs at start only if `cache/local.ivf` is missing. |
| Process | One `uvicorn app:app` (`run.sh`), one worker, port 3000. FastAPI serves UI (`static/`), JSON API and the scanner. |
| Deployment | `infra/main.bicep`: ACR + user-assigned pull identity + one managed environment + **one external Container App** (1 vCPU / 2 GiB, HTTP scale rule 20 concurrent, min 0/1, max 2). `.github/workflows/ci-cd.yml`: test → bicep build → `az acr build` → deploy. No volume, secrets, Log Analytics wiring or health probes. |
| Foreground CPU work | `POST /api/scan` is **synchronous**: it holds the request while `vision`/`geometry`/`refine`/OCR (tesseract subprocess) run. In-process admission control: `workers = Semaphore(1)`, `capacity = Semaphore(3)`, 45 s wait → HTTP 429. |
| In-process background work (started in `lifespan`) | `regional.start()` (thread populating `cache/regional-v*`); `idle_training.start()` (thread spawning `python -m idle_training --one`, ≤95 s, only after 180 s without foreground traffic, gated on load/cgroup memory/disk, `flock` on `cache/.idle-training.lock`); `catalog_sync.start()` (hourly thread downloading card art to `cache/card-updates`). The last two are auto-enabled when `HOST=0.0.0.0`. |
| Outbound IO | `curl` to X mirrors (FxTwitter/VxTwitter), GumGum, OPTCG API, Bandai CDN. |
| State | All under `./cache` on local disk: FAISS index and card art (built by `prepare.py`), `posts/`, scan result JSON, `recent.json`, `meta.json`, and **SQLite** DBs (`learning-v1`, `community-v1`, `activity-v1`, `idle-training-v1`). Model/index `.npz` files are in the image. |
| Auth | None; single-user/local assumptions (`app.py` docstring). |
| Key constraint | The app is stateful and coupled to local FS + SQLite + per-process semaphores. Scaling past one replica today yields divergent caches/DBs and per-replica (not global) admission control. |

## 2. Is a split justified? — Decision

**Yes, into three roles, not microservice sprawl.** Same codebase and image, different
entrypoints and resource profiles.

1. **Opposite scaling profiles.** UI/API calls are cheap and bursty; scans are CPU-bound
   (seconds to tens of seconds, GB of RAM). The scanner currently dictates the container
   size that the static UI and light endpoints also pay for.
2. **Background work competes with foreground latency.** Idle training and catalog sync
   already self-throttle by sniffing load and cgroup memory — a workaround for sharing a
   process. As Container Apps **Jobs** they get a schedule, hard timeout and no heuristics.
3. **Scale-to-zero correctness.** Threads in a web replica do not run at min 0 and die on
   scale-in; Jobs have an explicit lifecycle.
4. **Multi-replica safety.** `Semaphore` and `flock` are replica-local; a queue gives global
   concurrency control (`maxReplicas` × one message per replica).
5. **Independent failure/release domains.** A scanner OOM must not take down the UI or
   history endpoints.

Not split: `catalog`, `art`, `card`, `profile`, `feed`, `activity` endpoints (light, IO-bound)
stay in the API. Do **not** split the scanner into per-algorithm services: `vision`,
`geometry`, `strips`, `refine`… are one tightly coupled pipeline; image-in/result-out is the
only sensible seam.

| Option | Verdict |
| --- | --- |
| Keep single app, `maxReplicas: 1` | Valid for single-user use; caps throughput, keeps coupling. Phase 0 fallback. |
| Single app + sidecar worker | Shares lifecycle and scale; no queue-based scaling. Rejected. |
| Separate static-UI hosting | ~14 static files; optional later, not needed now. |
| **Web+API app, scan-worker app, scheduled Jobs** | **Chosen.** |

## 3. Target topology

```mermaid
flowchart LR
  U[Browser] -->|HTTPS| API[decklens-api<br/>external ingress<br/>FastAPI + static UI]
  API -->|enqueue| Q[(Storage Queue<br/>scan-requests)]
  API --> B[(Blob: uploads, results, catalog)]
  API --> DB[(PostgreSQL Flexible<br/>learning, community, activity)]
  Q -->|KEDA azure-queue| W[decklens-scan<br/>no ingress]
  W --> B
  W --> DB
  J1[job-catalog-sync<br/>cron] --> B
  J2[job-idle-training<br/>cron] --> DB
  J3[job-prepare<br/>manual] --> B
  ACR[(ACR)] -.pull via MI.-> API
  API & W & J1 & J2 -.-> AI[Log Analytics + App Insights]
```

| Component | Type | Entry point | Ingress | Resources (initial, tune) | Scale |
| --- | --- | --- | --- | --- | --- |
| `decklens-api` | Container App | `uvicorn app:app` (scan handler enqueues) | External, HTTPS only, port 3000 | 0.5 vCPU / 1 GiB | HTTP 50 concurrent; min 1 prod / 0 staging; max 5 |
| `decklens-scan` | Container App | `python -m worker` (new; loops on queue, calls existing scan pipeline) | **None** | 2 vCPU / 4 GiB | KEDA `azure-queue`, min 0, max 8 |
| `job-catalog-sync` | Job (schedule) | `python -m catalog_sync --once` (new flag) | None | 0.5 vCPU / 1 GiB | `0 * * * *`, timeout 15 min |
| `job-idle-training` | Job (schedule) | `python -m idle_training --one` (exists) | None | 1 vCPU / 2 GiB | `*/30 * * * *`, timeout 5 min, parallelism 1; exits early if scan queue is non-empty |
| `job-prepare` | Job (manual) | `python prepare.py` | None | 2 vCPU / 4 GiB | Triggered by pipeline for card-data/index refresh |

One image (`decklens:${sha}`) serves all five; `command` differs. A slimmer API image (no
OpenCV/FAISS/tesseract) is possible later once `app.py` lazily imports `vision` (it imports
it at module load today).

## 4. Scan request flow

Modes via `DECKLENS_SCAN_MODE`:

- `inline` (default during migration, local dev, rollback): API runs the scan as today with
  the local semaphores.
- `queued` (target):
  1. `POST /api/scan` validates size/type, stores upload to Blob `uploads/{scanId}`, enqueues
     `{schemaVersion, scanId, mode, key, traceparent}`, returns `202 {scanId}`.
  2. Worker dequeues (visibility timeout ≥ max scan time + margin, ~180 s), runs the
     pipeline, writes `results/{scanId}.json`, then deletes the message. After 3 dequeues
     the message moves to `scan-requests-poison`.
  3. Client polls `GET /api/scan/{scanId}` (200 result / 202 pending / 404 expired).
  4. `learning.record_scan` and `metrics.record` run in the worker after the result is saved.
  5. Blob lifecycle: delete `uploads/` after 24 h, `results/` after 7 days (user photos).

Backpressure: API returns 429 when queue depth exceeds a threshold (e.g. 20), replacing
the per-process 45 s semaphore wait. The only user-visible contract change is 202 +
polling in `static/app.js`.

## 5. Scaling rules

| App | Trigger | Settings |
| --- | --- | --- |
| API | HTTP concurrency | `concurrentRequests: 50`; min 1 (prod) / 0 (staging); max 5 |
| Scan worker | KEDA `azure-queue`, managed-identity auth | `queueName: scan-requests`, `queueLength: 1` (one scan per replica, no in-replica contention), `activationQueueLength: 0`, min 0 (set 1 in prod if cold start hurts p95), max 8, `pollingInterval: 5`, `cooldownPeriod: 120` |
| Jobs | Cron | Idempotent; Blob lease replaces `flock` |

Max replicas bound both cost and concurrency. Size from measurements, not guesses: per-scan
CPU/RSS via `lab/run.py` (`lab/baselines/docker-main.json`), `OPENBLAS_NUM_THREADS` /
`OMP_THREAD_LIMIT` per vCPU count, FAISS index load time and memory.

## 6. Ingress and inter-service communication

- Only `decklens-api` has ingress: external, HTTPS-only (`allowInsecure: false`). Enforce a
  multipart size cap (~12 MB) in the app and add IP/rate restrictions (Azure Front Door +
  WAF recommended for `/api/scan` and `/api/post`, since the app has no auth).
- Workers and jobs have **no ingress**; they talk only through Queue + Blob + PostgreSQL.
  No service-to-service HTTP means no internal DNS/mTLS to manage.
- Custom domain + managed certificate on the API when a domain exists.
- Egress to X mirrors, GumGum, OPTCG, Bandai over default outbound. X mirrors rate-limit by
  IP (`sources.py` already handles 429); add a NAT gateway or centralise fetching in one
  job only if 429s rise with multiple replicas.
- One managed environment per stage (consumption profile). VNet integration only if
  Postgres/Storage move to private endpoints.

## 7. Configuration and secrets

- The ~20 `DECKLENS_*` feature flags (`DECKLENS_STACK_CNN`, `DECKLENS_PHOTO_FUSION`, …) are set
  **identically** on worker and jobs from one Bicep variable block. `idle_training` hashes
  them to version quality results, so drift corrupts tracking. The API needs them only in
  `inline` mode.
- Replace the `HOST=0.0.0.0` heuristic with explicit `DECKLENS_ROLE=api|scan|job|inline`.
  `lifespan` starts `regional`/`idle_training`/`catalog_sync` threads only for `inline`.
- No app secrets exist today. New ones (DB connection, App Insights connection string) live
  in Key Vault, referenced through Container Apps secrets via managed identity. Prefer
  **Entra auth** for Postgres and Storage so no keys or passwords exist; KEDA's queue scaler
  authenticates with the same identity.
- Identities (least privilege, RBAC): existing ACR-pull identity plus `id-api` (Blob RW,
  Queue send, DB), `id-scan` (Queue message processor, Blob RW, DB), `id-jobs` (Blob RW
  catalog, DB).

## 8. State, storage and queues

| Today (`cache/…`) | Target | Notes |
| --- | --- | --- |
| FAISS index, `print_index`, model, `.npz` | Baked into image (as today) | Read-only; cold start independent of network. |
| Card art, `card-updates/`, `regional-v*` | Blob `catalog` (written by jobs) + local ephemeral copy synced at start | `catalog_sync` writes via Blob SDK; workers read a manifest. |
| `posts/`, `{scan_key}.json`, `recent.json`, `meta.json` | Blob (`results`, `posts`) with TTL | Small storage adapter (filesystem impl for local dev) replacing `Path("cache/…")` in `app.py`/`sources.py`. |
| SQLite: `learning`, `community`, `activity`, `idle-training` | **PostgreSQL Flexible Server (Burstable)** | SQLite on Azure Files has unreliable locking and cannot be shared across replicas. Tables are created inline (`CREATE TABLE IF NOT EXISTS`), so a DB adapter port is mechanical. |
| `.idle-training.lock` (`flock`) | Blob lease or Postgres advisory lock | Job `parallelism 1` + lease. |
| In-memory LRUs (`full_art`, X photo cache) | Keep per replica | Pure caches. |

Storage account: Standard (ZRS optional), no public blob access, soft delete, TLS 1.2;
queues `scan-requests` and `scan-requests-poison`.

Interim (Phases 0–1): Azure Files share at `/app/cache` + SQLite with `maxReplicas: 1`
(single writer). Acceptable only until Phase 2; the DB move is the prerequisite for scale-out.

## 9. Observability

- One Log Analytics workspace + workspace-based Application Insights, wired through the
  environment's `appLogsConfiguration` (absent today).
- JSON logs with `scanId`, `role`, `release` (reuse `build_id()`). OpenTelemetry
  (`azure-monitor-opentelemetry`) for FastAPI + outbound HTTP; propagate trace context
  through the queue message so API→worker is one trace.
- Alerts: oldest-message age / queue depth (primary SLO signal), scan duration p50/p95,
  429/503 rate, worker OOM/restarts, job failures, poison queue > 0, Postgres CPU/connections.
- Probes: new `GET /healthz` (liveness) and `GET /readyz` (index loaded) on the API with a
  startup probe tolerant of index load; worker restarts on crash.
- `/api/stats` and `/api/activity` remain product analytics, separate from ops telemetry.

## 10. CI/CD and image build

Keep the current shape (test → bicep validate → `az acr build` → deploy) and extend:

1. **One image**, `decklens:${sha}`; per-app `command` override. Optional `--target`
   multi-stage API/worker images later.
2. Split Bicep into modules: `env` (environment, Log Analytics, App Insights), `data`
   (Storage, queues, Postgres, Key Vault, identities/RBAC), `apps` (api, scan, jobs). Add
   `what-if` on PRs.
3. Deploy order: data → apps. API uses multiple-revision mode: new revision at 0%, smoke test
   (`/healthz`, a fixture scan on staging), then shift traffic. Production from `main`;
   staging via `workflow_dispatch` (unchanged).
4. Rollback: shift API traffic to the prior revision; redeploy the prior tag for worker/jobs.
   Queue messages carry `schemaVersion` so old and new workers coexist during rollout.
5. Index/card refresh runs as `job-prepare`, not at container start (`bootstrap.py` remains
   for local use).
6. Cost guardrails: staging min 0, worker max capped, Postgres Burstable, ACR Basic,
   30-day log retention.

## 10b. Cost model and levers

Billing model (Container Apps consumption plan; **verify current prices and free grants in
the Azure pricing calculator before committing**): per-second vCPU and GiB while replicas are
active, a lower "idle" rate for warm-but-idle replicas, per-request charge, and a monthly free
grant. Jobs and scale-to-zero replicas cost nothing when not running.

Estimator: `monthly worker cost ≈ scans/month × avg scan seconds × (vCPU × vCPU-rate + GiB × GiB-rate)`.
Fill with measured scan seconds from Phase 0 (`lab/run.py`); a 2 vCPU/4 GiB replica running
15 s per scan is the working assumption to validate.

Levers, in order of impact:

1. **Workers min 0** (accept cold start) or min 1 only in prod; staging always min 0.
2. **Right-size worker** from measurement; fewer vCPUs × longer is not cheaper if the pipeline
   already runs `OMP_THREAD_LIMIT=1–2` — benchmark 1, 2 and 4 vCPU.
3. **Cap `maxReplicas`** (hard cost ceiling) and bound queue depth (429 above threshold).
4. **Jobs not threads**: idle training/catalog sync run minutes per day instead of 24/7 headroom.
5. **Database floor**: Postgres Flexible Burstable (stoppable in staging) is the fixed-cost
   item. Cheaper alternatives if data stays tiny: Azure SQL serverless with auto-pause, or
   Table Storage for the append-only activity/learning tables. Decide in Phase 2 after
   inspecting query patterns.
6. **Storage hygiene**: lifecycle TTL on uploads/results, cool tier for old catalog art,
   LRS (not GRS) unless DR is required.
7. **Telemetry**: sampling, 30-day retention, avoid logging image payloads.
8. **Image**: slim API image and cached ACR layers reduce cold start and thus replica-seconds.
9. **Dedicated workload profile** only if sustained load makes reserved vCPU cheaper than
   consumption; not expected at current scale.

## 11. Migration path

Each phase ships independently and is reversible.

| Phase | Change | Exit criteria |
| --- | --- | --- |
| 0. Baseline | Log Analytics/App Insights, `/healthz` + `/readyz`, `DECKLENS_ROLE`, pin `maxReplicas: 1`; record per-scan CPU/memory (`lab/run.py`) to size workers. | Telemetry visible; sizing recorded. |
| 1. Extract jobs | `catalog_sync --once`; scheduled Jobs for catalog sync and idle training; disable in-process threads in the web app; Azure Files `/app/cache` stopgap. | Jobs run on schedule; web has no background threads; scan latency unaffected by background work. |
| 2. Externalise state | Storage + DB adapters; migrate the four SQLite DBs to Postgres; Blob lease replaces `flock`. | API runs >1 replica with consistent results. |
| 3. Queued scans | Storage Queue, `worker` entrypoint, `/api/scan` 202 + polling, UI update; `queued` on staging then prod. | p95 scan latency within target (set after Phase 0); no lost scans under replica-kill test; empty poison queue. |
| 4. Scale and harden | KEDA on worker, API scale-out, per-role identities, Front Door/WAF, alerts, optional slim API image. | Load test passes; alerts verified. |

Rollback at any phase: `DECKLENS_SCAN_MODE=inline`, `DECKLENS_ROLE=inline`, previous revision.

## 12. Risks and open questions

| # | Item | Default assumption |
| --- | --- | --- |
| 1 | Scan UX changes from sync to async polling. | Acceptable; `inline` mode kept as fallback. Needs product sign-off. |
| 2 | No auth with a public ingress; scans cost CPU. | Anonymous use with Front Door rate limiting; add auth before wide scale-out if required. |
| 3 | Worker cold start (image pull + FAISS load) at min 0. | Measure; min 1 in prod if unacceptable. |
| 4 | Database choice (Postgres vs Azure SQL). | PostgreSQL Flexible; data is small and relational. |
| 5 | X mirror rate limits amplified by replicas. | Centralise outbound fetching if observed. |
| 6 | Large single image slows API scale-out. | Accept initially; slim image in Phase 4. |
| 7 | Retention of uploaded photos and learning data. | 24 h uploads / 7 d results assumed; confirm policy. |
| 8 | Single region, no DR. | Acceptable for current scope. |

## 13. Out of scope

Implementing Bicep/pipeline/code changes, auth design, multi-region, CDN/Static Web Apps
hosting for the UI.
