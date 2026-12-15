# V6 fase 3 · banco ampliado y registro ciego

El banco histórico de 34 se conserva aparte y por SHA exacto. Los 147 enlaces y su JSONL de lanzamiento siguen como **registro de ingestión**; 120 escaneados no son 120 etiquetas. Las 17 referencias independientes de ese registro ya aparecen en los 34; no se vuelven a sumar. No reutilizamos las dos reservas de la fase 1, sus resultados ni sus fotos.

## Qué se admite

- **Original digital público:** un fichero de imagen publicado antes de este trabajo, con participante, evento, líder y lista de 51 contrastados contra otro resultado estructurado. Las infografías publicadas por terceros se describen como tales, no como capturas del jugador.
- **Foto física:** exactamente la foto documentada y una lista registrada u otra referencia verdaderamente independiente. Si hay pilas opacas, la métrica es concordancia con cantidad registrada, no precisión de copias visibles.
- **Editorial de linaje común:** otra página transcribe la misma foto, pero sin lista registrada independiente. Es un grupo de revisión aparte, nunca cuenta para el mínimo independiente. Un TCG Portal editorial documentado no se hace pasar por registro.
- **Render local suplementario:** imagen sintética de una lista pública estructurada; ni es original ni cuenta para el objetivo de imágenes. Se apartan jugadores, variantes, eventos/listas que solapen con la entrada genuina. Puede detectar errores de formato, pero no dice cómo funciona en fotos reales.

Entrada privada en JSON, un objeto por imagen: `id, url, image, image_sha256, player, player_aliases?, variant_groups[], source, expected, domain, visibility, source_tier?, provenance`. `expected` es un mapa código→cantidad positiva con líder y 51 en total. `domain` es `photo` o `digital`; `visibility` vale `visible` o `registered_only`. El render local añade `source_kind:"rendered", rendered_from_list:true`. Dos URL distintas no aseguran por sí solas independencia editorial: verifica el vínculo antes de admitir, no conviertas una predicción en referencia.

## Reproducir sin abrir etiquetas al escáner

1. Congela los bytes y sus SHA-256, antes de inferir. Genera un solo corte para cada conjunto. Rechaza mismo post público, archivo exacto o jugador con misma lista. Marca dHash Hamming ≤5 para revisión humana; no decide por sí solo si son copias. Solo acepta una excepción con acta de que se trata de **originales distintos**. Agrupa transitivamente alias de jugador, variante/evento e idéntica lista estructurada. Una identidad/variante/lista conectada al histórico no puede ser ciega. Reserva al menos el 20% de los nuevos por semilla determinista y grupo; no cambies semilla tras ver resultados. La preparación escribe las etiquetas en archivos privados 0600 fuera de Git y los manifiestos de imagen aparte. Solo se publican las huellas y cifras anónimas. Las listas antiguas de un jugador no derrotan una comprobación de alias declarados; verifica alias antes del corte.
2. Congela ambos commits, flags, índice y catálogo antes de cualquier predicción. Resuelve rutas de imágenes y monta **solamente** imágenes, manifiesto sin etiquetas, código e índice de solo lectura en un entorno desechable sin red. No montes el directorio de etiquetas, logs ni producción. El launcher se niega a recibir etiquetas o URLs en el manifiesto.
3. Tras terminar ambos brazos, registra el SHA de los dos JSON de predicciones **antes** de autorizar la etapa de puntuación separada. No uses resultados ciegos para seleccionar variante, modificar umbrales, ajustar entrada o publicar listas privadas. Incluye errores de importación como no exactas y sepáralos de los errores por código. No mezcles las tasas histórica, física, digital publicada y sintética.

```sh
python prepare_benchmark.py --historical "$HIST_MANIFEST" --history-images "$HIST_PHOTOS" \
  --intake "$GENUINE_PRIVATE_JSON" "$GENUINE_PHOTOS" --out "$SEALED_PRIVATE"
# Repite --intake para combinar fuentes antes del cierre.
# Renders en otro destino: --supplemental-rendered --quarantine-genuine "$GENUINE_PRIVATE_JSON"
# Repite --quarantine-genuine por cada inventario, incluso editorial conservador.

# En entorno aislado que no monta las referencias:
env -i HOME="$HOME" PATH="$PATH" DECKLENS_STABLE_SPAN_RETRY_V51=1 \
 OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0 \
 "$PYTHON" scan_without_labels.py --input "$IMAGE_MANIFEST" --input-sha256 "$IMAGE_MANIFEST_SHA" \
 --images "$STAGED_IMAGES" --repo "$PINNED_REPO" --commit "$PINNED_SHA" \
 --cache "$FROZEN_CACHE" --lock "$ASSET_LOCK" --lock-sha256 "$ASSET_LOCK_SHA" --output "$PREDICTIONS"
# FLAG y repo varían únicamente según brazo predefinido.

# Solo tras registrar todas las huellas de predicción:
python score_sealed.py --images "$IMAGE_MANIFEST" --labels "$PRIVATE_LABELS" \
 --labels-sha256 "$PRIVATE_LABELS_SHA" \
 --arm baseline "$PRED_BASE" "$PRED_BASE_SHA" --arm candidate "$PRED_CAND" "$PRED_CAND_SHA" \
 --out "$PRIVATE_SCORE"
```

Pruebas: `python -m unittest -v test_benchmark`. No copies nombres, notas del participante ni listas ciegas al repositorio, incluso tras la inferencia.

## Cierre medido de esta entrega

| Grupo | Aceptados | Ciegos | Cuenta para el banco principal |
|---|---:|---:|---|
| Histórico intacto | 34 | No se reabre | Sí |
| Nuevos originales con fuente independiente | 19 (17 digitales, 2 físicos japoneses) | 5/19 (26,3%) | Sí |
| Editorial, posible linaje de la misma foto | 9 físicos | 2/9 | No |
| Renders locales tras cuarentena de grupos y revisión | 36 digitales sintéticos | 11/36 | No |

Total principal **53**, supera 50; no llega a 50 nuevas ni a 100 totales. De las 19 nuevas, 16 son visibles completas y 3 solo admiten concordancia con cantidad registrada, incluyendo un original digital que no muestra el líder y las dos fotos físicas. No hay un resultado de escáner de ampliación en este recibo. La partición ciega genuina fijada aquí es digital; las dos fotos físicas nuevas quedan dentro de desarrollo y **no** sostienen una conclusión independiente sobre el dominio físico. Los JSON de `reports/` son recibos de admisión con huellas; no incluyen etiquetas ni originales.

Para montar un entorno de inferencia, copia dereferenciando **únicamente** los aliases del manifiesto de esa partición a un directorio de trabajo separado y vuelve a comprobar sus SHA; los symlinks de la preparación apuntan a originales privados y no deben montarse junto al árbol fuente. No montes el directorio de la otra partición.
