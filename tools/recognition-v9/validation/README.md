# Validación ejecutable V9 · 45/53 exactos

[Resumen y huellas](reports/summary.json) · [matriz por mazo](reports/matrix.csv) ·
[cambios por código y regresiones](reports/changes.csv).

Mismo banco histórico de 53, mismo SHA de índice, 2 CPU por lote y las
mismas librerías. El ejecutable de V9 contiene un interruptor local para
cada mecanismo. No se cuenta una proyección como resultado si la salida
real de `vision.analyze` no coincide. Sin tocar candidatos después de
medir los 53. Las 44 nuevas reservas de V8 no se abrieron.

| Escáner real | Exactas | Cantidades erróneas | Omisiones | Extras |
|---|---:|---:|---:|---:|
| Salida V8 | 39/53 | 25 | 10 | 2 |
| V9 digital solamente | 40/53 | 19 | 10 | 2 |
| V9 digital + físico | **45/53 (84,9 %)** | **15** | **8** | **1** |

**Cero listas exactas perdidas, cero regresiones individuales y cero
fallos de ejecución.** El candidato supera las metas 43 y 45 sin forzar
cuatro ni completar 50. Los cinco mazos nuevos que pasan a exactos con
físico son h04, h15, h21, h23 y h26; en h31 se recupera una cantidad
sin arreglar todo el mazo. **h07 no se resuelve**: el recorte coincide con
la zona, pero no alcanza evidencia de identidad. h32 y h34 conservan
los mismos fallos; no se usaron para ajustar nada.

Las mejoras físicas se concentran en fotos de desarrollo. Los dos
test físicos antiguos solo sirven como control de regresión; los cinco
ciegos V7 ya son históricos. El 84,9 % no representa una tasa sobre
fotografías desconocidas. El candidato queda apagado por defecto.

## Cartas separadas frente a doble detección

[Control con fotos ya disponibles](reports/separated-development.json):
h10 tiene dos grupos realmente separados, sin solapamiento y a 1,58
anchos entre centros. El total correcto 1+2 se conserva en ambos brazos.
En h25 las dos hipótesis de un código se contienen por completo y no
constituyen dos copias separadas; no se corrigió esa pila ni se activó
la suma espacial. Las tres pruebas del módulo existente siguen pasando.
No se incluyen recortes de las fotos en Git.

## Ejecución reproducible

1. Reutiliza el manifiesto **de los 53** y el catálogo bloqueado de V8:
   [README del benchmark existente](../../recognition-v8/phase5/README.md).
   El JSON de imagen no lleva referencias correctas. Fija el árbol
   candidato publicado: [7c676e2](https://github.com/AndyGaSa/DeckLens/tree/7c676e29f3d49ea73bca4f44ca871232c9a9ba78).
2. Ejecuta `tools/recognition-v8/phase5/benchmark.py scan` en la copia
   limpia y aislada. Para ambos brazos usa
   `DECKLENS_STABLE_SPAN_RETRY_V51=1`,
   `DECKLENS_DIGITAL_QUANTITY_V7=candidate` y
   `DECKLENS_DIGITAL_QUANTITY_V8=candidate`. Solo para combinado añade
   `DECKLENS_PHYSICAL_V9=candidate`, `DECKLENS_ROLE_V9=candidate` y
   `DECKLENS_LOCAL_OMISSION_V9=candidate`. No usar estos flags en producción.
3. Sella las salidas y puntúa aparte:
   `python tools/recognition-v9/validation/compare.py --digital "$DIGITAL" --combined "$FULL" --truth "$PRIVATE_TRUTH" --out "$REPORT"`.
   La evaluación exige las 53 filas y verifica que las entradas y
   dependencias coincidan. No subir JSON de predicción cruda, fotos ni
   anotaciones privadas.

145 pruebas del escáner pasaron; además se comprobaron el guard de
regresión y las herramientas de diagnóstico. Los tiempos se midieron
en procesos locales x86, con concurrencia por lotes; no equivalen a
latencia de producción en ARM64.
