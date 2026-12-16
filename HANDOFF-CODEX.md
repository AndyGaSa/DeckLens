# V12 · Consenso geométrico en fotos comprimidas

Rama de investigación independiente sobre 7d2ee94. No desplegada. Requiere DECKLENS_FRONT_V11=review y DECKLENS_FRONT_V12=review. Solo cuando V11 no ofrece nada, se revisan hasta dos correspondencias débiles a otra escala. La misma impresión debe coincidir con una pose muy similar. Se requiere líder, compatibilidad de color y confirmación del jugador. Nunca se cambia el TXT en segundo plano.

[Resultados](tools/recognition-v12/report.jsonl). Ejecutar con PYTHONPATH=. OPENBLAS_NUM_THREADS=1 python tools/recognition-v12/paired.py cache y la caché histórica V11. Siete fotos conocidas, cuatro variantes cada una. Se mantiene la misma entrada en ambos brazos por pareja. Son 28 escaneos de siete mazos, sin independencia entre variantes.

| Lado máximo y JPEG | Omisiones | Sugerencias correctas V11 | V12 |
|---|---:|---:|---:|
| Original | 0 | 0 | 0 |
| 1400 / 75 | 5 | 1 | 1 |
| 1100 / 65 | 3 | 0 | 1 |
| 900 / 50 | 14 | 1 | 1 |

Cero sugerencias ajenas a las referencias. La única recuperación adicional es de desarrollo y sirvió para diseñar el cambio. Mantener experimental. Las latencias incluyen contención y no son un benchmark de Oracle.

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

En main la búsqueda de V10 es manual. Las sugerencias automáticas de V11 siguen desactivadas. Las estadísticas se incrementan la primera vez que se guarda, copia o descarga una lista editada durante su apertura. Las copias rápidas de listas ajenas se omiten. Se cuentan códigos añadidos, retirados y con cantidades al alza o a la baja por tipo de imagen. Una sustitución puede contar en dos categorías. Una reapertura puede contar de nuevo. El endpoint de actividad recibe únicamente cuatro enteros y el modo, sin cookies ni URL de procedencia, y acumula totales diarios en SQLite. El cliente no bloquea la exportación si falla el envío. El informe de 7 días está en /#estadisticas. La depuración de contadores conserva 90 días más el día actual como máximo al registrar eventos.

Son señales anónimas orientativas que pueden incluir cambios de estrategia o entradas erróneas. No alimentan automáticamente el entrenamiento. Compartir huellas visuales es opcional, con borrado desde el navegador original. Sin autorización automática de recortes ni almacenamiento de imágenes de subida para entrenar.

Rollback del código publicado: revertir los cambios desde 743fffe con un commit nuevo. No hace falta migrar SQLite. Los lectores antiguos omiten los contadores nuevos.
