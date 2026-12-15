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
| **V5 corregido 5.480** | **21/34** | **9** | **2** | **23** |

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

## Resultado corregido

Cuatro códigos omitidos recuperados por sus nuevas ilustraciones:
OP17-103 0→4, OP14-037 0→2, OP15-113 0→1 y OP11-041 0→1.
Otros dos conteos se corrigieron usando impresiones ya indexadas
(OP09-078 y OP17-040). La omisión nueva de OP18-088 (1→0, esperado 2)
deja el balance **12→9**. No perdió ninguna de las 19 listas exactas;
dos nuevas son exactas. No produjo códigos extra nuevos ni fallaron scans.
Todos los cambios se dieron en desarrollo. Las siete capturas digitales,
la validación heredada y los dos tests heredados conservaron sus resultados.
Los dos mazos reservados nuevos permanecen sin abrir.

CPU x86, mismo motor que V4 `dbbfe493` y dependencias congeladas, sin
activación de experimentos. Tiempo escaneado base/candidato: mediana
6,75/6,82 s; p95 interpolado 14,47/17,17 s. Se solaparon procesos,
por lo que los tiempos sirven de registro, no para atribuir un aumento
causal a las cuatro imágenes. Pico RSS 2.060/2.061 MiB aproximadamente.

[Resumen corregido](catalog-corrected/catalog-regression.json) ·
[matriz por mazo](catalog-corrected/catalog-regression-matrix.csv) ·
[mejoras y regresiones por código](catalog-corrected/catalog-regression-changes.csv) ·
[comandos de reproducción](../README.md#regresión-de-un-catálogo-ampliado).

**Decisión:** conservar V4 como base activa. V5 corregido es el mejor
candidato local, pero OP18-088 sigue siendo una regresión y no hay ganancia
que proceda de una prueba independiente. El siguiente experimento debe
aislar la pérdida de región para OP18-088 sin ajustar con test y validar la
protección general de regiones ya reconocidas.
