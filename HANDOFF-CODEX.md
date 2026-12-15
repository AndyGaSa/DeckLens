# DeckLens Recognition V7 · relevo para Codex

[Base V6 congelada](https://github.com/AndyGaSa/DeckLens/blob/2a1ee7bff7206c97f7509b71af64c639a521fcec/HANDOFF-CODEX.md).
Sin Oracle, merge ni despliegue. Los cinco casos ciegos se conservan
cerrados hasta congelar un candidato y comprobar regresiones.

**Fase 1 cerrada:** [diagnóstico y paneles por formato](tools/recognition-v7/reports/DIGITAL-FORMAT-DIAGNOSIS.md).
El modo ya acertaba las 12 capturas. En 11 rejillas con píldoras doradas
el lector no entendía «×N», así que devolvía 1. La restante usa círculos
oscuros y el lector antiguo no puede emitir el 5 visible; el líder no
aparece en la captura. No se debe fabricar un líder ni completar a 50.

**Fase 2 cerrada:** [lector y controles](tools/recognition-v7/README.md).
Píldoras explícitas, discos, dos segmentaciones, plantillas y OCR local
se evalúan por separado. La CNN sintética (66,11 % bruto en fuentes y
estilos nuevos) no pasó su calibración: se abstiene y no participa.
Discos en sombra. El modo candidato experimental modifica solo cantidades
con multiplicador explícito; nada se activa por defecto.

**Fase 3 cerrada:** [ablaciones, regresiones y congelación](tools/recognition-v7/VALIDATION.md).
11/12 capturas digitales exactas de extremo a extremo (0/12 en la base);
153 errores de cantidad corregidos, queda 1. Los 34 originales conservan
exactamente las mismas salidas (22/34 exactos); las dos fotos nuevas
también quedan idénticas. Candidato `88ded18` fijado en el
[recibo](tools/recognition-v7/reports/freeze.json) antes de abrir los cinco.

**Fase 4 cerrada:** [única prueba ciega](tools/recognition-v7/BLIND.md).
V6 0/5 → V7 **5/5** exactas; 70 errores de cantidad → 0.
Sin omisiones, extras ni fallos en ambos brazos. Mejora independiente para
las píldoras, no evidencia general sobre otras interfaces. Sin reajustes
sobre el ciego. Los discos y la CNN no participan en el candidato.
