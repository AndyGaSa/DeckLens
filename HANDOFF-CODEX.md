# DeckLens Recognition V5 · relevo para Codex

**Estado:** protocolo congelado y replay de base verificado; fases de evaluación en curso. Sin merge,
despliegue, activación de OCR ni acceso a los dos mazos reservados.

- [Protocolo y verificación de entradas](tools/recognition-v5/README.md)
- [Reproducción de las 100 filas de V4](tools/recognition-v5/V4-BASELINE.md)
- [OCR circular independiente: 4 correcciones, 0 regresiones, 11 abstenciones en el positivo](tools/recognition-v5/CIRCULAR-OCR.md)
- [Diagnóstico físico: 28 grupos, dos fotos de desarrollo](tools/recognition-v5/physical/README.md)
- [Hashes del experimento](tools/recognition-v5/reports/freeze.json)
- [Handoff V4 inmutable](https://github.com/AndyGaSa/DeckLens/blob/dbbfe49342182d30c1cd1948d01bd0189be34fa4/HANDOFF-CODEX.md)

El banco Dot anterior registra **19/34 exactas, 26 cantidades erróneas,
12 omisiones y 2 extras**. Oracle D registra **23/34, 22, 11 y 2**
respectivamente, con otro índice y configuración: no se mezclan las bases.
El preflight V5 verificó byte a byte los 37 archivos del banco, 5.486
entradas del cache (5.476 JPG y diez entradas de índice, catálogo, modelo
y recursos regionales), y los hashes del código. No abrió los reservados.

## Pendientes de esta iteración

1. El replay local reconcilió las 100 filas de V4. Falta finalizar la corrida del detector en frío.
2. OCR circular congelado: 4 correcciones en una captura positiva nueva,
   11 abstenciones; 14 abstenciones en el negativo. Resultado estable tras
   recompresión. Es replay de geometría anotada; no activar en runtime.
3. Verificar artes oficiales en recortes y separar sus efectos de los
   cambios del índice con altas de control y distinto orden.
4. Pilas físicas: 3–4 aciertos aceptados, 0 errores aceptados y 24–25
   abstenciones sobre 28 grupos ya anotados. La discrepancia fue demasiado
   frecuente para recomendar mostrar todas las alertas. Sin cambio activo.
5. Integración comunitaria de ensayo en rama aparte desde `main`; ninguna
   recopilación activada en DeckLens.
