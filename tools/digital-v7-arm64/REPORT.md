# DeckLens digital-v7 — protocolo ARM64 en sombra: SUPERADO

Fecha: 2026-12-16 (Europe/Madrid). Producción intacta: `decklens:743fffe45eea`,
HTTP 200 (~0,02-0,04 s) antes y después. Sin merge, sin despliegue, sin
`candidate` en Oracle.

## Entradas

- Tres JPEG + `cases.json` publicados por Codex en el commit
  `439f933ce40053254f3a9551c1ca96ce70097db0`, descargados directamente de
  codeload en Oracle. SHA256 de los tres JPEG verificados byte a byte contra
  `cases.json` en local y en Oracle (coinciden).
- Release dorado `ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb`, descargado de
  codeload en Oracle.
- Snapshot read-only del catálogo de producción (copia lab previa, nunca el
  volumen vivo): hashes de assets en el JSON, `catalog.json` =
  `cce7fb8e…` (canónico conocido).
- Imagen ya instalada `decklens:743fffe45eea`, arquitectura arm64 verificada,
  `--pull=never`.

## Ejecución (exactamente MUSE-READONLY.md)

Contenedor desechable: `--network none --read-only --cpus=1 --memory=3g
--pids-limit=64 --cap-drop=ALL --security-opt=no-new-privileges`, montajes
release/catálogo/QA en solo lectura, timeout 180 s, `smoke.py` off vs shadow.
La conexión SSH se cortó durante la espera, pero el proceso remoto completó y
el JSON quedó escrito en Oracle; se recuperó y verificó después.

## Resultado (`digital-v7-shadow.json`)

| Caso | Dominio | Modo detectado | Propuestas lector | off ms | shadow ms |
|---|---|---|---|---|---|
| 1 (gold-pill) | digital | digital | **14** | 15.507 | 15.024 |
| 2 (negativo) | digital | digital | **0** | 5.182 | 5.198 |
| 3 (foto física) | photo | photo | **0** | 12.249 | 12.133 |

- Solo el caso dorado genera propuestas; negativo digital y foto: cero.
- Sombra idéntica a off: `smoke.py` aborta si la salida cambia más allá del
  campo diagnóstico `digitalQuantityV7`; no abortó. Ninguna cantidad cambia
  en sombra.
- Todas las propuestas son layout `pill` (el script aborta en caso contrario).
- Assets del catálogo congelados antes/después (verificado por el script).
- arch `aarch64`, Python 3.12.16, OpenCV 4.12.0, NumPy 2.2.6.
- RSS pico 1.517.832 KiB (~1,45 GiB) dentro del límite de 3 GB.
- Latencia smoke 1 CPU (no es una afirmación de latencia de producción):
  base p50 12.249 ms / p95 15.182 ms; shadow p50 12.133 ms / p95 14.735 ms.
  Sombra no añade coste medible frente a off en estos 3 casos.
- `base_exact: null`: sin etiquetas humanas en el manifest; esto mide
  compatibilidad de comportamiento, no reestablece precisión independiente.

## Recomendación de despliegue

Apto para el siguiente escalón, en este orden y con decisión de Andy en cada
paso:

1. Desplegar el release con `DECKLENS_DIGITAL_QUANTITY_V7=off` (lector ni se
   importa; comportamiento idéntico a main).
2. Pasar a `shadow` vigilado en producción: las cantidades no cambian, solo
   se registran propuestas; revisar que solo aparecen en layouts pill
   digitales y nunca en fotos.
3. `candidate` solo con evidencia de sombra suficiente y decisión explícita
   de Andy. Nunca activarlo por este smoke de 3 casos.

Rollback en cualquier escalón: flag a `off`/unset y redeploy del commit
anterior por el webhook habitual; sin cambios de datos ni de catálogo.

## Artefactos

- Oracle: `~/decklens-lab/benchmarks/digital-v7-shadow-2026-12-16/`
  (inputs.zip, release.zip, extraídos y `digital-v7-shadow.json`).
- Este directorio: JSON sanitizado, informe y HANDOFF-CODEX.md.
