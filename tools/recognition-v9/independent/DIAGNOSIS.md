# Diagnóstico posterior al sello · 44 mazos

[Inventario anónimo de errores](failure-ledger.csv) ·
[Herramienta de traza local](posthoc_trace.py) · [Generador del inventario](failure_ledger.py).
Se analizaron los errores contra la lista inscrita, no se reetiquetó
ningún caso y no se cambió ningún parámetro. Las trazas se produjeron
por separado después de puntuar y no sustituyen las predicciones
selladas. Solo se atribuye una etapa si el replay conserva la salida. Los 30 mazos con errores se releyeron solo para diagnóstico;
los 30 reprodujeron los mismos conteos finales.

## Qué cambió V9

| Caso | Salida base → V9 / registro | Causa observada |
|---|---|---|
| add-041 · OP13-099 | 1 → 2 / 1 | Regresión de conteo físico. `mixed_print_left` aceptó un testigo de tira a x=243 en la vista rectificada (correlación 0,734, 7/7 bandas). Se ve una sola copia y, a la izquierda, el borde de una carta distinta junto al playmat. La correlación no prueba repetición. No cambió la identidad de la carta. |
| add-021 · ST21-017 | 0 → 3 / 2 | Recuperación de una identidad omitida mediante SIFT local en extremo de fila (13 inliers); su cálculo atribuyó una copia de más. Reduce el error en copias sin hacer exacto el mazo. |
| add-022 · OP11-106 | 1 → 3 / 4 | `mixed_print_left` encontró evidencia parcial en franjas y sumó dos copias. La lista registrada sigue a una de distancia. No se afirma que la cuarta sea visible en su totalidad. |

## Censo del combinado

- **27 omisiones de código**: cinco son líderes. En **26/27** está
  presente el código en ambos índices; eso no demuestra que la
  ilustración exacta esté cubierta. **P-094** (add-026) falta de ambos
  índices. Se distingue falta de catálogo de falta de evidencia local.
  En 25 omisiones con código indexado se observaron intentos de
  correspondencia que no superaron las puertas de geometría, sin una
  propuesta elegida para ese código. En add-009 (OP13-040) la traza no
  permite atribuir una etapa concluyente. Esta clasificación indica el
  filtro observado; no afirma que cada correspondencia fallida caiga
  sobre la carta correcta.
- **34 cantidades**: 20 sobreconteos y 14 subconteos. Solo tres
  discrepancias están relacionadas con cambios de V9. Para las demás,
  reconocer el código no demuestra qué borde, brillo, oclusión o
  disposición disparó el número.
- **1 código extra**: ST11-001 en add-039. En la misma foto se omitió
  el líder registrado OP07-019 y el código OP10-032. La traza aceptó el
  extra y las correspondencias de las omisiones no superaron geometría;
  eso no demuestra que el extra provenga de una sustitución de la
  misma región. No se suma una causa por coincidencia de mazo.

## Patrones visibles, sin atribuirlos automáticamente

- **OP15-075 (El Thor):** tres omisiones en las fotos add-005, add-007
  y add-013. Se ven las pilas de cuatro en acabado reflectante y
  escalonadas a la izquierda; add-008 sí lee el mismo código con otra
  apariencia. Es evidencia para investigar impresión y reflejos, no
  prueba de que falte un arte exacto del catálogo.
- **OP15-066 (Satori):** en add-007 y add-008 no se leyó una
  ilustración alternativa visible; en add-013 se leyó el arte estándar.
  No se da por demostrado ni el arte exacto del índice ni el filtro
  algorítmico solo a partir de este contraste.
- **OP06-047 (Pudding):** tres omisiones y un subconteo. En add-032
  hay variantes indexadas y hasta 18 votos, pero el ajuste no supera dos
  inliers; es un rechazo de geometría, sin causa óptica aislada.
- **OP13-002 (Ace):** el líder oscuro y reflectante se ve en add-033
  y add-036. En add-036 las hipótesis indexadas reciben hasta 19 votos
  y no superan dos inliers. No se suple un líder porque falte del listado.

La lista inscrita indica qué debería estar, no cuántas caras de una
pila quedan expuestas. Una carta sin región localizada, una impresión
ausente y una copia oculta no son la misma causa. Clasificamos como
«no verificada» la causa visual que no pudo observarse directamente.
Sin imágenes ni capturas publicadas. El candidato queda inalterado y
los 44 se consideran vistos para cualquier evaluación futura.
