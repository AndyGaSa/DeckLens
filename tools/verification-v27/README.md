# V27 · Verificación neuronal de cartas parcialmente visibles

El contador de pilas V26 sigue fuera de producción. En una foto dispersa el problema es localizar cada copia, incluso cuando solo se aprecia un fragmento girado. Se conserva la búsqueda geométrica de V26 y se permite una segunda tanda de hipótesis con tres puntos distintos y no colineales. Una red de 12 entradas y 16 unidades ocultas compara la ilustración rectificada con la referencia en 30 ventanas. Usa las 12 correlaciones más altas y requiere una puntuación mínima de 0,90. La puntuación no es una probabilidad calibrada.

Solo se admiten posiciones nuevas sin colisión en reconstrucciones incompletas. Se conservan los límites por código, la comprobación de líderes y el requisito de contrastar códigos nuevos con dos índices. Si las propuestas superan 50 se descartan las adicionales. Las copias nuevas incluyen poseVerified para auditoría y siguen marcadas para revisión.

## Mediciones locales

- Entrenamiento con 32 escenas sintéticas generadas desde el catálogo, semillas 27000–27031. Por posición se genera un ejemplo con pequeñas desviaciones, uno de otra carta y uno desplazado. Total 4896 pares. No se usa la imagen de Spandam ni se almacena ninguna foto personal.
- Diez escenas adicionales 28000–28009 para selección del umbral. Se aceptaron 482 de 510 posiciones y ninguna de las 1020 negativas generadas. Esto no mide precisión por mazo.
- [Control real](real.csv) de 13 fotos de Chinoize con detecciones de V25 de al menos 12 puntos y código presente en el registro. Se aceptaron 190 de 192 alineaciones y 0 de 192 cambios a otra carta. Las esquinas proceden del lector anterior, sin anotación independiente.
- [Comparativa del último paso](paired.csv) sobre las mismas entradas V25 de V26. En las 27 escenas simuladas de GumGum hay 22 listas exactas frente a 21. Se recuperó una copia en cada una de las escenas 4 y 14. Las tres escenas históricas y las cuatro ampliadas siguen exactas. Son pruebas de desarrollo, no un test ciego. No se ha medido la foto original de Spandam.

Desde la raíz con catálogo preparado, ejecutar con PYTHONPATH=. los scripts train.py y real.py de esta carpeta. El segundo recibe el directorio de 13 registros locales de evaluación V26. Para comparar la segunda pasada, ejecutar instances.rescue sobre las mismas salidas de V25 con cada revisión, usando el fotograma rotado como en vision.finish_scan. Las referencias externas solo intervienen en la puntuación.
