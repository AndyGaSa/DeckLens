# Dot · V5.1 · Aislar el efecto de las ilustraciones

Lee AGENTS.md. Base e7d3a0de5c3493d1ef66f142fdb913d1c84c0ec7. Mantén main, producción y los dos mazos reservados intactos. Ejecuta localmente. Muse solo si hace falta acceso real a Home.

## 1. Diagnóstico barato antes de repetir los 34

En desarrollo case-04, compara V4 congelado y V5 corregido. Verifica primero si el recorte de OP18-088 es visible y cuántas copias se pueden distinguir. Repite con las 16 combinaciones de presencia de las cuatro altas en orden fijo, incluido el conjunto vacío. Reutiliza descriptores de entrada si reproduces las dos salidas originales. Repite solo los cambios decisivos con orden inverso y control de igual tamaño.

Guarda primera divergencia por etapa en CSV. Incluye vecinos e índices de impresión, correspondencias, votos, inliers, regiones antes y después de suprimir solapes, lectura y agregación. Distingue candidato ausente, descartado y conteo perdido. Compara vecinos exactos y aproximados solo en los descriptores afectados. Si no se reproduce, registra hashes y detén la atribución.

## 2. Candidato condicionado al diagnóstico

Si cambia la búsqueda, compara un índice base inmutable más un índice pequeño de altas consultado con los mismos descriptores. Verifica geométricamente propuestas nuevas antes de combinarlas a nivel de región. Si cambia la supresión o el conteo, corrige primero esa etapa. Evita ejecutar dos escaneos completos. No añadas excepciones por código, foto o lista esperada. No conserves automáticamente todos los candidatos antiguos.

## 3. Pruebas y decisión

Primero los siete casos modificados en reports/catalog-corrected/catalog-regression-changes.csv. Después los 34 con la configuración congelada. Compara V4, V5 corregido y candidato por código, cantidades absolutas, omisiones, extras, listas exactas, RSS y p95 sin procesos competidores. Publica qué mejoras se pierden al aislar el índice. OP09-078 y OP17-040 mejoraron con referencias antiguas. Exige conservar las cuatro recuperaciones, al menos 21 exactas y cero empeoramientos por código frente a V4 para proponer evaluación independiente. Recuperar una copia de dos solo restaura la base. Deja los dos reservados cerrados para otra decisión.

## 4. Cobertura y variantes mixtas

Entrega inventario hasta OP18 por código, arte, impresión, idioma y fuente. Distingue huecos verificados de cobertura desconocida. Prueba cuatro ilustraciones de un código cuando existan (normal, AA, manga, promo), separadas y solapadas, y un negativo con dos códigos del mismo personaje. Evita contar dos veces una región y suma copias de regiones distintas por código jugable. Verifica el TXT. Separa pruebas sintéticas y reales. No publiques recortes privados.

OCR en sombra. El fallo observado en digital está antes del lector de dígitos, en la aceptación de cuadrícula. Comunidad permanece en rama aparte y desactivada. Actualiza HANDOFF-CODEX.md y enlaza CSV, pruebas, hashes y reproducción en GitHub. Sin ZIP.
