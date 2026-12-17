# V28 · [Revisión física experimental](tools/physical-v28/README.md)

7→11 exactas en 18 fotos de desarrollo; 2→4 en 13 europeas. Una regresión por código en Europa. Flag desactivado por defecto; no desplegar.

# V18 · [Informe de la captura y guardado en Torneos](tools/upper-v18/README.md)

# DeckLens V16 · Multiplicadores automáticos y doble lectura

[Informe, límites y reproducción](tools/dual-v16/README.md). La respuesta inicial incluye cantidades y conserva la lectura anterior para deshacer. 98 pruebas unitarias.

# DeckLens V15 · Ampliación del banco físico

[Informe y reproducción](tools/learning-v15/README.md) · [Matriz](tools/learning-v15/matrix.csv) · [Validación](tools/learning-v15/results.json)

91 pruebas. El proceso de Oracle puede tardar varios turnos de inactividad en recibir las fotos. Consultar worker.development y quantity en /api/activity. El reparto local sigue siendo insuficiente para activar el contador.

# DeckLens V14 · Comunidad y verificación de cantidades

En /#estadisticas se publican los cambios de cantidad de 1 a 4 copias por tipo de imagen durante siete días. Los aumentos con copias separadas se muestran como subconjunto. Son totales por código dentro del mazo, sin transmitir el código. Las propuestas ×N aceptadas pasan a ser la referencia antes de contar ediciones. La telemetría es orientativa y nunca se usa como etiqueta.

En el diálogo de cantidad se muestra la zona de la imagen en memoria. Una corrección marcada como copia separada no se ofrece como etiqueta visual. Las aportaciones visuales explícitas y las etiquetas de referencia pasan por el mismo evaluador de cantidades que en V13. Se muestran sus umbrales y causa de rechazo, sin exponer huellas. Las fuentes se distinguen mediante claves de navegador o autores de referencia, no se verifican personas únicas. Las sugerencias requieren al menos 8 fuentes, 16 fotos de entrenamiento, 8 de validación, diversidad de cantidades y mejoras en tres fotos sin ninguna propuesta errónea en validación. El resultado se reutiliza hasta 60 segundos.

Pruebas locales con base de aprendizaje desechable y catálogo instalado

    python -m unittest discover -s tests
    DECKLENS_LEARNING_DB=/tmp/decklens-test-empty.db DECKLENS_IDLE_WORKER=0 python -m uvicorn app:app --lifespan off --port 3051
    python tools/community-v14/browser.py cache/posts/2131140144006938760-1.jpg
    python tools/recognition-v13/browser.py /tmp/fixture.jpg

87 pruebas unitarias. No cambia la inferencia inicial ni se afirma una mejora en el número de mazos exactos. Revertir el commit de V14 conserva las tablas y los lectores previos ignoran las claves nuevas.

# DeckLens V13 · Revisar multiplicadores en una sola subida

En archivos de imagen locales detectados como digitales con al menos seis entradas activas de cantidad uno, el lector ×N calcula una propuesta sobre una copia. Las cartas originales se conservan hasta pulsar Aplicar cambios. Se muestran código y cantidades antes y después. Se puede deshacer antes de editar. Los cambios manuales tienen prioridad. Los ajustes del lector no se registran como correcciones humanas. El botón Captura ×N de V12 sigue disponible. El lector específico de píldoras doradas y los experimentos físicos quedan fuera de este cambio.

## Validación sobre una reconstrucción de desarrollo

La imagen del mensaje solo era visible en el chat. No se validaron sus bytes originales. Se generó una rejilla con cartas del catálogo local y las cantidades leídas manualmente. Las variantes comparten composición y mazo. No confundir la prueba tipográfica con 60 listas independientes.

- [Multiplicadores](tools/recognition-v13/matrix.jsonl). Mismos 14 glifos por captura, 3 fuentes, 5 tamaños, 4 compresiones. Los valores son [abstenciones, errores]. V12 leyó todos en 58/60 variantes y V13 en 60/60, sin dígitos incorrectos en ambos. El cambio añade umbrales intermedios sin permitir votos contradictorios.
- [Reconstrucción con dos huecos](tools/recognition-v13/ocr.jsonl). Incluye OCR de las etiquetas y recuperación de la columna retirada. 11/12 → 12/12 listas exactas en replay a partir de posiciones de prueba, sin detección inicial.
- [Controles](tools/recognition-v13/controls.jsonl). Once escaneos históricos cacheados, sin cambios. No es una nueva evaluación ciega.
- Chromium local a 390 px con el motor real y una sola subida en modo automático. Cierre, rotación, aplicación de 14 cambios, deshacer, nueva aplicación y TXT de 15 líneas exacto. Sin eventos de edición por aplicar la propuesta. 84 pruebas unitarias.

Con las dependencias, fuentes e índice de desarrollo disponibles:

    export PYTHONPATH=.
    git show 48753ae:digital_corner.py >/tmp/reader12.py
    python tools/recognition-v13/compare.py /tmp/reader12.py
    python tools/recognition-v13/controls.py cache
    python tools/digital-v12/replay.py /tmp/fixture.jpg
    python -m unittest discover -s tests
    python -m uvicorn app:app --lifespan off --port 3051
    # Desde otra terminal
    python tools/recognition-v13/browser.py /tmp/fixture.jpg

Rollback: revertir el commit V13 para volver a la opción explícita V12. Sin migraciones.

# DeckLens V12 · Captura ×N

Para listas con etiquetas claras bajo las cartas y multiplicador blanco sobre fondo oscuro abajo a la derecha. Tras subir la imagen, selecciona Captura ×N y pulsa Reanalizar. Solo la petición explícita mode=corner usa el nuevo lector. Conserva los demás modos, el límite de copias y la revisión manual. Requiere una cuadrícula coherente, signo de multiplicación, dígito estable y coincidencia de varios códigos por OCR. La recuperación de huecos exige además un líder y color compatible. No se decodifican ni visitan enlaces del QR.

Prueba de desarrollo con reconstrucción de 654×742 y catálogo local. No se obtuvieron los bytes de la captura enviada por chat. Escáner base en digital: todas las cantidades a 1. Nuevo modo desde Chromium: 14 cantidades corregidas y TXT exacto, 29 personajes, 21 eventos y líder. [Matriz](tools/digital-v12/matrix.jsonl) de 12 variantes tipográficas con dos detecciones de una misma columna retiradas intencionalmente: 11 exactas. Un fallo con Open Sans Bold 13, JPEG 58. Mismo mazo, sin evidencia independiente. Las referencias solo se usan para pruebas. 80 tests. Reproducción desde la raíz con PYTHONPATH=. y el catálogo en cache:

    python tools/digital-v12/replay.py /tmp/test.jpg
    python -m uvicorn app:app --lifespan off --port 3051
    # Otra terminal
    python tools/digital-v12/browser.py /tmp/test.jpg

[Investigación de fotos separada](https://github.com/AndyGaSa/DeckLens/tree/feature/recognition-v12). No activar los experimentos físicos. Para revertir esta entrega basta con revertir el commit digital, sin cambios de base de datos.

# DeckLens V11 · Revisión de cartas omitidas

Base [búsqueda manual V10](https://github.com/AndyGaSa/DeckLens/blob/03ee7c0d05f95451f12f5ef71a15addf5a6714ff/HANDOFF-CODEX.md). La búsqueda manual funciona sin activar V11. V9 combinado y el lector dorado no se incluyen en el motor.

DECKLENS_FRONT_V11=review habilita la búsqueda localizada en fotos incompletas. Por defecto está apagada. La selección de hasta seis huecos deriva de la geometría de V9. Se exige concordancia de pose, apariencia y color cuando hay líder. Como máximo tres sugerencias. Confirmar requiere elegir un código y escribir una cantidad. Descartar o cerrar conserva la lista. Para volver al comportamiento anterior quitar la variable y reiniciar. En subidas locales el jugador puede verificar el grupo para ofrecer una corrección voluntaria con el mecanismo ya existente de huellas. No se guardan fotos para entrenamiento.

## Evidencia local

Con dependencias instaladas, PYTHONPATH=. y OPENBLAS_NUM_THREADS=1, catálogo local de 5.472 imágenes, siete fotos conocidas, ejemplos de desarrollo y sus lecturas previas en cache:

    python tools/recognition-v11/replay.py cache
    DECKLENS_FRONT_V11=review python tools/recognition-v11/full.py cache
    DECKLENS_FRONT_V11=review python tools/recognition-v11/full.py cache --compressed
    python -m unittest discover -s tests
    python -m uvicorn app:app --lifespan off --port 3041
    # Desde otra terminal
    python tests/crop_browser.py
    python tests/missing_browser.py

Se recuperaron 63 de 112 códigos retirados artificialmente de las lecturas, cero sugerencias ajenas a las referencias. Mediana 344 ms y p95 546 ms solo para la búsqueda adicional. No se retiraron píxeles. En los escaneos completos de los originales hubo cero códigos omitidos y cero sugerencias. Con lado mayor limitado a 1100 px y JPEG 65 hubo tres omisiones reales y cero recuperaciones. Muestra pequeña, conocida y sesgada hacia casos legibles. Mantener experimental. Informes en tools/recognition-v11. Chromium ES/EN con escaneo simulado, búsqueda manual real, corrección, TXT y consentimiento simulado. Pruebas de almacenamiento con SQLite temporal.

## Muse · diagnosticar el lector dorado

En el mismo contenedor de [prueba aislada](https://github.com/AndyGaSa/DeckLens/blob/0641d97d91be58f3a7e5e1320051a172b48041d4/tools/recognition-v10/MUSE.md), monta en /check solo gold_reference.py y gold_diagnostic.py de tools/recognition-v11. Usa el mismo release ca267a55, con la misma imagen, memoria, CPU, límites y red deshabilitada. Cambia la última línea por:

    --entrypoint python "$ARM_IMAGE" -B /check/gold_diagnostic.py /release /qa

Compara el JSON con gold-x86.json por posición. La posición 0 es el líder, las demás siguen el orden de lectura de la imagen. Si falta una propuesta compara esquina, hash de región y dos mejores pérdidas. Los votos de desplazamientos de un píxel son diagnósticos sin ancla, no cambian la inferencia. Solo publicar salida sanitizada, sin fotos. No activar candidate.

## Publicación y comunidad

En main la búsqueda de V10 es manual. Las sugerencias automáticas de V11 siguen desactivadas. Las estadísticas se incrementan la primera vez que se guarda, copia o descarga una lista editada durante su apertura. Las copias rápidas de listas ajenas se omiten. Se cuentan códigos añadidos, retirados y con cantidades al alza o a la baja por tipo de imagen. Una sustitución puede contar en dos categorías. Una reapertura puede contar de nuevo. El endpoint de actividad recibe cuatro enteros, el modo y desde V14 un desglose de cantidades y copias separadas, sin cookies ni URL de procedencia, y acumula totales diarios en SQLite. El cliente no bloquea la exportación si falla el envío. El informe de 7 días está en /#estadisticas. La depuración de contadores conserva 90 días más el día actual como máximo al registrar eventos.

Son señales anónimas orientativas que pueden incluir cambios de estrategia o entradas erróneas. No alimentan automáticamente el entrenamiento. Compartir huellas visuales es opcional, con borrado desde el navegador original. Sin autorización automática de recortes ni almacenamiento de imágenes de subida para entrenar.

Rollback del código publicado: revertir los cambios desde 743fffe con un commit nuevo. No hace falta migrar SQLite. Los lectores antiguos omiten los contadores nuevos.
