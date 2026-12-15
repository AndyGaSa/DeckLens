# V5.1 · benchmark de decisión, 34 mazos históricos

| Variante | Exactas | Omisiones | Extras | Cantidades parciales/erróneas | Error absoluto de copias |
|---|---:|---:|---:|---:|---:|
| V4 congelado | 19/34 | 12 | 2 | 26 | 81 |
| V5 corregido | 21/34 | 9 | 2 | 23 | 71 |
| **V5.1 · reintento de span** | **21/34** | **8** | **2** | **24** | **70** |

**Pasa la puerta histórica:** conserva las cuatro recuperaciones de arte y
las mejoras incidentales de OP09-078 y OP17-040. Cero empeoramientos por
código y mazo frente a V4. La única diferencia con V5 corregido fue
OP18-088: esperadas 2, base 1, corregido 0, V5.1 1. Pasar una omisión a
conteo parcial incrementa «cantidades erróneas» en uno, pero reduce el
error absoluto y es una detección útil. La segunda copia sigue pendiente.
No hubo cambios en validación ni en test heredados; los dos mazos nuevos
seguían cerrados. No confundir los 34 con una evaluación independiente.

| Variante | Mediana | p95 interpolado | RSS pico |
|---|---:|---:|---:|
| V4 | 7,42 s | 15,79 s | 2.059 MiB |
| V5 corregido | 7,01 s | 16,39 s | 2.059 MiB |
| V5.1 | 6,50 s | 15,48 s | 2.057 MiB |

Tres procesos ejecutados en serie, sin escaneos concurrentes, mismo orden
de imágenes, x86_64, Python 3.12.16, OpenCV 4.12.0, NumPy 2.2.6, FAISS
1.13.2. Estas latencias son una sola pasada por brazo, no prueba de una
mejora de velocidad. Las salidas V4 y V5 coincidieron con las originales.
El hash de geometría del candidato evaluado coincide con el de la rama.
Las dos bases se midieron sin flags; sólo V5.1 recibió
`DECKLENS_STABLE_SPAN_RETRY_V51=1`.

- [Resumen y recibo con flags, hashes, tiempos y particiones](narrow-full-summary.json)
- [CSV por mazo](narrow-full-deck-matrix.csv)
- [CSV por código y cantidades absolutas](narrow-full-code-counts.csv)
- [Reproducción](../BENCHMARK-GATE.md) · [entradas y catálogos](preflight.json)
- [Primera divergencia y análisis de vecinos](INDEX-DIAGNOSTIC.md)

**Decisión:** V5.1 es apto para proponerse a evaluación independiente,
no para activarse automáticamente. Mantener el modo experimental apagado,
los reservados cerrados y producción sin cambios.
