# DeckLens V19

El servicio Docker consulta [Bandai en inglés](https://en.onepiece-cardgame.com/cardlist/) cada día. Busca series ST38+, OP19+, EB06+, PRB03+ y promociones P ausentes. Depende de la publicación en inglés y del formato de la web. No cubre todas las reimpresiones de series anteriores.

Descarga hasta 48 imágenes por hora. La cola, el manifiesto, los JPEG y los descriptores están en cache/card-updates. Si falla la descarga se reintenta en la siguiente ronda. Con menos de 1 GB libre se pausa. El índice auxiliar se carga al cambiar el manifiesto sin reconstruir el índice principal. Para detener las descargas usa DECKLENS_CATALOG_SYNC=0. Consulta /api/catalog/status para ver el estado.

Para reconstruir el respaldo de ST38 guarda el HTML de la serie en un archivo llamado st junto con sus PNG originales y ejecuta desde la raíz `PYTHONPATH=. python tools/catalog-v19/build.py DIRECTORIO`.

## Verificación local

- Sincronización de 41 imágenes para 39 códigos. En una hoja de prueba se identificaron los 17 códigos ST38.
- Coincidieron con las referencias las dos capturas digitales públicas de Luffy y Gunko y una réplica de Luffy.
- Cinco fotos públicas con errores conocidos dieron los mismos fallos en V18 y V19. Entre ellos, ocho copias en lugar de seis de OP18-093. No son las visitas parciales del panel, que solo contiene agregados.

La interfaz cuenta automáticamente el primer grupo de ediciones de un escaneo nuevo después de una pausa o al exportar. Envía a /api/activity/edits únicamente el modo y contadores de cambios, sin códigos, imágenes ni identificadores. No se generan etiquetas de entrenamiento. Las revisiones compartidas de Torneos siguen su flujo separado.
