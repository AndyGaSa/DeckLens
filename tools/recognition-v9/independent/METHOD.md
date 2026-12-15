# Reproducir la evaluación independiente V9

1. Comprueba [el freeze publicado antes de inferir](https://github.com/AndyGaSa/DeckLens/tree/11a6b44c40d0b3c3e163adfb18a50b747cd71423/tools/recognition-v9/independent).
   Monta copias limpias en los commits indicados por brazo. Usa las
   versiones de `dependencies.txt`, Python y plataforma de `freeze.json`;
   comprueba las huellas SHA256 del intérprete, OpenCV, el lock de recursos
   y los archivos mayores. El scanner de V9 es el mismo que se probó
   en los 53; no se usa el código de la rama release para esta evaluación.
2. Usa el manifiesto **de imágenes** de las 44 reservas de la
   [admisión V8](../../recognition-v8/phase5/README.md).
   Verifica su SHA y las 44 imágenes originales, sin montar el JSON de
   registros en la inferencia. Pasa exactamente los mismos bytes, misma
   secuencia y mismo catálogo de 5.544 referencias a cada brazo.
3. Por brazo, exporta **solo** sus variables `DECKLENS_*` de
   `freeze.json`. Usa un proceso por brazo, un par de CPU distinto y
   `OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0`.
   Ejecuta el runner congelado desde la copia V9:
   ```sh
   taskset -c "$CPU_PAIR" "$PYTHON" tools/recognition-v8/phase5/benchmark.py scan \
     --repo "$ARM_WORKTREE" --commit "$ARM_COMMIT" \
     --images "$PRIVATE_IMAGES" --manifest "$IMAGE_MANIFEST" \
     --manifest-sha256 "$IMAGE_MANIFEST_SHA" \
     --cache "$FROZEN_CACHE" --cache-lock "$INDEX_LOCK" \
     --cache-lock-sha256 "$INDEX_LOCK_SHA" --out "$ARM_PREDICTIONS"
   ```
   El runner valida cada archivo del lock y cada foto. Puntuamos
   `counts` (salida real), no `projected` ni `poster`. El brazo digital
   es V8 activo mediante el adaptador V9, sin ninguna pasada física V9.
4. Guarda los resultados privados en solo lectura y publica un único
   recibo SHA256 con tamaño de partición y número de errores de ejecución
   por brazo; verifica su commit remoto antes de abrir las etiquetas.
   Las huellas de esta corrida incluyen latencias y, por tanto, nuevos
   recibos pueden tener hashes distintos incluso si las predicciones
   coinciden. El hash es de los bytes de la corrida, no una comparación
   que obligue a que las latencias sean idénticas.
5. Con el recibo remoto verificado, puntúa:
   ```sh
   python tools/recognition-v9/independent/paired_score.py \
     --seal prediction-seal.json --freeze freeze.json --labels "$PRIVATE_LABELS" \
     --v8-base "$BASE_PREDICTIONS" --v8-digital "$DIGITAL_PREDICTIONS" \
     --v9-combined "$COMBINED_PREDICTIONS" --out "$LOCAL_REPORT"
   ```
   Vuelve a verificar los hashes antes de cargar las respuestas. Las
   matrices de los 53 históricos y las de la reserva se generan por
   separado; en los históricos, la partición foto/digital usa el modo
   que reportó la base congelada, no una admisión nueva.

## Unidades y límites

- Una lista exacta exige los mismos códigos y cantidades (líder incluido).
  Omisión/extra: código ausente/adicional. Cantidad: código presente en
  ambas listas con número distinto. Son tres categorías excluyentes por
  código por mazo, no número de copias ni de mazos afectados.
- Regresión individual: distancia absoluta al registro aumenta para ese
  código. Se reportan también las listas exactas perdidas por separado; un
  mazo puede mejorar y empeorar códigos a la vez. Un escaneo fallido se
  reporta aparte, sin imputar 51 errores.
- Media y p95 por escaneo (p95 de rango próximo); con dos capturas, p95
  es el máximo de las dos y no un percentil predictivo de producción.
  RSS pico por proceso completo, incluye carga de índice. No se asigna
  RAM a dominios individuales. x86-64 local, no ARM64, no Oracle; hubo
  concurrencia local, no es un experimento de latencia aislado en servidor.
- La lista inscrita no certifica que todas las cartas o copias aparezcan
  visibles en la foto. No imputar una causa por el código, por la
  frecuencia o por la propia predicción. Conservar «no verificada» si
  no hay evidencia suficiente.
- No se suben imágenes, predicciones completas ni registros privados.
  Los 44 ya abiertos no vuelven a ser un test ciego en otra versión.
