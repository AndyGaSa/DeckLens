# DeckLens Recognition V5.1 · relevo para Codex

**V5.1 pasa la puerta histórica, sin activación:** 21/34 listas exactas,
las cuatro recuperaciones de arte de V5 y cero empeoramientos por código
frente a V4. OP18-088 pasó de 0 a **1 de las 2 copias visibles**: recupera
la detección de V4, no resuelve el subconteo. No se abrieron los dos mazos
reservados. Sin merge ni despliegue.

| Variante | Exactas | Omisiones | Extras | Errores de cantidad | Error absoluto de copias |
|---|---:|---:|---:|---:|---:|
| V4 | 19/34 | 12 | 2 | 26 | 81 |
| V5 corregido | 21/34 | 9 | 2 | 23 | 71 |
| **V5.1** | **21/34** | **8** | **2** | **24** | **70** |

OP18-088 cambia de omisión a cantidad parcial. De ahí que una categoría
suba pese a reducir el error absoluto. Ningún otro código cambió frente
a V5 corregido.

1. **Causa.** Las 16 combinaciones, las inversiones decisivas y el control
   de igual tamaño aislaron el orden inestable de las mismas
   correspondencias. No cambiaron los vecinos de los descriptores
   afectados. El primer ajuste perdió apoyo espacial y se descartó antes
   de suprimir solapes o contar.
   [Informe, CSV y traza](tools/recognition-v5-1/reports/INDEX-DIAGNOSTIC.md).
2. **Candidato.** Reintenta únicamente hipótesis con suficientes puntos que
   fallaron por extensión espacial; los ajustes válidos no se repiten.
   El orden estable global y el índice aditivo pierden mejoras incidentales
   al menos en uno de siete casos; el reintento preserva ambas. Activación
   opt-in, sin segundo escaneo ni reglas por carta.
   [Comparación en siete](tools/recognition-v5-1/SPAN-RETRY.md).
3. **Prueba completa.** Tres brazos en serie, 34 casos idénticos. V5.1:
   mediana 6,50 s, p95 15,48 s y 2.057 MiB de RSS local; una pasada no
   acredita un aumento de velocidad.
   [Matrices, hashes y comandos reproducibles](tools/recognition-v5-1/reports/FULL-QA.md).
4. **Cobertura.** Se inventariaron 5.480 referencias indexadas, incluidos
   los 119 códigos OP18 del snapshot, y 92 huecos locales comprobados.
   Se verificó el sample oficial P-114 sin incorporarlo al índice. No se
   afirma cobertura mundial de artes o lenguas.
   [Inventario y fuentes](tools/recognition-v5-1/inventory/README.md).
5. **Artes mixtas.** Cuatro ilustraciones separadas suman correctamente;
   las pilas sintéticas solapadas se subcuentan o introducen un falso
   positivo. El negativo de dos códigos del mismo personaje y la
   serialización TXT pasaron. También queda documentado por separado
   un duplicado en una foto real de desarrollo.
   [Prueba y CSV](tools/recognition-v5-1/MIXED-PRINT-QA.md).

**Verificación:** 148 pruebas. OCR circular sigue en sombra; comunidad
permanece en su rama desactivada.

**Siguiente decisión:** conservar V5.1 como candidato a una prueba
independiente sin cambiar sus condiciones. Los reservados requieren una
decisión aparte; para la segunda copia de OP18-088, investigar detección
de regiones separadas sin forzar cantidades.

[Handoff V5](https://github.com/AndyGaSa/DeckLens/blob/e7d3a0de5c3493d1ef66f142fdb913d1c84c0ec7/HANDOFF-CODEX.md).
