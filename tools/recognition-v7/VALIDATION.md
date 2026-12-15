# Validación V7 y decisión de congelación

Evalúa por separado la geometría compartida (ablaciones), la ejecución
real del escáner y la regresión histórica. El candidato conserva **sólo**
píldoras explícitas; que una proyección circular acierte un caso no
autoriza seleccionar ese lector sin datos independientes.

## Desarrollo y matriz de variantes

Se conservan los mismos archivos y catálogo de V6. En las 12 capturas
de desarrollo el candidato de píldoras pasa de 0 a 11 listas exactas,
y corrige 153 de 154 errores de cantidad sin introducir otro por código.
El caso restante es una interfaz circular cuyo líder no está visible;
la proyección circular corrige la única cantidad, pero no se aplica.

| Variante | Exactas (12) | Cantidades erróneas | Lecturas aceptadas |
|---|---:|---:|---:|
| Base | 0 | 154 | 0 |
| Plantillas + color sin ventana de vecinas | 0 | 100 | 68 |
| Plantillas + contraste gris | 0 | 154 | 12 |
| OCR local + color | 0 | 92 | 77 |
| Acuerdo OCR y plantillas | 0 | 92 | 74 |
| CNN sintética con abstención | 0 | 154 | 0 |
| Solo proyección de círculos | 0 | 153 | 16 |
| Píldoras + plantillas + color y vecinas | **11** | **1** | 153 |
| Proyección de los dos formatos | **11** | **0** | 169 |

Queda una omisión registrada (el líder no visible), cero extras en todas
las opciones. La ablación de dos formatos, no el candidato de escritura,
deja correctas todas las cantidades visibles de los doce mazos. Las dos fotos nuevas
quedan idénticas. Mediana del lector del candidato en capturas 36,9 ms,
p95 62,9 ms en esta muestra pequeña con dos CPU; Tesseract aquí necesitó
~1,83 s de mediana para las regiones y no se incluye.
El [estrés JPEG sintético](reports/synthetic-jpeg-stress.json) conserva cero
lecturas incorrectas, pero se abstiene más al reducir resolución; usa
cuadriláteros fijos y no mide recuperación del detector.

## Reproducción

Usa el manifiesto histórico y los 37 archivos de imagen fijados en la
huella V6, con 34 casos y las fotos de líder donde corresponda. Monta el
mismo catálogo ampliado de 5.544 en ambos brazos. Conserva los logs
privados, porque el benchmark histórico incluye URLs y referencias.

    export DECKLENS_STABLE_SPAN_RETRY_V51=1
    export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
    DECKLENS_DIGITAL_QUANTITY_V7=off taskset -c 0,1 python tools/recognition-v2/bench.py _worker \
      "$BASE_REPO" "$CACHE" "$HIST_PHOTOS" "$HIST_MANIFEST" "$HIST_LOCK" all "$BASE_RESULTS" --trace
    DECKLENS_DIGITAL_QUANTITY_V7=candidate taskset -c 0,1 python tools/recognition-v2/bench.py _worker \
      "$PINNED_CANDIDATE_REPO" "$CACHE" "$HIST_PHOTOS" "$HIST_MANIFEST" "$HIST_LOCK" all "$CANDIDATE_RESULTS" --trace
    python tools/recognition-v7/compare_historical.py --base "$BASE_RESULTS" \
      --candidate "$CANDIDATE_RESULTS" --out "$SANITIZED_HIST"

Las ablaciones generan predicciones sin etiquetas con
`evaluate_development.py extract` y luego se puntúan aparte con
`evaluate_development.py score`. El brazo candidato también se reejecuta
a través del escáner, con `scan_without_labels.py`. Usa `freeze_gate.py`
para verificar equivalencia con la proyección elegida, cero regresión
histórica y exactitud ≥10/12. Escribir el recibo de congelación antes de
abrir ninguno de los cinco casos reservados.

## Resultado de la puerta de entrada al ciego

- [Ablaciones por caso](reports/development-ablation.csv), [resumen](reports/development-ablation.json) y
  [matriz de confusión de cantidades](reports/development-quantity-confusion.csv).
- [34 originales](reports/historical-34-matrix.csv): **22/34 exactas en
  ambos brazos**, sin cambiar ninguna cantidad ni ningún código. Ocho
  omisiones, dos extras y 23 cantidades erróneas en ambos. [Recursos y
  huellas](reports/historical-34-summary.json). Afinidad de 2 CPU por brazo.
  Mediana 7,20→7,41 s; p95 16,53→16,94 s; RSS pico ~2.068 MiB en
  ambos. Una pasada por brazo, ejecutados simultáneamente en dos CPU
  distintas por proceso; no demostrar una diferencia estable de latencia.
- La ejecución real con el candidato coincide exactamente con la
  proyección para los 14 archivos de desarrollo. Fotos 1/2 exacta antes
  y después, mismos códigos y cantidades.
- [Candidato congelado antes de abrir el test](reports/freeze.json):
  base `2a1ee7b`, lector de píldoras `88ded18`, catálogo de 5.544.
  Los discos se quedan en sombra. No se cambiarán las reglas usando el ciego.
