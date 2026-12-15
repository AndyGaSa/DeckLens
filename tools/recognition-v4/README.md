# DeckLens Quantity V4 experimental

## Repetir con el banco congelado

No arranques la API. Usa los 37 JPEG de los 34 mazos ya congelados con el
cache Dot ampliado de 5.476 JPG y su misma huella, y el manifiesto combinado.
No añadas las fotos reservadas de Singapur/Alicante. El informe Oracle D usa
las mismas fotos pero **otro catálogo e índices ARM64**, por lo que su
número no se mezcla con la métrica de este runner.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
# CACHE, PHOTOS, MANIFEST y LOCK deben ser rutas absolutas.
# local-original-trace es un fichero nuevo, no un fichero de producción.
python tools/recognition-v2/bench.py _worker "$PWD" "$CACHE" "$PHOTOS" "$MANIFEST" \
  "$LOCK" all /qa/local-original-trace.json --trace
python tools/recognition-v4/compare_quantities.py --repo "$PWD" \
  --baseline /qa/local-original-trace.json --cache "$CACHE" \
  --photos "$PHOTOS" --out /qa/V4-result --jobs 3
```

Antes del primer comando quita todos los flags DECKLENS_* experimentales o
corre en un entorno limpio. El segundo los limpia y verifica hashes, recuenta
la base a partir de sus regiones y exige concordancia exacta. La etapa de
inferencia recibe regiones detectadas y la foto, nunca las listas esperadas,
las cuales entran solamente en puntuación posterior. Es replay de cantidad
sobre la misma detección, no una comparación de nuevos detectores.

A solo valida y rectifica el plano; no estima copias sin otra evidencia.
B/C/D se miden por separado y con el mismo límite de +1 para grupos bien
identificados. E agrega sumas observadas y suprime una región sólo como
contrafactual si la duplicación del mismo arte, posición y cantidad es
inequívoca; no crea nuevas localizaciones. La prueba BCD exige una línea
repetida y otra evidencia impresa concordante. La selección se decide sólo
en desarrollo sin regresiones, y no seleccionó ninguna. La app sólo expone
diagnóstico opt-in `DECKLENS_PHYSICAL_V4=shadow` o
`DECKLENS_DIGITAL_MULTIPLIER_V4=shadow`; los experimentos que cambian cantidades
existen sólo en este runner, no en la ruta productiva.

V4 prepara OCR ligero para x2/x3/x4 y dígitos en cuadrícula. La alternativa
de círculo detecta un marcador superpuesto al borde con forma y anclaje
repetidos. Se añadió después de la auditoría visual de la captura de
validación, se excluyó por diseño de la selección y se marca exploratoria,
no como resultado independiente. No se modificó el protocolo del test.

## Auditorías sin alterar los 34

- `quantity_panels.py` requiere `fase1-results.json`, `freeze.json`, la
  traza Dot V3 y sus fotos de hash idéntico. Muestra cifras reales de Oracle
  D pero líneas y polígonos de un diagnóstico Dot, **no** de Oracle.
- `ideal_crop_audit.py` umbral no aplica: recibe quads manuales sólo de
  desarrollo y verifica SHA antes de ordenar las artes; el código esperado
  se usa después de obtener el top 10. No inventa una zona del holdout.
- El ZIP de entrega contiene los paneles/recortes públicos de QA y trazas
  privadas de trabajo; no se copian JPEGs al repositorio, ni se preparan como
  datos de entrenamiento.

Ver [matriz completa](reports/matrix.csv) y [regresiones](reports/changes.csv),
[22 errores de Oracle D](reports/oracle-d-quantity-errors.csv) y
[recortes ideales](reports/ranked-crops.csv).
