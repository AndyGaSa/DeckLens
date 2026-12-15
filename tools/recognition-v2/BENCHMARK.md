# QA reproducible de reconocimiento (offline)

## Fuentes y separación

- Se recuperaron los 147 enlaces públicos y los artefactos publicados de Muse en `tools/launch-qa/` desde `qa/launch-barcelona` (punta `eda5e93`; primer informe `ab2c3d2`). `progress.json` y `results.jsonl` son el informe histórico, no una nueva medición. No sobrescribirlos al ejecutar: usar un directorio diferente o una copia del QA. El retest de 37 se recibió aparte; no está en ese informe original.
- `qa/overlap-counting` (`7c40567`) conserva un experimento de duplicados geométricos. No se monta como dependencia, no se mezcla con la referencia.
- `bench-public-development.json` contiene 11 ejemplos originales, 17 referencias de torneo y tres Nami ya vistas. **Todos son desarrollo/expuestos**: no hay resultado de test ciego en ese archivo. Las URL y cantidades solo viven en el banco; ninguno de estos campos llega al algoritmo.
- Para ampliar, adjuntar etiquetas **verificadas** de fotos públicas; elegir `development`, `validation` o `test` antes de entrenar. Mantener el jugador y todas las reexportaciones/recortes/variantes de una misma foto en un solo conjunto. Especificar un `variant_groups` compartido también entre posts cuando corresponda. Se rechazan cruces por jugador normalizado, post, foto, SHA idéntico o grupo explícito, y cualquier ejemplo con `exposed:true` en validación/test. El SHA exacto no reconoce un recorte o una recompresión por sí solo; identificarlos al preparar el manifiesto.
- Cada fila incluye `id,url,image,leader_image,split,player,variant_groups,licence,source,expected`. `image`/ `leader_image` coinciden con nombre de caché del post público; `expected` registra 50 cartas más el líder; `licence` vale `public-post-reference`. No introducir fotos privadas ni resultados automáticos como etiquetas. No se empareja una carta detectada con la posición de una esperada distinta sin verdad anotada.

## Ejecutar (Muse / Oracle ARM64)

En la raíz del checkout QA, con Python y las dependencias de DeckLens instaladas (incl. OpenCV, FAISS, OCR Tesseract si se usa), preparar dos checkouts **limpios** del mismo repositorio, y congelar el caché **ya poblado** de referencias públicas. Usar un snapshot del caché, no el volumen que producción esté modificando en ese momento. Montarlo en solo lectura si se usa Docker y, durante la comparación, preferiblemente `--network none`. No arrancar la API ni tocar sus bases de datos.

```sh
ROOT="$PWD"
BASE_DIR=/tmp/decklens-743fffe
CAND_DIR=/tmp/decklens-candidate
ASSETS=/ruta/al/snapshot-publico/cache
OUTPUT=/tmp/decklens-paired
git worktree add --detach "$BASE_DIR" 743fffe
git worktree add --detach "$CAND_DIR" feature/recognition-v2
mkdir -p "$OUTPUT"
python "$ROOT/tools/recognition-v2/bench.py" freeze \
  --manifest "$ROOT/tools/recognition-v2/bench-public-development.json" \
  --cache "$ASSETS" --photos "$ASSETS/posts" --lock "$OUTPUT/frozen.json"
python "$ROOT/tools/recognition-v2/bench.py" compare \
  --baseline "$BASE_DIR" --candidate "$CAND_DIR" \
  --manifest "$ROOT/tools/recognition-v2/bench-public-development.json" \
  --cache "$ASSETS" --photos "$ASSETS/posts" --lock "$OUTPUT/frozen.json" \
  --out "$OUTPUT" --trace
```

Congelar exige `catalog.json`, `model.onnx`, `index.npz`, `local.ivf`, `points.npz`; también toma hashes de artes normales/regionales y todas las fotos etiquetadas. Con `--allow-missing` se permite un banco parcial pero se muestran los ausentes; no presentar el resultado como completo. El runner no baja fotos, no publica, no activa worker y no accede a datos de aprendizaje. Si se necesita materializar una foto no disponible desde X, hacerlo de forma separada y volver a congelar; no alterar un manifiesto de una medición existente. El runner comprueba que los bytes no cambiaron después de cada ejecución, que los checkouts son commits limpios y que las dos variantes usan las mismas versiones de NumPy/OpenCV. Para una opción explícita usar `--candidate-setting DECKLENS_NOMBRE=valor`. Si el flag lee un modelo archivo separado, conservar su SHA/vínculo con el informe aparte.

## Leer el resultado

`comparison.json` separa exactitud y errores por conjunto, cambios por referencia, tiempo CPU/tiempo real, máximo RSS del proceso y bytes de fotos/arte/índice. `quantity_confusion` usa filas esperadas y columnas detectadas: `3,0` significa 3 esperadas, 0 detectadas; `0,N` significa código extra. Los fallos de lectura y ausencias se cuentan como casos no exactos, no inventan valores en la matriz. Comparar primero sin `--trace` para latencia; la versión con trazas añade coste de diagnóstico y no es una medida de producción.

`before.json` y `after.json` conservan código y cantidad esperados/detectados, regiones normalizadas de la imagen rotada, cantidad de coincidencias (no probabilidad), razones explícitas, evidencia cuando la ofrece `recognition_evidence.describe_region`, y las salidas reales de las etapas instrumentadas. El código esperado sin detección tiene coordenadas nulas/ausentes. Una heurística no llamada o una versión que no expone evidencia deja el campo sin dato: no se inventa una puntuación. El auditor existente `audit_counts.py` sigue siendo útil para estudiar la base y los últimos pases de una foto; no reemplaza la comparación entre commits.

No subir salidas que incluyan procedencias privadas ni fotos/cache. Publicar sólo informes verificados y anonimizados si corresponde.

```sh
python -m unittest discover -s tools/recognition-v2 -p 'test_bench.py' -v
```

## Nuevas referencias selladas para v2

`bench-extra-test.json` añade un **test físico** de ClydeTCG (incluye premios
junto al mazo) y una **validación digital** de Benjo (líder en una foto aparte).
No se usaron para ajustar los candidatos. La publicación oficial de Benjo
muestra 4 Oven y 3 Miss Doublefinger; la ficha secundaria invierte esas dos
cantidades, así que se usa el texto visible de la publicación oficial.
Para comprobar la separación frente al conjunto anterior y evaluarlos juntos,
concatena los dos archivos como una sola lista JSON antes de `freeze`.

### Snapshot seguro para Muse

`snapshot_public_qa.py` copia únicamente los archivos del índice, el arte y los
nombres de imágenes públicas declaradas. Nunca copies todo el volumen de
producción, porque también puede contener SQLite con correcciones o analítica.

```sh
python tools/recognition-v2/snapshot_public_qa.py --source "$ORACLE_CACHE" \
  --manifest "$MANIFEST" --out "$ASSETS"
```

Para medir el modelo sintético sobre observaciones reales sin cambiar nada:
usar en el candidato `--candidate-setting DECKLENS_COUNT_V2=shadow` y
`--candidate-setting DECKLENS_COUNT_V2_WEIGHTS=/ruta/quantity-v2.npz`; luego
`python tools/recognition-v2/score_shadow.py --after "$OUTPUT/after.json" --photos "$ASSETS/posts" --weights /ruta/quantity-v2.npz`.
Es una comparación por código con un solo grupo detectado; puede quedar una
pila de ese código fuera de la foto o del detector. No equivale a etiquetas
verdaderas de regiones individuales ni autoriza un despliegue.

Si no se conservan las fotos del manifiesto, se pueden intentar recuperar
solo las imágenes seleccionadas desde X, sin cuenta, con
`python tools/recognition-v2/fetch_public_photos.py --manifest "$MANIFEST" --out "$PUBLIC_PHOTOS"`,
usando una carpeta nueva. El comando notifica las fotos ausentes y sale
con error si la descarga fue parcial. No copia los textos de los posts.
Un descargado posterior puede cambiar los hashes JPEG; la corrida sigue
siendo un A/B reproducible, pero no es el snapshot de la corrida anterior.

## Resultados por formato, calibración y omisiones

La comparación puede producir cuatro políticas sobre el mismo banco:
`743fffe`, ajuste de impresión, clasificador ligero en sombra y fusión en
sombra (CNN también en el CSV). Sombra no modifica la salida real. El CSV
muestra un contrafactual: conserva todos los códigos detectados y aplica
solo la propuesta elegible, aceptada y a distancia 1; además etiqueta las
salidas no observadas. Para separar una discrepancia de códigos en dos
eventos use la fila del código omitido y la fila del código extra.

```sh
python tools/recognition-v2/report_cases.py --before "$OUTPUT/before.json" \
  --after "$OUTPUT/after.json" --manifest "$MANIFEST" \
  --weights /ruta/quantity-v2.npz --out "$OUTPUT/tables"
python tools/recognition-v2/omission_panels.py --after "$OUTPUT/after.json" \
  --manifest "$MANIFEST" --photos "$ASSETS/posts" --cache "$ASSETS" \
  --annotations tools/recognition-v2/reports/omission-review.json \
  --out "$OUTPUT/diagnostic"
python tools/recognition-v2/compare_locks.py "$FROZEN" /ruta/muse-frozen.json
```

El auditor de omisiones busca fuera del motor, usando el arte de la referencia
correcta. Las propuestas geométricas no verificadas y la ausencia de
localización se distinguen de recortes revisados. Una etiqueta de causa puede
ser una hipótesis; no alimenta el motor. Los paneles y trazas se comparten
solo con el mantenedor, no se incorporan al repositorio.

`calibration.json` incluye 10 intervalos, ECE, NLL, Brier, aciertos,
propuestas erróneas con confianza ≥0,90 y regresiones. Solo compara grupos
únicos elegibles y códigos con referencia 1–4; no prueba calibración de
códigos omitidos ni sustituye anotaciones de pilas. El fichero de 4 semillas
reales se anotó mirando las fotos de desarrollo y sus listas oficiales;
antes de entrenar hay que delimitar la carta frontal y añadir más fotos
de autores distintos. No entrenar con capturas del test ni con salidas de
detector como etiqueta.
