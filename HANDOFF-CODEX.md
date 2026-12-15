# Release · Buscar en la foto

Desde main 743fffe. Solo búsqueda manual de una carta desde el editor. Sin V9, cambios en escaneo automático, almacenamiento ni tareas en segundo plano. La ruta /api/card-crop recibe un JPEG de 210×294 y devuelve candidatos. Funciona con el índice actual. La lista requiere confirmación manual. Para deshacer la entrega revierte el commit completo, sin migración.

Probado localmente con índice real. 68 pruebas con python -m unittest discover -s tests y Chromium en español e inglés con python tests/crop_browser.py contra python -m uvicorn app:app --lifespan off --port 3041. El test simula la lectura inicial y ejecuta la búsqueda real.

[Diagnóstico y limitaciones](https://github.com/AndyGaSa/DeckLens/blob/0641d97/HANDOFF-CODEX.md). Pendiente de prueba ARM64 antes de producción. No integrar la rama de experimentos.
