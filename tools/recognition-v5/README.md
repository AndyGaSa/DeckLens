# Recognition V5 · protocolo

Investigación local. Ningún cambio en runtime, despliegue, recopilación ni
entrenamiento con predicciones. Se reserva por completo el par independiente
de V3; los 34 casos históricos son un banco de regresión, no un banco nuevo.

Preflight sin imágenes (verifica la implementación y la configuración):

```sh
python tools/recognition-v5/check_freeze.py
```

Antes de reproducir V4 o cambiar el catálogo en una **copia separada**,
verifica el banco Dot de partida. Las variables apuntan al manifiesto,
lock, cache y fotos locales congeladas de V4. No añadas los dos reservados.

```sh
python tools/recognition-v5/check_freeze.py --manifest "$MANIFEST" \
  --lock "$LOCK" --cache "$CACHE" --photos "$PHOTOS"
```

El [recibo](reports/freeze.json) fija los hashes antes de evaluar nuevas
publicaciones. Se verifican sólo los 37 archivos declarados en el lock,
no el contenido de directorios ni los ficheros reservados. Un hash distinto
no es una variante de la misma base: hay que identificarlo por separado.
La comparación Oracle D se conserva como referencia histórica externa y no
se usa como control experimental para el motor x86 de Dot.

Referencias: [método V4](../recognition-v4/README.md) ·
[matriz V4](../recognition-v4/reports/matrix.csv) ·
[diferencias V4](../recognition-v4/reports/changes.csv) ·
[resumen V4](../recognition-v4/reports/summary.json) ·
[reserva V3](../detection-v3/reports/holdout-reservation.json).

## Regresión de un catálogo ampliado

Primero usa [el generador](reports/ART-DEV.md) para crear el directorio
`$CANDIDATE` fuera del original. A continuación usa el mismo entorno Python
de V4 y un directorio de resultados privado ya creado. Ningún comando usa
la web de producción.

```sh
# Punto de partida: checkout V5, las rutas absolutas y Python en PATH si se
# usa un virtualenv. El V4 previo se obtuvo con el mismo worker y --trace.
python tools/recognition-v2/bench.py freeze --manifest "$MANIFEST" \
  --cache "$CANDIDATE" --photos "$PHOTOS" --lock "$OUT/catalog-lock.json"
env -i HOME="$HOME" PATH="$PATH" OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 \
  MKL_NUM_THREADS=1 PYTHONHASHSEED=0 \
  python tools/recognition-v2/bench.py _worker "$PWD" "$CANDIDATE" \
    "$PHOTOS" "$MANIFEST" "$OUT/catalog-lock.json" all "$OUT/catalog-trace.json" --trace
python tools/recognition-v5/compare_catalog.py --base "$BASELINE_TRACE" \
  --candidate "$OUT/catalog-trace.json" --out "$OUT/scored" \
  --addition cards/OP11-041_v5mirror.jpg --addition cards/OP17-103_v5pcc.jpg \
  --addition cards/OP14-037_v5bandai.jpg --addition cards/OP15-113_v5mirror.jpg
```

Para el candidato inicial cambia sólo `OP17-103_v5pcc.jpg` por
`OP17-103_v5mirror.jpg`, y usa el índice calculado con `--variant initial`.
El comparador exige los mismos 34 casos y hashes de imágenes, exactamente
las altas declaradas y ningún cambio a las artes previas, modelo o recursos
regionales. La única variación permitida aparte de las altas son los cuatro
archivos de índice/catálogo. Los CSV sanitizados usan identificadores
ordinales, no nombres ni URLs de jugadores. No publiques los trazados completos.
