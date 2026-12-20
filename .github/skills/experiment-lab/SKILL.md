---
name: experiment-lab
description: Run hypothesis-driven experiments on DeckLens. Implement one change, benchmark it against a baseline on accuracy, latency, CPU, memory and cost, and decide reproducibly. Use when asked to try, test or optimize something in the scanner.
---

# Experiment lab

Harness: `lab/run.py` (measure), `lab/compare.py` (verdict), `lab/experiments/TEMPLATE.md` (log).

## Protocol
1. **Hypothesis.** Copy the template to `lab/experiments/<date>-<name>.md`. State one change, the expected effect per axis and the acceptable limits, before coding.
2. **Baseline.** On the unchanged commit, run `lab/run.py --name baseline`. Save it to `lab/baselines/<name>.json` (tracked). Reuse an existing baseline only if the fingerprint still matches.
3. **Implement** one change on its own branch or worktree. Keep it minimal.
4. **Measure** the candidate with the same command, in the same environment.
5. **Compare** with `lab/compare.py`. Exit 0 = improved or neutral, 1 = regressed or trade-off, 2 = not comparable.
6. **Decide and log.** Accept, reject or iterate, and write the results into the experiment file. Rejected experiments stay in the log.
7. If accepted, run `python -m unittest discover tests` and update the README numbers when they change.

## Rules
- Run in Docker for reproducibility (the reference environment):
  `docker run --rm --cpus 2 --memory 4g -v "${PWD}:/app" -v decklens-data:/app/cache -e LAB_IMAGE=decklens --entrypoint python decklens lab/run.py --name <n> --hypothesis "<h>"`
  Native Windows is slower and less accurate (no DejaVu fonts, Tesseract must be on PATH, set `PYTHONUTF8=1`).
- Never compare runs from different machines, CPU limits, fixtures or catalogs. compare.py rejects them with exit 2.
- One variable per experiment. Do not tune on the fixtures only; check the degraded variants (`1280:72`, `1024:65`).
- Any per-fixture regression blocks acceptance even if the totals improve.
- A trade-off (more accurate but slower or larger) needs a human decision.
- Time noise: use `--repeats 5` or more; changes under 10% count as noise.
- Cost: pass `--cpu-usd-per-hour` to estimate cost per 1000 scans. GPU presence is recorded but the scanner runs on CPU.
- Do not commit `cache/` or `lab/runs/`. Run `git checkout -- benchmark.json` if `benchmark.py` was run.
- Use `DECKLENS_LEARNING_DB` to isolate learning state when testing the app.
