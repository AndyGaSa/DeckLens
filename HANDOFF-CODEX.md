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
