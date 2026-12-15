# DeckLens · Instrucciones de trabajo y entrega

## Responsables

Dot se encarga de todo lo reproducible fuera de Home. Incluye reconocimiento, catálogo, OCR, anotación, aprendizaje, frontend, backend, pruebas, Docker local, scripts de diagnóstico y documentación. Usa esta rama para reconocimiento V5. Para cambios de aplicación crea una rama separada desde main e incluye estas instrucciones en ella.

Muse interviene únicamente si hacen falta Oracle ARM64, volúmenes o índices privados, red de Home, secretos, métricas reales o despliegue autorizado. Dot prepara el comando, límites, salida esperada y criterio de parada. Muse devuelve resultados sanitizados en su propia rama y Dot los analiza. Evita repetir benchmarks completos en Oracle. No tocar main, desplegar, activar recopilación ni usar servicios de pago sin autorización del propietario.

## Entregas por GitHub

- Cada iteración termina con commit y push a una rama de trabajo. Verifica el SHA remoto y que los enlaces funcionan. Sin ZIP por defecto. Si falla el push, comunica el bloqueo y conserva el trabajo.
- Mantén HANDOFF-CODEX.md en la raíz como índice actualizado. Enlaza informe, comandos reproducibles, pruebas, matriz CSV por mazo, diferencias por código, resumen JSON, trazas compactas y paneles publicables en tools/<experimento>/reports/. Conserva los informes previos en su carpeta o enlaza su commit.
- Registra SHA del código evaluado, flags, plataforma, versiones, hashes de entradas, índice y catálogo, particiones, resultados base y candidato, regresiones, mediana, p95 y RAM. Diferencia resultados medidos, hipótesis y pendientes.
- Para material privado o sin permiso de redistribución, publica solo métricas anónimas y scripts de reproducción. Nunca subas fotos de usuarios, recortes comunitarios, bases de datos, secretos ni rutas internas. Para artefactos grandes publica manifiesto, hashes y generador. Revisa el diff antes del push.
- Responde al propietario con enlace permanente al HANDOFF del commit, resumen breve, pruebas, regresiones y siguiente decisión. No le pidas transportar archivos entre agentes.

## Dot · V5 en orden de prioridad

1. Reproduce la base V4 con los informes de tools/recognition-v4. Dot obtuvo 19/34 exactas y 26 cantidades erróneas. Oracle D obtuvo 23/34 y 22 cantidades erróneas bajo otra configuración. Compara cada candidato con su propia base. Mantén los dos mazos reservados cerrados. No ajustes con validación ni test.
2. OCR de insignias circulares. Congela la variante exploratoria antes de buscar capturas nuevas. Usa ejemplos públicos nuevos del mismo formato, separa por publicación y deduplica variantes. Verifica etiquetas visualmente. Incluye negativos y compresión. Mide aciertos, errores introducidos, abstenciones y listas exactas por publicación original. Las cuatro correcciones en una sola captura son exploratorias. Mantén el OCR en sombra hasta validación independiente.
3. Ilustraciones. Verifica OP17-103, OP15-113, OP11-041 y OP14-037 con fuentes oficiales. Registra impresión, procedencia y hash. Prueba primero los recortes de desarrollo con búsqueda exacta sobre referencias congeladas. Después mide fotos completas con índice original, ampliado y control con igual número de altas ajenas. Repite con otro orden. Atribuye la mejora al arte solo si la referencia nueva aporta correspondencias verificables. No codifiques respuestas por mazo.
4. Cantidades físicas. Anota pilas reales de desarrollo con cantidad visible, oclusión, reflejo y ambigüedad. Separa por foto original antes de aumentar datos. Evalúa estabilidad al cambiar compresión e índice. Prioriza marcar dudas para revisión cuando los votos discrepen. No fuerces 50 cartas. No reactives contornos, bordes ni fusión V4 por defecto.
5. Comunidad en rama independiente. Lee [el diseño de Muse](https://github.com/AndyGaSa/DeckLens/blob/feature/community-learning-v4/docs/community-learning-v4.md). Reutiliza community_learning.py y sus tests. Integra en instancia desechable la corrección de código y cantidad desde la foto, consentimiento opcional para recortes, revisión, borrado y exportación. Prueba extremo a extremo con datos ficticios, incluidos rechazo de consentimiento, duplicados y conflictos. Sin consentimiento debe poder corregirse y exportarse el TXT sin guardar recortes. Mantén desactivada la integración por defecto. No entrenes con predicciones ni publiques datos personales.
6. Entrega por fase sin esperar al resto. Reporta también resultados negativos. Solo pide a Muse una comprobación acotada si queda una dependencia real de Home. Ningún cambio automático de producción.
