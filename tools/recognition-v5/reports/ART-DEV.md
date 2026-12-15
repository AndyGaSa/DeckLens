# Reconocimiento V5 · ilustraciones en desarrollo

Cuatro recortes de desarrollo seleccionados por la revisión de omisiones
previa. Ningún mazo reservado fue abierto. Mismo recorte y búsqueda
exhaustiva por fuerza bruta entre descriptores SIFT de cada referencia.
Se filtran las correspondencias ambiguas, se exige unicidad de puntos de
destino y se confirma la geometría con RANSAC. Los inliers no son una
probabilidad, y una comparación de referencias de un código conocido no
mide por sí sola el ranking abierto del escáner.

| Código | Mejor referencia anterior | Referencia nueva | Inliers anteriores → nuevos | Conclusión del recorte |
|---|---:|---|---:|---|
| OP11-041 | variante hash local | EN p2 (espejo) | 38 → 130 | Arte muy bien respaldado; procedencia oficial pendiente |
| OP14-037 | canónica local | promoción JP (Bandai TCG+) | 8 → 171 | Arte muy bien respaldado con asset oficial; el espejo EN p1 también da 89 |
| OP15-113 | ninguna supera geometría | JP p2 (espejo) | 0 → 81 | Arte muy bien respaldado; procedencia oficial pendiente |
| OP17-103 | ninguna supera geometría | JP base (espejo) | 0 → 9 | Evidencia débil; no acredita impresión idéntica |

No se descargaron bytes oficiales de los otros tres códigos mediante los
dominios de cardlist y rutas directas ensayados. Los espejos se distinguen
de Bandai y el código/arte visible no demuestra necesariamente la edición
física o el idioma de la impresión.

Fuentes de los candidatos (no se versionan las imágenes):
- <https://cdn.tcg-m.com/onepiece_en/card/OP11-041_p2.png>
- <https://files.bandai-tcg-plus.com/card_image/OP-JA/P/OP14-037_sample.png>
- <https://cdn.tcg-m.com/onepiece_jp/card/OP15-113_p2.png>
- <https://cdn.tcg-m.com/onepiece_jp/card/OP17-103.png>

## Reproducción privada

```sh
python tools/recognition-v5/art_recrop.py --manifest /frozen/manifest.json \
  --review tools/recognition-v2/reports/omission-review.json \
  --photos /frozen/photos --refs /frozen/cache/cards /local/public/art \
  --codes OP17-103 OP15-113 OP11-041 OP14-037 --output /local/review.json

python tools/recognition-v5/art_full_photo.py --cache /frozen/cache \
  --photos /frozen/photos --cases /local/four-dev-cases.json \
  --out /local/baseline.json
# Repetir con --additions /local/candidate.json (cuatro ternas
# [clave_nueva,código,ruta]), --additions /local/control.json, y candidato
# con --reverse. No es entrenamiento ni toca el índice de origen.
```

El control añade el mismo número de entradas de artes ajenas, reescaladas
del catálogo congelado y ausentes de las cuatro referencias. No equivale
a cuatro artes de fuente independiente: prueba sensibilidad al tamaño y a
la incorporación de descriptores distracción. El brazo inverso reordena
solo las cuatro incorporaciones; el catálogo previo mantiene orden y bytes.

## Fotos completas con catálogo congelado

| Código | Cantidad real | Base | Control | Candidato | Orden inverso | Geometría candidato |
|---|---:|---:|---:|---:|---:|---:|
| OP17-103 | 4 | 0 | 0 | 0 | 0 | 0 |
| OP14-037 | 2 | 0 | 0 | 2 | 2 | 50 |
| OP15-113 | 1 | 0 | 0 | 1 | 1 | 63 |
| OP11-041 | 1 | 0 | 0 | 1 | 1 | 36 |

Partición: cuatro fotos de desarrollo. Comparación exploratoria con
DECKLENS_MICROPRINT_REPEAT=1 y DECKLENS_ALT_PRINT_REPEAT=1, sin otras
variantes; conserva el índice regional congelado. No equivale al
benchmark histórico de V4 completo. Ningún mazo pasa a exacto. Los cambios
por código, las claves de la ilustración que produjo geometría y los hashes
de cada brazo se guardan en [art-full-photo.json](art-full-photo.json).
No habilitar en producción antes de la evaluación histórica global, y
no usar este conjunto de desarrollo como prueba independiente.

## OP17-103: impresión alternativa encontrada después

La rareza francesa no explica la foto (4 inliers, geometría débil). La
ilustración **Premium Card Collection Best Selection Vol.7**, no
ONE PIECE DAY'25, está respaldada por el [producto oficial de Bandai](https://en.onepiece-cardgame.com/products/card_collection_007.html).
La muestra evaluada es un espejo WebP de 390 px, no bytes oficiales
verificados ni una prueba del idioma del ejemplar en la foto.
En el mismo recorte pasó de 9 (JP normal) a **141** inliers, repartidos por
el 83 % del ancho y el 92 % del alto de la referencia. En una prueba
posterior separada de **una foto de desarrollo**, añadiendo solo este arte
al índice base, OP17-103 pasó de 0 a **4/4** con 7 puntos de geometría en el
escáner completo. El mazo pasó a exacto; ningún otro código cambió.
[Hashes y correspondencias](art-katakuri-extra.json).

Esta ampliación posterior no modifica el candidato congelado de cuatro
artes, ni su prueba histórica, ni sus controles. Antes de promoverla
hace falta evaluar el índice final que realmente la incluya.

## Candidato corregido de cuatro artes

Una segunda ampliación independiente de 5.476 a 5.480 conservó las tres
ilustraciones respaldadas y reemplazó el Katakuri débil por Best Selection Vol.7.
En las cuatro fotos de desarrollo: OP17-103 4/4, OP14-037 2/2, OP15-113 1/1, OP11-041 1/1. Exactos: 1/4.
Consultar diferencias entre órdenes.
[Ablación corregida, hashes y cambios](art-corrected-dev.json). No es un conjunto reservado.

## Regenerar el índice corregido sin publicar arte ni fotos

[Manifiesto de fuentes, hashes y casos por digest](art-catalog-plan.json).
Descarga únicamente a una carpeta local `$ART`; conserva los nombres exactos
de los archivos. El script no hace red y aborta si una imagen o activo no
coincide con sus hashes. El catálogo congelado se deja intacto:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python tools/recognition-v5/prepare_catalog_trial.py \
  --cache "$CACHE" --lock "$LOCK" --manifest "$MANIFEST" \
  --art "$ART" --variant corrected --out "$CANDIDATE" \
  --case-list "$PRIVATE_OUT/development-four.json"
```

Verificación: se regeneraron `index.npz`, `points.npz`, `local.ivf` y
`catalog.json` del candidato corregido y los cuatro coincidieron byte por
byte. Para repetir el control indica `--variant control` y no reutilices una
ruta de salida. `--reverse` invierte sólo las cuatro altas. Para resultados
comparables al desarrollo, fija los dos flags de impresión de la tabla al
ejecutar `art_full_photo.py`, no al congelar el banco. Para los 34 históricos
no actives esos flags ni el OCR, y conserva el manifiesto sin los reservados.

Referencias primarias adicionales: [Bandai presenta OP15-113 como premio de
julio](https://www.onepiece-cardgame.com/events/season1-area-flagship.html);
la [ruta oficial de OP11-041 p2](https://en.onepiece-cardgame.com/images/cardlist/card/OP11-041_p2.png?261016)
no devolvió una imagen verificable desde este entorno. Los hashes usados en
inferencia para Nami y Zoro corresponden a los espejos del manifiesto, no a
una descarga oficial de bytes. La prueba histórica final se enlaza en
[CATALOG-REGRESSION.md](CATALOG-REGRESSION.md).
