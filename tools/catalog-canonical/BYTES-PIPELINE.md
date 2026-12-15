# DeckLens — pipeline de bytes: por qué Oracle ≠ Dot/Codex (2026-12-15)

## Conclusión en una frase

No hay tres pipelines: hay **uno solo** (`prepare.py`: descargar → `cv2.imdecode`
color → resize 210×294 `INTER_AREA` → JPEG q91) ejecutado en **dos
arquitecturas**. En x86_64 produce los bytes de Dot/Codex; en aarch64 (Oracle)
produce los bytes de producción. La etapa sensible a la arquitectura es el
**resize `INTER_AREA` en color** (redondeo fixed-point/SIMD NEON vs SSE/AVX,
±1 en ~0,04 % de canales); decode y encode JPEG son idénticos entre
arquitecturas. La única diferencia real de fuente es Codex en los 92 prints
donde optcgapi ≠ oficial EN: Codex usó el PNG oficial EN y Dot/Oracle el
fichero de optcgapi, que en promos es **arte distinto**, no solo otro encoding.

Esto explica las tres cifras del cruce sin residuo:

| Grupo | n | Explicación |
|---|---:|---|
| Codex = Dot ≠ Oracle | 4.963 | misma fuente (optcgapi y EN son byte-idénticos en esos prints), resize x86 vs ARM |
| Todos iguales | 385 | el ±1 del resize no cambia ningún coeficiente JPEG cuantizado |
| Dot = Oracle ≠ Codex | 6 | coincidencia JPEG entre arch + Codex con fuente EN distinta |
| Tres hashes distintos | 86 | resize x86≠ARM y además Codex con fuente EN distinta |

Y también el regional ST32-001_p1: en x86 el resize gris 96×135 + PNG da el
hash Dot (`4839eb3e…`), en ARM da el hash Oracle (`83f91ade…`). No era un
snapshot regional desactualizado ni arte upstream nuevo: es la misma causa,
con 1 solo píxel distinto (MAE 0,00008, PSNR 89,3 dB). Los otros 4 regionales
coinciden entre arch.

## Método

Laboratorio aislado en Oracle (`~/decklens-lab/benchmarks/bytes-pipeline-2026-12-15/`,
Docker `decklens:743fffe45eea`, 2 CPU/6 GB, snapshot de producción
`catalog-27150a16ab03` montado **read-only**; producción no tocada, contenedor
`decklens` Up durante todo el experimento) y, para separar arquitectura de
versiones, el mismo experimento en un venv x86_64 local con **las mismas
versiones**: OpenCV 4.12.0 (`opencv-python-headless 4.12.0.88`, libjpeg-turbo
3.1.0-70 en ambos), NumPy 2.2.6, Pillow 13.0.0 (libjpeg 6.2 turbo en ambos).
Python 3.12.16 ARM / 3.12.3 x86.

Muestra determinista (semilla 20261215, 76 cartas): 36 `diff_main`
(Codex=Dot≠Oracle), 18 `same_all`, 12 de los 92 con tres hashes, los 6
Dot=Oracle≠Codex, 4 solo-Oracle, + 5 regionales. Para cada carta se
descargaron **ambas** fuentes candidatas (optcgapi y PNG oficial EN; JP en
regionales/OP13-043_p1_jp): 156 descargas, 16 errores 404 (15 EN + 1 optcg).
Matriz de variantes por fuente: cv2 INTER_AREA/LINEAR/CUBIC/LANCZOS4/NEAREST
q91, calidades 85/90/92/95, optimize/progressive, Pillow
LANCZOS/BILINEAR/BICUBIC/BOX/HAMMING/NEAREST q91, subsampling 0/1/2,
optimize, swap RGB↔BGR, EXIF-transpose, alfa sobre blanco/negro, decode
cruzado Pillow↔cv2, sin resize y bytes originales. Cada variante se comparó
por SHA256 contra Oracle/Dot/Codex y por píxeles decodificados
(hash/PSNR/SSIM/MAE) contra el fichero del snapshot.

Scripts: `bytes_pipeline_experiment.py`, `bytes_stage_isolation.py`,
`bytes_crossarch_analysis.py`. Datos: `bytes-main-pipeline.csv` (76 cartas),
`bytes-crossarch.csv` (131 filas), `bytes-recognition-arm.csv` (616 filas),
`bytes-pipeline-summary.json`, `bytes-corrections.json`.

## Evidencia por etapa

**Descarga original.** En 43/59 cartas con ambas fuentes, optcgapi y EN son
**byte-idénticos** (optcgapi sirve el PNG oficial con extensión `.jpg` y
`Content-Type: image/jpeg` aunque el contenido es PNG paletizado 600×838, o
RGBA 868×1213 en algunos `_p1`). Difieren en 16/59, exactamente la clase de
los 92: ahí optcgapi sirve un JPEG real (600×838 o menor: 500×697, 302×423…)
y EN un PNG 600×838 de **otro arte** (ver abajo). Sin EXIF de orientación en
la muestra (1 PNG con EXIF de resolución/software, 1 EN con ICC; ninguno
afecta a la decodificación).

**Decode.** Idéntico: píxeles decodificados del original iguales ARM vs x86
73/73 cartas con optcg, y Pillow = cv2 en ambas arch 73/73 (incluye JPEG de
promos y PNG paletizados/RGBA; el alfa se ignora igual en ambos, componer
sobre blanco/negro solo coincide parcialmente con producción).

**Resize.** Aquí está la diferencia: píxeles tras `INTER_AREA` 210×294
iguales entre arch solo en 3/73; en 70/73 difieren en ±1 en una fracción
minúscula de canales (correcciones frente al resize exacto: mediana ~65 de
185.220 canales). `cv2.setUseOptimized(False)` no cambia nada en ninguna arch
(0/73) y 1 hilo tampoco: no es paralelismo ni dispatch desactivable, es el
camino SIMD de cada arch. En gris 96×135 el resize sintético es idéntico,
pero ST32 demuestra que tampoco es garantizado en gris.

**Encode JPEG q91.** Determinista e idéntico entre arch dado el mismo array:
arrays sintéticos (ruido y gradiente 210×294) dan el mismo SHA256 en ARM y
x86, y cv2 = Pillow byte a byte (misma libjpeg-turbo, cuantización y
subsampling 4:2:0 baseline, Huffman por defecto, solo JFIF, sin
EXIF/ICC/comentario). Por eso 21/73 cartas con resize distinto acaban con el
mismo JPEG: la cuantización absorbe el ±1. Esos 21 son, en la muestra, los
18 `same_all` + 3 de los 6 Dot=Oracle (los otros 3 tenían resize idéntico).

**Reproducción de hashes (muestra completa).**

- ARM + optcg + cv2 INTER_AREA q91 = **Oracle 73/73** (36/36 diff, 18/18
  same, 12/12 triple, 6/6 Dot=Oracle, 1/1 solo-Oracle con optcg; los otros
  3 solo-Oracle salen del fallback EN/JP, 3/3).
- x86 + optcg + cv2 INTER_AREA q91 = **Dot 72/72** cartas Dot con original
  optcg (36/36, 18/18, 12/12, 6/6).
- x86 + EN + cv2 INTER_AREA q91 = **Codex 16/16** en la clase 92.
- En ARM **ninguna** variante reproduce Dot en diff_main (0/36 en todas:
  interpolaciones, calidades, Pillow, subsampling, swap, EXIF, alfa); en x86
  ninguna otra variante reproduce Dot. Quedan descartados calidad,
  interpolación, Pillow vs OpenCV, RGB/BGR, EXIF, alfa y versión de
  libjpeg como explicación: solo cambia la arquitectura.

**Reconstrucción cruzada.** Para medir el diff visual sin transferir JPEGs,
se exportaron las correcciones ±1 del resize x86 frente a un resize
`INTER_AREA` exacto en aritmética entera (independiente de arch) y se
reconstruyeron los ficheros Dot/Codex dentro del lab ARM: SHA256 exacto en
65/65 casos con hash conocido (49 Dot + 16 Codex; el único «fallo» es
OP16-048_p1, solo-Oracle, sin hash Dot que reproducir).

## Diferencia visual Dot vs Oracle (49 cartas diff/triple)

| Métrica (decodificado) | Mediana | Media | Peor caso |
|---|---:|---:|---:|
| MAE | 0,0036 | 0,0043 | 0,018 (P-020) |
| PSNR | 70,5 dB | 72,5 dB | 62,0 dB |
| SSIM | 0,999989 | 0,999979 | 0,999875 |
| Píxeles distintos | 0,29 % | 0,40 % | 1,64 % |
| Diferencia máx. por canal | 3 | 3,3 | 7 |

Invisible. A modo de escala, cambiar de interpolación en la misma arch es
~1000× mayor (INTER_LINEAR: MAE media 7,47, PSNR 26,2 dB; Pillow LANCZOS:
MAE 4,26, PSNR 32,0 dB; q90 o q92: MAE 2,35, PSNR 37,8 dB; swap RGB/BGR:
MAE 28,5, PSNR 15,2 dB).

## Efecto en reconocimiento

Medido en el lab ARM contra el índice de producción (`index.npz` 5.476
vectores, `model.onnx` de producción, `features()` de `vision.py`):

- Fichero Dot (x86) contra índice Oracle: score consigo mismo medio
  **0,99999962**, mínimo 0,99999809 (baseline fichero Oracle: 1,0). Rank 1
  en 47/49; los 2 rank-2 (P-041_pr7, ST25-001_v66de837a6) también son rank-2
  con el fichero Oracle (prints duplicados). Margen frente a otro código sin
  cambio apreciable (media 0,3233 vs 0,3246 baseline de la muestra).
- SIFT (parámetros de `geometry.py`): ~330/330 descriptores con match bueno
  contra el fichero Oracle, mismo conteo de keypoints.
- Regional ST32 Dot vs Oracle: 224/224 matches SIFT, 1 píxel distinto.

Conclusión: **los bytes del catálogo no explican diferencias de
reconocimiento** entre QA34/Dot y Oracle. Lo que sí queda sin separar (fuera
de este experimento) es el runtime ARM vs x86 de DNN/SIFT/FAISS y, sobre
todo, lo ya atribuido en `RESUMEN.md`: prints ausentes, regional y selección
de foto. La evidencia existente (7 fotos) es compatible con esto: las causas
demostradas fueron prints/regional/pipeline, nunca el encoding.

**La excepción real: los 92 de Codex.** El arte EN que usó Codex difiere del
arte optcg de Dot/Oracle de forma masiva en parte de la muestra (16 cartas:
MAE mediana 12,6, PSNR mediana 17,3 dB, SSIM mediana 0,86; P-050/P-053
MAE ~113, SSIM ~0,08, score consigo mismo 0,33–0,45 y rank 3087–5335 contra
el índice Oracle; P-001/P-011/P-073/ST18-002 también son otro arte). Si un
índice construido desde el caché Codex se usa para reconocer, esos prints
promocionales apuntan a la ilustración equivocada. Dot y Oracle, en cambio,
comparten arte en los 92 (solo difieren por arch). Recomendación: tratar
optcgapi como fuente canónica (es la URL de `catalog.json` y el orden de
`prepare.py`) y no «corregir» hacia el PNG oficial EN sin verificar print a
print que es el mismo arte.

## Canonicalización recomendada

El problema no es visual, es de reproducibilidad: un lock de hashes generado
en x86 no verifica en ARM y viceversa (92,9 % de ficheros difieren). Opciones:

1. **Registrar la arquitectura en el manifiesto** (machine + build de OpenCV)
   y generar/verificar siempre en la misma arch que producción (aarch64).
   Cero cambio de bytes; el snapshot actual ya es el canónico ARM.
2. **Resize exacto en aritmética entera** (pesos de área racionales exactos,
   redondeo half-up, int64): verificado idéntico ARM vs x86 en 65/65 JPEG
   resultantes, y es el candidato más cercano a los bytes actuales
   (vs Oracle: PSNR medio 66,0 dB, MAE medio 0,013, score 0,9999986, rank 1
   en 49/49). Cambia casi todos los hashes una vez, a cambio de
   reproducibilidad total entre arch con la misma semántica INTER_AREA.
3. Pillow LANCZOS también es estable entre arch (resize y JPEG idénticos
   73/73), pero se aleja más de la imagen actual (PSNR ~32 dB vs Oracle,
   score medio 0,99896 contra el índice actual): solo si se quiere salir de
   OpenCV en el resize.

Si se reconstruye el catálogo algún día, la opción 2 + fuente optcgapi
fijada + manifiesto con hashes de original por print es la combinación que
hace el lock verificable en cualquier máquina. Mientras tanto, no mezclar
cachés entre arch: `prepare.py` salta ficheros existentes, así que copiar un
caché x86 a Oracle (o al revés) deja un catálogo mixto silencioso.
