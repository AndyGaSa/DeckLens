# Regionales europeos · V22

La [clasificación anual de Chinoize](https://x.com/Chinoize_/status/2133252800255512686) identifica diez cuentas. Su orden anual no equivale al puesto en un torneo. Se contrastaron los alias del gráfico con 37 páginas de eventos de GumGum y publicaciones de los jugadores. El widget público devolvió 210 publicaciones con medios de cuatro cuentas. Seis perfiles no devolvieron publicaciones utilizables. Muchas entradas son anteriores a 2026.

## Resultados de desarrollo

Las cuatro fotos son de **2025**. Los enlaces de X, listas, posiciones, fuentes y SHA-256 de las imágenes normalizadas están en [eu22.json](../../eu22.json). Se verificó el contexto del evento y se eligió la imagen del mazo entre las fotos de cada publicación. Cada referencia incluye líder y 50 cartas. Se utiliza la lista externa para las cantidades. No se publican imágenes.

| Evento | Puesto | Fuente | Omitidos | Extras | Cantidades erróneas | Regiones utilizables |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Porto | 1 | GumGum | 0 | 0 | 1 | 14 |
| Sevilla | 1 | GumGum | 2 | 0 | 4 | 14 |
| Bolonia | 5 | Limitless | 0 | 0 | 4 | 15 |
| Bolonia | 11 | Limitless | 0 | 0 | 1 | 17 |

Ninguna lista fue exacta. Las regiones no equivalen a fotos independientes. Las pruebas sobre estas imágenes cuentan como desarrollo.

## Candidatos

[candidates.json](candidates.json) contiene 27 listas de Regionales de 2026 asociadas por alias. No se da por verificada la identidad ni se entrena con estas asociaciones. El proceso de fondo rota los perfiles, compara fecha, autor, ciudad y resultado, y reserva los enlaces coincidentes para revisión. Hace falta verificar la foto y el registro antes de añadirlos al banco. La consulta pública de X puede estar limitada o desactualizada.

Para regenerar las candidatas, guardar el HTML de cada evento de GumGum en una carpeta con su UUID como nombre de archivo sin extensión. Ejecutar desde la raíz `python tools/eu-v22/build.py CARPETA`. Las listas incompletas se descartan.
