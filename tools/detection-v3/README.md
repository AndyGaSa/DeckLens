# DeckLens V3 · auditoría de regiones

Rama de experimentación desde Detection V2 d2ede2e. El motor actual sigue
mandando. DECKLENS_QUAD_V3=shadow activa solo diagnósticos; quitar la variable
desactiva todo. No cambia cantidades, no agrega cartas y no habilita
recopilación. El OCR opcional requiere Tesseract local y tiene un presupuesto
máximo de tres llamadas acotadas por foto. Una segunda propuesta requiere
contornos y apoyo de bordes, ortogonalidad/aspecto, baja superposición con SIFT,
candidatos visuales y color compatible con un líder ya leído; si no hay prueba
suficiente el resultado es un rechazo rastreable. La alternativa neuronal aún
no se integra con el scanner.

## Prueba de 34 mazos sin tocar producción

Dos worktrees limpios. BASE_CACHE, PHOTOS, MANIFEST y LOCK deben apuntar al
mismo snapshot ampliado de 5.476 JPG, sin rutas ni fotos privadas. Mantén fuera
del cache de trabajo los nuevos holdouts. Desde esta rama con las dependencias
de DeckLens instaladas:

```sh
BASE="$(mktemp -d)"
git worktree add --detach "$BASE/base" d2ede2e
git worktree add --detach "$BASE/experiment" HEAD
python tools/recognition-v2/bench.py compare --baseline "$BASE/base" \
  --candidate "$BASE/experiment" --cache "$BASE_CACHE" --photos "$PHOTOS" \
  --manifest "$MANIFEST" --lock "$LOCK" --out "$BASE/ab" --trace \
  --candidate-setting DECKLENS_QUAD_V3=shadow \
  --candidate-setting DECKLENS_QUAD_V3_OCR=1
python tools/detection-v3/summarize_shadow.py --before "$BASE/ab/before.json" \
  --shadow "$BASE/ab/after.json" --out "$BASE/report"
```

Para aislar solo el coste marginal usando una corrida A ya guardada:
`replay_shadow_regions.py --repo . --baseline /qa/before.json --cache "$BASE_CACHE" --photos "$PHOTOS" --out /qa/replay.json --ocr`.
No confundir esa repetición con el scanner completo. El candidato conserva
sus coordenadas normalizadas después de orientar; para preparar anotaciones
del original, usar annotation_proposals.py, que liga los quads al SHA.

## Precisión de regiones y partición

El piloto `reports/public-region-review.jsonl` tiene 3 imágenes y 46 quads
revisados visualmente por agentes (no por personas), sin autorización de
entrenamiento. Sólo sirve como diagnóstico de desarrollo. Define una cara
frontal por grupo visible, no una caja con todas las copias tapadas. No se
publican las fotos. En la prueba A/B raw se exige emparejamiento uno a uno
por IoU: las detecciones duplicadas no cuentan como dos aciertos. Para
calcular precisión de regiones hace falta una foto revisada exhaustivamente;
una lista correcta por sí sola no acredita posiciones. Un rol premio/DON
es una carta para el detector genérico, pero no para el mazo exportado.

```sh
python tools/detection-v3/region_benchmark.py --repo . --cache "$BASE_CACHE" \
  --photos "$PHOTOS" --annotations tools/detection-v3/reports/public-region-review.jsonl \
  --allow-agent-reviewed --out "$BASE/pilot"
```

Sin `--allow-agent-reviewed` exige etiquetas verificadas por personas.
El segundo holdout queda reservado sin puntuación y fuera de cualquier
ajuste: ver provenance en `reports/holdout-reservation.json`. No usar un
post público como permiso para almacenar o entrenar. Ver [anotador y
consentimiento](ANNOTATION.md) y [recetas ONNX](TEST-DETECTORS.md).
