# DeckLens Recognition V5 · relevo para Codex

**Estado:** base V4 reproducida en frío; catálogo en prueba. Sin merge,
despliegue, activación de OCR ni acceso a los dos mazos reservados.

- [Protocolo y verificación de entradas](tools/recognition-v5/README.md)
- [Detector completo y reproducción de las 100 filas de V4](tools/recognition-v5/V4-BASELINE.md)
- [OCR circular: 4 correcciones con recuadros manuales; 0 con escáner de extremo a extremo](tools/recognition-v5/CIRCULAR-OCR.md)
- [Catálogo: matriz histórica, mejoras y regresiones](tools/recognition-v5/reports/CATALOG-REGRESSION.md)
- [Artes: recuperación controlada en desarrollo](tools/recognition-v5/reports/ART-DEV.md)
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

1. El detector en frío reprodujo las 34 salidas exactas de la traza
   original; el replay reconcilió también las 100 filas de cantidad.
2. OCR circular congelado: 4 correcciones en una captura positiva nueva,
   11 abstenciones; 14 abstenciones en el negativo. Resultado estable tras
   recompresión. Con el escáner completo, quedan 4 y 14 errores y no
   se corrige ninguno: la cuadrícula del positivo se rechaza antes del OCR.
3. El candidato inicial recuperó tres códigos en desarrollo frente a la
   base y al control, también en orden inverso. La ilustración correcta
   de Katakuri recuperó un cuarto código en una prueba dev separada.
   Índice corregido en evaluación sobre los 34 históricos.
4. Pilas físicas: 3–4 aciertos aceptados, 0 errores aceptados y 24–25
   abstenciones sobre 28 grupos ya anotados. La discrepancia fue demasiado
   frecuente para recomendar mostrar todas las alertas. Sin cambio activo.
5. [Laboratorio comunitario](https://github.com/AndyGaSa/DeckLens/blob/08f9055fd320b086f9cca30e28ceb85689ecfa37/HANDOFF-CODEX.md)
   desde `main`: 18 pruebas, ningún cambio a la app, sin recopilación real.
