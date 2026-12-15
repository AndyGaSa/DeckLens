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
