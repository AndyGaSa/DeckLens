# DeckLens V10 · Búsqueda asistida de cartas omitidas

Base [V9](https://github.com/AndyGaSa/DeckLens/blob/1a5c5ccf14f5461b48dd227a9d50538df212d3b3/HANDOFF-CODEX.md). En el test de 44, V9 combinado perdió una lista frente a V8. Mantener apagado. V10 conserva el escaneo automático y el TXT hasta confirmación manual. Sin despliegue.

En el editor, Buscar en la foto → dos esquinas opuestas de un frente vertical → Buscar carta. Se envía un JPEG de 210×294 a /api/card-crop. El servidor reutiliza el índice, el semáforo de escaneo y el modelo local. Devuelve hasta seis códigos distintos. No almacena el recorte ni lo usa para aprendizaje. El usuario puede buscar por texto, seleccionar, ajustar copias y confirmar. La selección rectangular no rectifica perspectivas muy oblicuas. El índice puede carecer de la ilustración.

Pruebas con dependencias instaladas e índice local:

    python -m unittest discover -s tests
    python -m uvicorn app:app --lifespan off --port 3041
    # Otra terminal, Playwright y Chromium del sistema
    python tests/crop_browser.py

148 pruebas. Chromium ES 375 y EN 1120 con escaneo inicial simulado, búsqueda real de una ilustración del catálogo, cierre antes de respuesta y confirmación. Es una prueba de integración, no una medida de precisión automática. Ninguna foto ni dato de usuario en Git.

## Comprobación geométrica V10

[Medición](tools/recognition-v10/bench.py) con 11 listas de examples.py y caché histórica local de 5.472 JPEG. Ejecutar desde la raíz con PYTHONPATH=. y OPENBLAS_NUM_THREADS=1. Se requiere cache/posts y los JSON de escaneos previos. Sin descargar imágenes ni abrir nuevos tests. Se conservan regiones activas con código presente en la lista de referencia. Se compara el orden con el código que había asignado el escáner, sin anotación independiente por posición. Esto favorece la coincidencia geométrica porque la detección previa también usa SIFT. No mide la recuperación de cartas omitidas ni permite extrapolar a fotos nuevas.

| Recortes | Primero visual | Primero con geometría | Entre seis visual | Entre seis con geometría |
|---|---:|---:|---:|---:|
| 184 ajustados | 139 | 171 | 152 | 172 |
| Los mismos con margen 10 % por lado | 57 | 160 | 88 | 161 |

Sin pérdidas de primera posición en esta comparación local. La verificación solo cambia el orden de sugerencias o incluye un candidato nuevo si la pose concuerda. El jugador siempre decide.

## Muse · comprobación de la píldora dorada

[Protocolo de precisión en sombra](tools/recognition-v10/MUSE.md). Sobre la misma imagen, Muse informó de 14 propuestas y el catálogo local da 15. No se conoce la precisión de las 14 hasta verificar contra etiquetas. No activar V9 ni publicar datos del servidor.
