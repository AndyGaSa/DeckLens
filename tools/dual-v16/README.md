# V16 · Multiplicadores y lectura del código

El análisis automático y digital aplica las cantidades inferiores en las cuadrículas reconocidas. Exige acuerdo entre varias etiquetas y los frentes, respeta límites por código y evita aplicar automáticamente lotes que excedan 50 cartas sin contar al líder. No rellena hasta 50. Los resultados válidos se pueden exportar inmediatamente, deshacer y volver a aplicar antes de editar. El botón de deshacer restaura la lectura anterior a los multiplicadores. No se contabiliza el lote como edición humana.

En discrepancias de arte débil, otra lectura de la etiqueta bajo la carta debe confirmar el código. Para la letra pequeña impresa en el frontal, el lector proyecta la esquina inferior derecha de hasta 10 frentes débiles de 400 píxeles de ancho o más. Exige coincidencia de las lecturas en gris y binarizada, catálogo, límites y color compatible con el líder localizado. Conserva el código previo entre las opciones de corrección. La coincidencia entre dos transformaciones de una imagen no garantiza acierto.

## Evaluación de desarrollo

- 12 réplicas de una misma cuadrícula de Luffy con columna ausente en la detección inicial. 12 listas exactas en la segunda pasada. Chromium a 390 px con motor local y una réplica, descarga inmediata exacta, rotación, deshacer, reaplicar, edición y telemetría.
- Siete impresiones oficiales de cuatro códigos, incluida ilustración alternativa, probadas simulando una identificación visual débil equivocada. Dos niveles de compresión por ancho. En el piloto de 320 px hubo 8 fallos de 14. Por ello la versión final se abstiene en las 28 pruebas a 240 y 320 px. Las 42 lecturas a 400, 480 y 600 px fueron correctas. Son recortes alineados de desarrollo. No prueban la precisión con reflejos ni perspectiva real.
- 31 controles históricos con detecciones en caché, 11 ejemplos y 20 publicaciones V15. Sin cambios en códigos o cantidades. Dos códigos confirmados en Silver.
- 98 pruebas unitarias. No se almacenan fotos en este directorio.

## Reproducción local

Desde la raíz, con el catálogo, Tesseract y las fuentes de desarrollo, usar PYTHONPATH=. y ejecutar

    python -m unittest discover -s tests
    python tools/digital-v12/replay.py /tmp/fixture.jpg
    python tools/dual-v16/probe.py /ruta/impresiones
    python -m uvicorn app:app --lifespan off --port 3056

En otra terminal, ejecutar python tools/dual-v16/browser.py /tmp/fixture.jpg. Los nombres de las impresiones PNG figuran en ocr.jsonl. El piloto conserva los resultados previos al ajuste del umbral.
