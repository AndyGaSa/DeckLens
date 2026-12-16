# V15 · Fotos de desarrollo con referencia externa

Se recuperaron las 20 imágenes adicionales del conjunto público de desarrollo de V2. Todas coinciden con el SHA-256 de launch-qa. Las dos capturas digitales se excluyen del aprendizaje físico. Ningún ejemplo de validación o prueba de V2 entra por este manifiesto. Estos casos ya se usaron en desarrollo y quedan fuera de futuras pruebas independientes.

El proceso en segundo plano comprueba una foto por turno disponible, en un directorio temporal. Comprueba autor, publicación, primera imagen, hash exacto, lista de 51 cartas, líder y solapamiento de códigos. Solo se usan recuentos de la referencia externa. La asociación de una región con el total de una carta sigue siendo aproximada si hay copias separadas que el detector omitió. En los ocho desacuerdos admitidos se inspeccionaron visualmente los recortes locales. No se publican fotos, huellas visuales ni recortes. Las referencias enlazadas proceden del banco anterior. El usuario confirmó permiso para las imágenes de esta comunidad, sin inferir permiso universal sobre X.

Los perfiles pueden responder HTTP 429. El proceso comprueba los enlaces directos por separado. Tras error o interrupción espera 24 horas para esa foto y continúa con las demás. Si ARM64 recodifica un JPEG de forma diferente, se rechaza por hash. Los resultados locales no demuestran que Oracle haya completado la misma descarga.

## Resultados locales

- 18 fotos físicas analizadas desde los JPG recuperados. 8 listas exactas, 13 códigos ausentes, 1 sobrante y 13 cantidades incorrectas. Sin cambio del escáner.
- 16 fotos aportaron 223 regiones candidatas antes de deduplicar. Las 16 publicaciones de la cuenta oficial siguen siendo una sola fuente.
- Reproducción del proceso de admisión con las salidas locales en memoria y la caché histórica. De 89 a 312 etiquetas, de 7 a 16 fotos tras filtros. La caché local difiere de Oracle, que partía de 86 etiquetas.
- Cinco fotos para entrenamiento y diez de validación. Otra quedó fuera al separar códigos. Se mantienen los umbrales de V14 y el contador experimental permanece inactivo en la evaluación local.

## Reproducción

Con el entorno del proyecto, el catálogo y el índice x86, desde la raíz, usar un directorio vacío y temporal como destino de las descargas. La caché V14 debe contener los 11 JSON y sus imágenes en posts. El orden de fotos importa al aplicar el límite por fuente.

```sh
export PYTHONPATH=.
# Opcional, regenerar el manifiesto desde el commit V8 disponible en Git
python tools/learning-v15/manifest.py
python -m unittest discover -s tests
python tools/learning-v15/benchmark.py /ruta/cache-v14
```

El comando descarga las 18 publicaciones en una carpeta temporal. Para trabajar sin red se puede pasar un segundo argumento con la carpeta de publicaciones locales ya descargadas mediante sources.post. La matriz y los resultados se regeneran en esta carpeta.
