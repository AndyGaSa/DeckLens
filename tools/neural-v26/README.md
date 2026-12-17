# V26 · Fotos de mesa

## Segunda escala en el escáner

Solo se revisan reconstrucciones incompletas de cartas giradas, con líder y 25–49 posiciones individuales. Se conservan las detecciones originales. Las cartas adicionales se marcan para revisión. En imágenes de más de 2100 px se vuelve a consultar el catálogo a 1600 px. Para admitir un código nuevo se exige coincidencia de posición entre la búsqueda general y la restringida. Se comprueba tamaño, solapamiento, límite por código y total. Ninguna regla usa la identidad del mazo ni el número de huecos para asignar cantidades.

[Comparación local](paired.csv) con las entradas congeladas de V25. Las 27 escenas simuladas de GumGum pasan de 19 a 21 exactas, sin empeorar códigos. Se mantienen los tres diagnósticos V23 exactos. El tiempo es solo el de la segunda búsqueda, en esta CPU. Las 13 fotos europeas de pilas alineadas no activaron esta reconstrucción.

En cuatro escenas sintéticas ampliadas a 4096 px y recomprimidas se pasa de 3 a 4 exactas. [Prueba de pérdida inducida](removed.csv) sobre las mismas imágenes, retirando del resultado los dos primeros códigos en orden alfabético que tengan cuatro copias. Se recuperaron las 32 copias retiradas y una ya ausente. No demuestra el resultado en la foto original de Spandam. Desde la raíz, con el catálogo preparado, ejecutar:

```sh
PYTHONPATH=. python tools/neural-v26/scale.py
```

## Red experimental de cantidades

Cinco redes pequeñas de 21 entradas, 24 unidades ocultas y cuatro salidas. Las entradas miden correlación de cinco franjas de la ilustración a tres desplazamientos. Se entrenan con NumPy en CPU. El modelo no interviene en la respuesta de producción ni recibe datos de usuarios en vivo.

18 fotos de desarrollo del banco V20, archivos 02 a 19. Se usaron 239 regiones con un único frente reconocido por código, en original y dos recompresiones JPEG, 717 observaciones. Las etiquetas se derivan de las cantidades de listas externas. Es supervisión débil porque una misma carta puede estar repartida en varias pilas. Las ocho fotos restantes sin contar Dusk sirvieron de diagnóstico. No se usaron las fotos de Chinoize para ajustar los pesos.

[Evaluación separada](results.csv) en las 13 fotos físicas europeas. De 188 regiones evaluables, 171 aciertos con V25 y 166 con la red. El filtro conservador no corrigió ningún error. No se despliega la red para decidir cantidades. Estos datos no miden cartas sin frente detectado.

Para repetir, preparar JSON locales como en tools/photo-v20, con ruta a la imagen, cantidades externas y escaneo. Para evaluación usar solo las 13 fotos de eu22.json y eu25.json con su SHA-256 verificado y el escaneo V25. Las fotos no se distribuyen.

```sh
PYTHONPATH=. python tools/neural-v26/train.py /ruta/v20
PYTHONPATH=. python tools/neural-v26/evaluate.py /ruta/europa
```
