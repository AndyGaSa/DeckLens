# V5.1 · Candidato SIFT aditivo

El índice base conserva catálogo, vectores de identidad, IVF, puntos, vecinos,
parámetros y orden de correspondencias. El candidato consume el mismo descriptor
de cada imagen, consulta un índice exacto pequeño de impresiones nuevas y aplica
el umbral y razón de vecinos del flujo existente. Nunca inserta vecinos nuevos
en el filtrado de correspondencias antiguas. Ajusta cada propuesta nueva con el
mismo RANSAC y compite con las anteriores en la supresión conjunta de regiones.
Una detección fuerte puede reemplazar otra en la misma región; no se conservan
todas las detecciones base ni se vuelve a escanear la foto. No hay condiciones por
código, conjunto, URL o mazo. La extracción SIFT por cada llamada existente a
locate se mantiene única; las llamadas de refinamiento heredadas no se cambian.

## Reproducción local

1. Reproduce el overlay V5 corregido mediante `tools/recognition-v5/prepare_catalog_trial.py` y mantén el directorio base V4 ampliado intacto.
2. Genera un JSON privado que mapee los nombres en `arms.corrected` del plan de catálogo al JPEG normalizado correspondiente en `corrected/cards/`. El orden se conserva y no se usan imágenes de mazos para construir el índice.
3. Ejecuta `python tools/recognition-v5-1/build_additive_sift.py --prints /ruta/privada/prints.json --output /ruta/privada/delta.npz`.
4. Usa el motor base y el cache V4 ampliado con flags `DECKLENS_ADDITIVE_SIFT_V51=1` y `DECKLENS_ADDITIVE_SIFT_V51_INDEX=/ruta/privada/delta.npz`. No pases el index V5 completo como cache del candidato. Sin activar el flag, no abre el índice adicional. En modo experimento, una configuración ausente o incompatible falla explícitamente.

El índice probado contiene 660 descriptores de cuatro impresiones y ocupa
~340 KiB. La huella del NPZ de la prueba es
`bafc7a780f5133585cd474ef88c51cf5d8f0354dfd6c35477748bee122f606aa`.
Consulta el recibo para las huellas JPEG individuales. No incluye imágenes
ni descriptores de publicaciones. El front-end no es parte de esta prueba:
una variante nueva puede carecer de miniatura en el cache base. Antes de
proponer activación, suministra una miniatura normalizada en un overlay de
solo lectura o muestra el arte canónico como alternativa.

Tests: `python -m unittest discover -s tests -p test_additive_sift_v51.py -v`.

Este brazo no vive en `geometry.py` de la rama. Para reproducirlo, copia
`tools/recognition-v5-1/alternatives/additive_geometry.py` a `geometry.py`
en un checkout **desechable** antes de usar los flags descritos. El candidato
seleccionado para el banco completo es el reintento de span, que no requiere
sidecar y se explica en [la prueba de siete casos](../SPAN-RETRY.md).
