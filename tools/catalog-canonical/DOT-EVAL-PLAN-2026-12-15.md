# Dot vs main — benchmark emparejado Oracle lab (preparado, sin ejecutar la rama)

Fecha preparación: 2026-12-15 ~17:15 CET. Producción no modificada.

## Estado verificado en Oracle (lab aislado)

- Host `homelab-oracle`, aarch64. Load 0.16–0.20, MemAvailable ~17,6 GB,
  disco 122 GB libres: guardas holgadas (load < 3,2 y MemAvailable > 4 GiB).
- Producción: contenedor `decklens` imagen `decklens:743fffe45eea`, Up 2 h,
  sin tocar. Checkout lab main: `743fffe45eea95a78176c25b9c96233667c23ff0`, limpio.
- Scripts en `~/decklens-lab/benchmarks/dot-eval/` en Oracle, SHA256 idénticos
  a los de esta carpeta: `dot-eval-oracle.sh` `7d088c9c…`,
  `dot-benchmark.py` `679a4285…`, `dot-references.json` `a7f8111d…`.
- Referencias: 28 fotos (17 independent + 11 curated), las 28 presentes en
  `~/decklens-launch-qa-src/tools/launch-qa/run/cache/posts/`, 0 ausentes.
- **CHECK_ONLY ejecutado y OK** (2026-12-15): los 10 hashes coinciden con
  `EXPECTED_SHA256` de `dot-benchmark.py` (catalog.json `cce7fb8e…`,
  index.npz `fd42cc88…`, local.ivf `4bf329dd…`, points.npz `7b1b6ed6…`,
  model.onnx `c1c51358…`, 5 regionales incl. ST32-001_p1 `83f91ade…`),
  `cards_jpg=5476`, arch aarch64.

## Bloqueo 1: la rama se movió

Checkout clonado solo en el lab: `~/decklens-lab/src/recognition-v2`
(rama `feature/recognition-v2`, limpio, 7,6 MB), pero su punta ya es
`7112acc2227659f5fe8595f22ad86d12d689a508`
("Report frozen 34-deck benchmark and audit omitted cards", 2026-12-15 15:41 +0100),
no el candidato esperado
`1572c0712c5ab3909a0b22a035c7140e94ab6055`.
Tal cual, `dot-eval-oracle.sh` aborta por diseño (commit != esperado).
Hay que elegir, explícitamente:

- **A (recomendado para comparar con QA34/HANDOFF): fijar 1572c07**
  en el checkout del lab (detached), o
- **B: evaluar la punta nueva 7112acc** pasando `EXPECTED_COMMIT=` con ese SHA.

## Bloqueo 2: aprobación para ejecutar el código de la rama

Al clonar saltó un aviso de riesgo de ejecución sobre ese contenido:
ejecutar/importar su código (aunque sea en Docker `--network none`,
2 CPU / 6 GB, catálogo read-only) requiere aprobación explícita de Andy.
Sin esa aprobación no se ha corrido ni el benchmark Dot ni el control main.

## Comando exacto cuando se apruebe (opción A)

```sh
~/workspace/decklens/bench-oracle.sh \
  'git -C ~/decklens-lab/src/recognition-v2 checkout --detach 1572c0712c5ab3909a0b22a035c7140e94ab6055'
~/workspace/decklens/bench-oracle.sh \
  'RUN_MAIN=1 sh ~/decklens-lab/benchmarks/dot-eval/dot-eval-oracle.sh'
```

Opción B: sustituir el segundo comando por
`RUN_MAIN=1 EXPECTED_COMMIT=7112acc2227659f5fe8595f22ad86d12d689a508 sh ~/decklens-lab/benchmarks/dot-eval/dot-eval-oracle.sh`
(sin el checkout detached).

## Qué corre y garantías

- Secuencial: primero main (`~/decklens-lab/src/main`), luego Dot; mismas
  28 fotos, mismo catálogo de producción 5.476 bind **read-only** en `/ref`
  (symlinks en `/work/cache`, incluido `regional-v1`), hashes verificados
  antes de escanear, sin reconstruir índice.
- Docker `--network none --cpus=2 --memory=6g --pids-limit=128
  --cap-drop=ALL --security-opt no-new-privileges`, imagen
  `decklens:743fffe45eea`, `DECKLENS_IDLE_WORKER=0`, sin flags experimentales
  (el runner aborta si alguno viene activo), sin instalar/importar ONNX
  Runtime (aborta si aparece en `sys.modules`).
- Guardas previas en el script: load1 < 3,2, MemAvailable > 4 GiB, aarch64,
  checkout limpio y commit exacto; si no, aborta sin escanear.
- Cada etiqueta: 28 fotos × 2 pipelines (A=`vision.analyze`, B=`app.read()`)
  = 56 escaneos; total emparejado 112.

## Salida y comparación a reportar

- `~/decklens-lab/benchmarks/dot-eval/out-main-743fffe45eea95a78176c25b9c96233667c23ff0/result.json`
- `~/decklens-lab/benchmarks/dot-eval/out-dot-<commit-elegido>/result.json`
- Comparar `manifest.summary` (A/B × independent/curated/all), flips de
  exactitud foto a foto main↔Dot, `differences` por foto y `elapsed_s`.
  Referencia previa main (repro present): A 19/28, B 19/28.
