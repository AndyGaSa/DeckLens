# DeckLens Recognition V6 · relevo para Codex

[Protocolo V6](tools/recognition-v6/README.md) ·
[Entrega V5.1 congelada](https://github.com/AndyGaSa/DeckLens/blob/c698d666f0192ebdd1e7b3b35bcab2b2a8d77db4/HANDOFF-CODEX.md).

**Fase 1 cerrada:** [V4 y V5.1, 1/2 exactas cada uno](tools/recognition-v6/phase1/README.md).
La captura completa es exacta; la foto física da 44/51 respecto a lo
registrado. No hubo cambios de parámetros. La pareja no se reutilizará
para selección ni entrenamiento. Continúa la auditoría de catálogo.

**Fase 2 cerrada:** [catálogo y regresiones](tools/recognition-v6/phase2/README.md).
Recuperé 63/92 claves ausentes y verifiqué P-114 JA aparte. Se auditaron
las 18 expansiones en EN/JA, distinguiendo metadatos de artes verificadas.
El índice de 5.544 pasó 21→22/34 exactas, cero empeoramientos por código.
La única mejora (P-048) usó una impresión antigua; no es prueba de las
artes nuevas. Continúa la ampliación del benchmark.

**Fase 3 cerrada:** [53 casos principales, 19 nuevos, 5 ciegos](tools/recognition-v6/phase3/README.md).
Recuperé 147 enlaces históricos. Excluidos del mínimo: editorial y renders.
La muestra ciega nueva es digital. En los 14 nuevos de desarrollo, 1 exacto;
las 12 capturas digitales siguen fallando principalmente en cantidades.
No se escanearon los ciegos ni se reutilizó la pareja de fase 1.

**Fase 4 cerrada:** [conteo físico y pipeline ordinal](tools/recognition-v6/phase4/README.md).
14 errores inspeccionados; la prueba en sombra de conservar recuentos
previos no cambió ninguna salida final en 25 fotos de desarrollo. No había
ejemplos reales con autorización documentada: no se entrenó. Sigue el OCR.

**Fase 5 cerrada:** [OCR circular en sombra](tools/recognition-v6/phase5/README.md).
El caso antiguo pasa la cuadrícula y corrige 1 cantidad proyectada.
Dos nuevas capturas circulares ya eran exactas en ambos brazos; tres
negativos rectangulares no cambiaron. Las variantes comprimidas tampoco.
No hay mejora independiente demostrada; nada se activa. Sigue la integración
comunitaria local, en otra rama.
