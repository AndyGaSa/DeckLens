# DeckLens Recognition V7 · relevo para Codex

[Base V6 congelada](https://github.com/AndyGaSa/DeckLens/blob/2a1ee7bff7206c97f7509b71af64c639a521fcec/HANDOFF-CODEX.md).
Sin Oracle, merge ni despliegue. Los cinco casos ciegos se conservan
cerrados hasta congelar un candidato y comprobar regresiones.

**Fase 1 cerrada:** [diagnóstico y paneles por formato](tools/recognition-v7/reports/DIGITAL-FORMAT-DIAGNOSIS.md).
El modo ya acertaba las 12 capturas. En 11 rejillas con píldoras doradas
el lector no entendía «×N», así que devolvía 1. La restante usa círculos
oscuros y el lector antiguo no puede emitir el 5 visible; el líder no
aparece en la captura. No se debe fabricar un líder ni completar a 50.
