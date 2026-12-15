# DeckLens Recognition V5.1 · relevo para Codex

[Aislamiento de catálogo y pruebas](tools/recognition-v5-1/README.md) ·
[plan](PLAN-V5.1.md) · [informe final de V5](https://github.com/AndyGaSa/DeckLens/blob/e7d3a0de5c3493d1ef66f142fdb913d1c84c0ec7/HANDOFF-CODEX.md).

Preflight: 37 fotos y dos catálogos validados por hash. Dos mazos reservados
intactos. Se mantienen los experimentos en esta rama, sin merge ni despliegue.
[Inventario OP18 y huecos verificables](tools/recognition-v5-1/inventory/README.md).
[Pruebas mixtas y exportación TXT](tools/recognition-v5-1/MIXED-PRINT-QA.md).

[Diagnóstico y ablación de OP18-088](tools/recognition-v5-1/reports/INDEX-DIAGNOSTIC.md):
no cambian los vecinos de los descriptores afectados; el orden inestable
de correspondencias cambia el ajuste geométrico. El orden estable restaura
una de las dos copias visibles. Conservamos ambos resultados en el informe,
sin cambiar el comportamiento por defecto.

[Candidato seleccionado tras siete casos](tools/recognition-v5-1/SPAN-RETRY.md): reintento limitado al fallo de span. Se están midiendo los tres brazos completos en serie.
