# DeckLens V10 · Búsqueda asistida de cartas omitidas

Base [V9](https://github.com/AndyGaSa/DeckLens/blob/1a5c5ccf14f5461b48dd227a9d50538df212d3b3/HANDOFF-CODEX.md). En el test de 44, V9 combinado perdió una lista frente a V8. Mantener apagado. V10 conserva el escaneo automático y el TXT hasta confirmación manual. Sin despliegue.

En el editor, Buscar en la foto → dos esquinas opuestas de un frente vertical → Buscar carta. Se envía un JPEG de 210×294 a /api/card-crop. El servidor reutiliza el índice, el semáforo de escaneo y el modelo local. Devuelve hasta seis códigos distintos. No almacena el recorte ni lo usa para aprendizaje. El usuario puede buscar por texto, seleccionar, ajustar copias y confirmar. La selección rectangular no rectifica perspectivas muy oblicuas. El índice puede carecer de la ilustración.

Pruebas con dependencias instaladas e índice local:

    python -m unittest discover -s tests
    python -m uvicorn app:app --lifespan off --port 3039
    # Otra terminal, Playwright y Chromium del sistema
    python tests/crop_browser.py

147 pruebas. Chromium ES 375 y EN 1120 con escaneo inicial simulado, búsqueda real de una ilustración del catálogo, cierre antes de respuesta y confirmación. Es una prueba de integración, no una medida de precisión automática. Ninguna foto ni dato de usuario en Git.
