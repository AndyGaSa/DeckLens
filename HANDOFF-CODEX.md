# DeckLens Detection V3 · relevo para Codex

**Decisión: no activar la segunda pasada clásica.** En los mismos 34 mazos
(37 fotos congeladas, catálogo ampliado de 5.476 JPG), A y B sombra
terminaron en **19/34 listas exactas**; **12 omisiones**
siguen abiertas, con **0 recuperadas** y **0 salidas modificadas**.
No se tocó el contador. Rama aislada, sin merge, despliegue, recopilación ni
API de pago. Los modelos sintéticos siguen apagados.

## Medición

- **A:** geometría/SIFT existente. **B:** contornos, bordes y geometría,
  propuestas independientes del código. Respeta las zonas ya aceptadas.
  Rectifica las zonas libres y compara top 10 visual, color y OCR local
  opcional. No deduce copias ni usa el total del mazo. El alcance sombra
  nunca altera el listado.
- En **27 fotos físicas** generó 168 propuestas;
  156 tocaron regiones ya detectadas. Clasificó
  12 libres; 12 apuntaron a códigos ajenos al
  mazo y todos se descartaron. En 3/11 rectángulos revisados de
  omisión hubo solapamiento espacial aproximado, no identidad confirmada.
  El CSV separa candidatos falsos de falsos positivos realmente añadidos (0).
  Mediana de la pasada **129 ms**, p95 **221 ms** x86.
  RSS pico del proceso A/B: 2061/2061 MiB.
  Corridas con trazas; no es una medición de latencia de producción.
- **Piloto de regiones raw**, emparejamiento uno a uno a IoU ≥ 0,50,
  3 imágenes de desarrollo (46 frentes). Revisión visual por agentes, no
  anotaciones humanas ni test independiente. El IoU se promedia entre aciertos.

| Piloto | Recall A / B | Precisión A / B | IoU medio A / B |
|---|---:|---:|---:|
| Total | 38/46 / 30/46 | 38/43 / 30/31 | 0.927 / 0.872 |
| Física | 27/30 / 15/30 | 27/27 / 15/16 | 0.901 / 0.825 |
| Digital | 11/16 / 15/16 | 11/16 / 15/15 | 0.993 / 0.919 |

No existe verdad humana exhaustiva de regiones de los 34 mazos; no atribuir
el recall del piloto al lote completo. En el lote, el test heredado siguió
sin mejorar; el holdout nuevo (Singapur físico y Alicante digital) quedó
reservado sin puntuación y fuera de ajustes.

## Modelos y datos

- **C:** YOLOX-Nano (416) y NanoDet-Plus (320) localizan una sola clase,
  carta, sin saber su código. Código upstream Apache 2.0; permiso de los
  pesos publicados no verificado, no se bajaron. Ambos grafos ONNX con
  pesos aleatorios pasaron ejecución con un tensor cero en CPU x86.
  Mediana de grafo, sin decodificador: 17.5 y
  11.1 ms. No son métricas de precisión, ni prueba
  ARM64. Recetas reproducibles desde cero y versiones fijadas; ningún
  entrenamiento con imágenes.
- Anotador local probado en Chromium: dibuja y ajusta cuatro esquinas,
  pila/individual, parcial, DON, premio, cantidad y verificación. COCO y OBB.
  Hay **502 propuestas sin verificar** en 31 fotos de desarrollo, ligadas al SHA,
  preparadas para revisión privada. No confundir con 500 aportaciones reales:
  **0 recortes con permiso de entrenamiento**. Separar conservación y
  entrenamiento; prototipo local con retirada/caducidad, sin endpoints.

Repetición exacta, configuración de datos y modelos:
[README](tools/detection-v3/README.md), [anotador](tools/detection-v3/ANNOTATION.md),
[modelos](tools/detection-v3/TEST-DETECTORS.md).
Priorizar propuestas con bordes interrumpidos y negativos parecidos a cartas,
sin abrir el holdout para calibrar ni ajustar ahora el contador.
