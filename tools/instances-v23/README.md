# V23 · Copias separadas con orientaciones distintas

El índice general conserva una hipótesis geométrica por impresión. La nueva segunda pasada construye un índice local de descriptores RootSIFT para las impresiones reconocidas y su versión base. Para cada ilustración estima varias transformaciones de similitud con RANSAC. Tras cada ajuste retira únicamente los puntos que lo sustentan. Así se conservan los fragmentos de otras cartas solapadas.

Se exige dispersión de puntos, escala coherente y centros distintos. Si la escena tiene muchas detecciones fuertes y concuerdan con las originales, se reconstruye el recuento por ejemplar. En las demás se añaden solo posiciones independientes por encima de las cantidades ya detectadas. El límite de 50 sirve para descartar excesos. No se asignan las copias que faltan para alcanzar el límite.

La revisión solo interviene en fotos con menos de 45 cartas contadas, de 6 a 34 grupos detectados aparte del líder, suficiente variación de ángulos y sin dados reconocidos. Con menos de 64 píxeles de anchura típica se omite. No añade códigos que la primera pasada haya omitido por completo. Las copias nuevas se marcan para revisión. No hay pesos entrenados nuevos ni llamadas a servicios externos.

## Reproducción

Con el catálogo local y FAISS preparados, ejecutar desde la raíz del proyecto.

```sh
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 python tools/instances-v23/benchmark.py
python -m unittest discover -s tests
```

El ensayo ejecuta el escáner completo en modo automático sobre los mismos píxeles con la etapa desactivada y activada. Los faltantes y sobrantes son copias por código, incluido el líder. El generador elige un color, quince códigos y un líder, rota las cartas y las coloca con desplazamientos aleatorios. La variante difícil añade más solapamiento, desenfoque, una franja clara y JPEG de calidad 65. Las semillas 31, 57, 84 y 119 se usaron durante el desarrollo. Las demás se reservaron para comprobar el cambio.

Las ilustraciones sintéticas proceden del propio catálogo, lo que facilita el reconocimiento frente a fotos con fundas, artes distintas, reflejos y cartas muy tapadas. No se incluyó la foto del chat en las mediciones. La revisión también se ejecutó sobre las salidas archivadas de 27 fotos de desarrollo de V20 y 8 recomprimidas. No cambió ningún recuento en ese conjunto. Esto comprueba el comportamiento fuera del caso objetivo, pero no demuestra precisión sobre mesas reales desordenadas.
