# Catálogo V5 · prueba histórica de regresión

Mismo motor sin flags experimentales en ambos brazos, 34 mazos / 37
imágenes congeladas. El código de inferencia no recibe el listado esperado
ni el identificador de una publicación. Los armados locales no contienen
ningún archivo de los dos casos reservados. Un caso recuperado en
desarrollo no acredita mejora en test independiente.

| Catálogo | Exactas | Omisiones | Extras | Cantidades erróneas |
|---|---:|---:|---:|---:|
| V4 5.476 | 19/34 | 12 | 2 | 26 |
| V5 inicial 5.480 | 20/34 | 11 | 2 | 25 |

El candidato inicial recupera **tres objetivos** con las referencias
añadidas (OP14-037, OP15-113 y OP11-041) y corrige P-048 con una impresión
anterior. Pero introduce dos regresiones en códigos antes correctos
(P-107 y OP12-034) y convierte el conteo parcial de OP18-088 en omisión.
No perdió listas que eran exactas en V4. **No sustituir automáticamente
el catálogo:** las altas cambian candidatos elegidos de cartas ajenas aun
cuando el prefijo del índice se conserva. OP17-103 usa aún la referencia
débil en este brazo.

[Resumen inicial](catalog-initial/catalog-regression.json) ·
[matriz por mazo](catalog-initial/catalog-regression-matrix.csv) ·
[diferencias regresión/corrección por código](catalog-initial/catalog-regression-changes.csv).
Sin publicar fotos, entradas textuales de usuarios ni trazas privadas.
La latencia en el JSON es de la instrumentación local: no compara
rendimiento bajo carga idéntica (hubo procesos coincidentes).

El candidato corregido añade los mismos tres artes fuertes y sustituye
la referencia experimental débil por la impresión PCC de OP17-103.
Ya se midió en cuatro casos de desarrollo con los flags de impresión y
dos órdenes; la corrida histórica sin esos flags es un experimento aparte.
