# DeckLens digital-v7 — protocolo MUSE-READONLY ca267a55: BLOQUEADO (sin ejecutar smoke)

Fecha: 2026-12-16 (Europe/Madrid). Producción intacta: decklens:743fffe45eea, HTTP 200 (~0.02 s) antes, durante y después. Ningún contenedor lab activo al cerrar.

## Cambio de protocolo aplicado
La tarea inicial (matriz completa con candidate en laboratorio) fue detenida por orden STOP antes de completarse: se mató el orquestador y se eliminaron los 2 contenedores lab (2 shards × 1 CPU/2 GB). Solo llegó a escanearse parcialmente main-off (18/31 casos referenciados, sin fichero de resultados completo). **Candidate nunca se ejecutó en Oracle. Shadow tampoco.** No se hizo benchmark completo ni reintentos.

## Bloqueo exacto: falta el caso gold-pill conocido
El protocolo `tools/digital-release/MUSE-READONLY.md` (ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb) exige 3 imágenes públicas de desarrollo conocidas: 1 gold-pill, 1 negativo plano/círculo oscuro, 1 foto física, con manifest `cases.json` (staged/image_sha256/domain) y smoke.py off vs shadow en contenedor desechable (network none, read-only, 1 CPU, 3 GB, pids 64, cap-drop ALL, pull=never, timeout 180 s, snapshot RO de catálogo).

En el QA de Oracle no hay ninguna imagen gold-pill identificable como conocida:
- Búsqueda textual en `~/decklens-lab` (md/json/py/txt/csv, excluyendo el tarball release): ninguna etiqueta gold-pill/dark-circle/plain; solo coincidencias "pillow".
- Conjuntos conocidos: dot-references 28 (17 independientes + 11 curated de examples.py), manifest34 con 31 fotos presentes (unión referenciada = 31, sin conflictos de expected), cases.json localizado solo en fase1-v4 (6 casos, sin etiquetas de layout). El manifest golden de 14 casos (12 digitales + 2 fotos) no está en el repo ni en Oracle.
- Clasificación visual (contact sheet, sin escaneos) de las únicas imágenes digitales conocidas: las 4 curated digitales de examples.py + las 2 digitales etiquetadas en manifest34. Resultado: 4 con círculo oscuro de cantidad, 1 plana sin badges de cantidad (copias repetidas), 1 con círculo rojo, 0 gold-pill (rectángulo dorado ×N). La foto física sí existe (tabletop etiquetada en manifest34 y fotos curated), y el negativo también, pero sin positivo gold-pill el smoke no puede cumplir el protocolo.
- Entre las 88 fotos QA119 sin referencia podría haber alguna gold-pill, pero no es "conocida": seleccionarla exigiría inspeccionar/escanear el conjunto, es decir, inventar la selección, prohibido por la tarea.

Por tanto no se creó cases.json, no se ejecutó smoke.py y no hay JSON sanitizado p50/p95/RSS/propuestas que reportar. Ejecutar solo negativo+foto no satisfaría el protocolo.

## Verificaciones read-only hechas
- Release ca267a5 = ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb; main 743fffe = 743fffe45eea95a78176c25b9c96233667c23ff0 (GitHub API). Diff: solo vision.py (hook), digital_quantity_v7.py, tests/test_digital_quantity_v7.py, HANDOFF y tools/digital-release; requirements y Dockerfile idénticos.
- Imagen instalada decklens:743fffe45eea: arch arm64, pull=never viable.
- Snapshot catálogo producción: 5.476 JPG; copia en lab con hardlinks rotos (inode distinto, nlink=1, 697 MB) y hashes de catalog.json/index.npz/local.ivf/points.npz/model.onnx coincidentes con los esperados. Nunca se montó el volumen vivo decklens-data ni el snapshot en RW.
- Producción: HTTP 200 en todas las comprobaciones (~0.02-0.03 s), contenedor decklens sin tocar (2 CPU/4 GB, ~0.1 % CPU en reposo).

## Artefactos
- Oracle: `~/decklens-lab/benchmarks/digital-v7-validation-2026-12-16/` (src tarballs main/release, work/catalog-copy, data datasets, logs parciales main-off, contact sheet de clasificación visual). Sin resultados candidate/shadow.
- Local: este informe y scripts runner/orchestrate/aggregate/api_test en `~/workspace/decklens/digital-v7-validation/` (no ejecutados salvo la parte main-off parcial detenida).

## Qué falta para desbloquear
Que Dot/Andy aporten el manifest de 3 casos conocidos (o al menos la imagen gold-pill pública de desarrollo con su sha256 y domain), para montar cases.json y ejecutar exactamente el comando de MUSE-READONLY una sola vez.
