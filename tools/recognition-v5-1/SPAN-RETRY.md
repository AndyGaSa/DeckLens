# Candidato V5.1 · reintentar sólo un ajuste rechazado por span

Elimina la causa comprobada sin reordenar todos los ajustes válidos. Si el
primer ajuste alcanza el mínimo de puntos únicos pero no el span geométrico
de 52 px, vuelve a ajustar esa sola hipótesis con las correspondencias en
orden estable de entrada. Sólo admite el nuevo ajuste si supera los mismos
mínimos. Un ajuste inicial válido no se recalcula. Se mantiene la misma
supresión de solapes y conteo. No hay reglas por código, foto o lista, ni
segunda extracción de descriptores ni segundo escaneo.
`DECKLENS_STABLE_SPAN_RETRY_V51=1` sólo en el runner; por defecto no reintenta.

## Selección en siete casos de desarrollo

| Variante | Exactas | Error absoluto de copias | Empeoramientos frente a V4 |
|---|---:|---:|---:|
| V4 | 0/7 | 32 | 0 |
| V5 corregido | 2/7 | 22 | 1 |
| Aditivo · IVF base inmutable + exacto en altas | 1/7 | 24 | 0 |
| Orden estable global · V5 corregido | 1/7 | 22 | 0 |
| **Reintento por span · V5 corregido** | **2/7** | **21** | **0** |

Los tres experimentos vuelven a sacar **1 de las 2 copias** de OP18-088 y
conservan las cuatro recuperaciones de artes. Aditivo pierde las mejoras
incidentales en OP09-078 y OP17-040. El orden estable global también pierde
OP17-040. El reintento conserva ambas y **sólo altera OP18-088** en los siete
casos. No se usaron casos de validación/test para elegirlo.

[CSV](reports/preview-comparison.csv) · [recibo](reports/preview-summary.json) ·
[alternativa aditiva](alternatives/ADDITIVE-SIFT.md).

## Reproducir

Usa el índice V5 corregido (con sus miniaturas), el flag indicado y
[el runner de tres brazos](BENCHMARK-GATE.md). El brazo V4 usa el índice
base congelado y ningún flag; V5 corregido usa el mismo índice corregido
sin el flag. La opción de orden global fue sólo diagnóstica: equivale a
`np.argsort(owners, kind="stable")` en la formación de grupos.

La cantidad esperada no llega al detector. Los dos reservados siguen
cerrados. La decisión final depende del benchmark histórico completo.

## Resultado histórico

El reintento pasó los tres criterios en los 34 casos: 21 exactas,
cuatro recuperaciones conservadas y ningún código peor que V4. Frente a
V5 corregido el único cambio fue OP18-088 (0→1 de 2). La omisión ahora
figura como cantidad parcial: por eso las omisiones bajan en uno y el
número de cantidades erróneas sube en uno, mientras el error absoluto
baja 71→70. No se resuelve aún la segunda copia.

[Decisión y tablas completas](reports/FULL-QA.md).
