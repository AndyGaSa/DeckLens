# V6 fase 5 · OCR circular de extremo a extremo (sombra)

Los desarrolladores congelan la implementación y la configuración antes de recibir imágenes o referencias independientes. Solo el diagnóstico antiguo, ya expuesto, se puede usar para corregir y volver a sellar el código **antes** de la prueba nueva. Los hashes en el resultado vinculan archivos del candidato, índice, entradas, predicciones y etiquetas. No se repite el ajuste tras mirar estos casos.

Los negativos proceden únicamente del banco genuino de **desarrollo** de fase 3; se revisó visualmente que fueran insignias rectangulares, no solo una etiqueta del sitio. El positivo nuevo se conserva localmente; si una copia de auditoría oculta el encabezado, se identifica esa modificación y su SHA, sin confundirla con el fichero publicado sin editar. No se usan los dos mazos de fase 1, ni las imágenes ciegas de fase 3, ni renders locales.

Se analiza cada archivo **dos veces** por el escáner real con las mismas entradas y ajustes congelados: V6 sombra apagada y V6 sombra encendida. Retirar el campo de diagnóstico debe dejar idéntica toda la salida original del escáner. La proyección es una **hipótesis** en una copia separada de cantidades, que no crea/resta códigos, no borra regiones reales y solo cambia 1→n para un código que ya está presente. Se compara también con el OCR circular previo aplicado a regiones que el propio detector halló (sin quads, códigos o etiquetas proporcionados). Se puntúa todo el mazo, incluido el líder; además se listan omisiones, extras, errores de cantidad, cambios útiles o perjudiciales y abstención por publicación. «Regiones descartadas» se refiere a la vista OCR, no al escáner real.

La ejecución es local en serie con afinidad de dos CPU y objetivo de 4 GB; si no hay límite duro disponible, se informa el RSS y no se afirma que se impuso el límite. Los tiempos se indican como mediciones de este conjunto pequeño, no mejora demostrada de producción. Incluso sin regresiones, seguirá en sombra.

## Reproducción privada

El checkout de prueba debe ser un commit limpio hijo de la base recibida, con solo los archivos congelados del OCR. Usa rutas absolutas y permisos privados. El manifiesto de inferencia contiene exclusivamente `alias, layout, file, sha256`; las etiquetas nunca se montan en ese paso. En la puntuación separada pon las cantidades de referencia (`alias, expected, qualification`). Antes de puntuar, registra el SHA de los resultados sin abrir las referencias.

```sh
env -i HOME="$HOME" PATH="$PATH" OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1 \
 PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 taskset -c "$TWO_ALLOWED_CPUS" "$PYTHON" ocr_e2e.py detect \
 --repo "$PINNED_REPO" --cache "$FROZEN_CACHE" --lock "$ASSET_LOCK" --lock-sha256 "$ASSET_LOCK_SHA" \
 --media "$PRIVATE_MEDIA" --inputs "$INPUTS" --input-sha256 "$INPUTS_SHA" --out "$PREDICTIONS"
python ocr_e2e.py score --predictions "$PREDICTIONS" --predictions-sha256 "$PREDICTIONS_SHA" \
 --labels "$PRIVATE_LABELS" --labels-sha256 "$PRIVATE_LABELS_SHA" --out "$PRIVATE_REPORT"
```

Pruebas: `python -m unittest -v test_ocr_e2e`. No incluir fotos, extractos personales, enlaces/etiquetas de validación privados ni resultados brutos en Git. Las tablas por alias son sanitizadas.

## Resultado congelado

| Cohorte | Exactas en escáner real | Exactas con OCR anterior proyectado | Exactas con OCR V6 proyectado | Cambios V6 |
|---|---:|---:|---:|---:|
| Japonesas circulares, originales independientes (solo encabezado redactado) | 2/2 | 2/2 | 2/2 | 0 |
| Negativos rectangulares genuinos de desarrollo | 0/3 | 0/3 | 0/3 | 0 |
| Derivados de robustez (los mismos dos originales) | 2/2 | 2/2 | 2/2 | 0 |

Las cinco imágenes no derivadas pasaron la cuadrícula existente; no hubo que rescatar una duplicación en ellas. Las dos positivas ya salían correctas. En un original hubo tres lecturas de insignia pero ninguna cantidad necesitaba una intervención elegible; los tres negativos no produjeron lecturas y conservaron sus 45 errores de cantidad de otro tipo de insignia (15 cada uno). No faltaron ni sobraron códigos en estas cinco imágenes. Las dos perturbaciones predeclaradas (60% INTER_AREA, JPG q70) quedaron exactas y no cuentan como publicaciones nuevas. En los siete pares se conservó íntegramente la salida real con o sin el flag. No hay señal independiente de mejora del rescate de cuadrícula; no habilitar OCR.

La mejora **1→4** en la publicación antigua ya expuesta sirve como diagnóstico, no como acierto ciego. Los resultados nuevos no se usaron para cambiar el candidato. El RSS máximo se registra en agregados; tiempos off/on son ilustrativos (orden fijo, reutilización/cachés calientes, muestras pequeñas).

[Agregado](reports/aggregate.json) · [Primera matriz](reports/matrix.csv) · [Segunda positiva](reports/second/matrix.csv) · [Matriz de robustez](reports/stress/matrix.csv) · [Huellas de transformaciones](reports/stress/transform.json).
