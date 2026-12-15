# DeckLens Recognition V8 · relevo para Codex

[Base V7: 2222f39d](https://github.com/AndyGaSa/DeckLens/blob/2222f39d3a5e0e90ae9e8c8b21906c97bd134caf/HANDOFF-CODEX.md).
Los cinco ciegos ya usados en V7 se consideran regresión histórica,
excluida de nuevas selecciones y afirmaciones independientes.

**Fase 1:** [release independiente sobre main](https://github.com/AndyGaSa/DeckLens/blob/ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb/HANDOFF-CODEX.md).
Solo código de píldoras doradas y llamada opt-in después del límite de
copias; apagado por defecto y reversible. Ningún cambio de catálogo,
índice, interfaz ni contadores experimentales. [Prueba de solo lectura y
reversión para Muse](https://github.com/AndyGaSa/DeckLens/blob/ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb/tools/digital-release/MUSE-READONLY.md).
71 pruebas pasaron y el [smoke local](https://github.com/AndyGaSa/DeckLens/blob/ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb/tools/digital-release/local-smoke.json)
confirmó 14/14 salidas sin cambios en sombra; 0→11/12 exactas al proyectar
el candidato digital. No se comprobó el volumen vivo o ARM64 de Oracle.
Nada de merge, Oracle o despliegue.

**Fase 2:** [interfaces digitales en sombra](tools/recognition-v8/phase2/README.md).
Discos TCG+, rectángulos y cifras sin insignia, más póster con panel
incrustado de dos escalas. En la captura TCG+ V7 de desarrollo, 17/17
insignias leídas y una corrección válida de 3→5; no aparece el líder y
no se inventa. Tres correcciones de cantidad en el diagnóstico anterior
de V5; abstención en los cinco controles V6. Rectángulos y cifras
sueltas solo verificados con fixtures sintéticos. Píldoras V7 intactas.
Las propuestas nuevas no alteran las listas.

**Fase 3:** [admisión de pilas reales](tools/recognition-v8/phase3/README.md).
62 regiones verificadas de V7 solo para QA. No hay pilas con autorización
documentada para entrenar: 0/500. Flujo local para consentimiento,
verificación visual, revocación y separación por foto, jugador y evento.
Meta 125 por cantidad 1–4, con 100+25 para desarrollo/evaluación si existen
grupos independientes suficientes. >4 explícitos van a un banco aparte.
No se activa recopilación ni se publican fotos o identidades.

**Fase 4:** [comparador físico y exportación ONNX](tools/recognition-v8/phase4/README.md).
Sin 500 pilas reales autorizadas no se entrenó, no se midió precisión
de modelos reales y no se activó nada. Se dejó la comparación del
contador actual, ordinal ligero y MobileNetV3-Small con control de
consentimiento, separación por grupos, confusión, abstención, mazos
completos, CPU y RAM. Una prueba de exportación/paridad ONNX con
MobileNet **sin entrenar** pasó en CPU local. No se subieron pesos.
