# DeckLens Recognition V5 · relevo para Codex

**No activar cambios en producción.** El catálogo corregido llegó a
**21/34 listas exactas frente a 19/34**, no perdió ninguna de las exactas de V4
y bajó de 12 a 9 omisiones y de 26 a 23 cantidades erróneas. OP18-088
empeoró (1→0 de 2) y toda la mejora fue en desarrollo. Los dos mazos
reservados nuevos siguen cerrados. No hubo merge, despliegue, recopilación
ni entrenamiento.

| Catálogo / mismo motor | Exactas | Omisiones | Extras | Cantidades erróneas |
|---|---:|---:|---:|---:|
| V4 5.476 | 19/34 | 12 | 2 | 26 |
| V5 inicial 5.480 | 20/34 | 11 | 2 | 25 |
| **V5 corregido 5.480** | **21/34** | **9** | **2** | **23** |

## Resultados

1. **Base congelada.** La corrida x86 reprodujo las 34 salidas V4
   (códigos, cantidades, rotación y modo) y el replay reprodujo las 100
   filas de métricas. Oracle D es otra configuración, no la base de este A/B.
   [Reproducción](tools/recognition-v5/V4-BASELINE.md) ·
   [preflight y hashes](tools/recognition-v5/README.md).
2. **OCR circular.** En una nueva captura, el replay de recuadros
   anotados corrigió 4 cantidades sin errores nuevos y se abstuvo en 11;
   el negativo se abstuvo en 14. Tras pasar las dos capturas por el
   escáner real, quedaron **4 y 14 errores, sin ninguna corrección del
   OCR**. La cuadrícula del positivo se rechazó antes de leer dígitos.
   [Controles, CSV y trazas](tools/recognition-v5/CIRCULAR-OCR.md).
3. **Artes.** OP17-103, OP14-037, OP15-113 y OP11-041 ya se recuperan
   en sus fotos completas de desarrollo, también invirtiendo el orden de
   las altas. El control de igual tamaño no recuperó esos códigos. OP14-037
   se probó con imagen oficial; los otros tres, con copias verificadas por
   correspondencias visuales, no por identidad de bytes con Bandai.
   [Variantes, fuentes y generador](tools/recognition-v5/reports/ART-DEV.md) ·
   [matriz histórica, diferencias por código, latencia y RAM](tools/recognition-v5/reports/CATALOG-REGRESSION.md).
4. **Cantidades físicas.** Con 28 pilas de dos fotos de desarrollo, los
   votos acertaron 3–4 cuando se pronunciaron y se abstuvieron en 24–25.
   La discrepancia fue demasiado frecuente para señalarla toda o aplicar
   cantidades automáticamente. [Prueba por compresión e índice](tools/recognition-v5/physical/README.md).
5. **Comunidad.** [Rama aparte desde main](https://github.com/AndyGaSa/DeckLens/blob/08f9055fd320b086f9cca30e28ceb85689ecfa37/HANDOFF-CODEX.md).
   Laboratorio HTTP ficticio desactivado: corrección/TXT sin consentimiento,
   deduplicación, conflictos, revisión, exportación y borrado del recorte
   aunque quede apoyo de otra persona. Aún no conectado al escáner real.

**Verificación:** 136 pruebas de la rama de reconocimiento (106 app,
19 herramientas V2, 1 V4, 10 V5). En comunidad, 77 pruebas de la rama,
18 de ellas de comunidad/consentimiento, incluidas tres de ida y vuelta
HTTP con SQLite desechable.

**Siguiente decisión:** conservar V4 y tratar el catálogo corregido como
candidato. Aislar la regresión OP18-088 y probar una protección general de
regiones existentes antes de considerar una evaluación independiente.
Mantener OCR en sombra y los contadores físicos apagados.

[Handoff de V4](https://github.com/AndyGaSa/DeckLens/blob/dbbfe49342182d30c1cd1948d01bd0189be34fa4/HANDOFF-CODEX.md).
