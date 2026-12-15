# DeckLens Fase 2 — catálogo completo Dot vs Oracle (2026-12-15)

## Conclusión

En el catálogo completo **no hay ni una variante errónea Dot vs Oracle**:
las 5.053 imágenes con SHA distinto difieren solo por el redondeo ±1 del
resize `INTER_AREA` ARM/x86, invisible en todas (MAE máximo 0,098 sobre 255,
SSIM mínimo 0,999185, pHash idéntico en 5.036/5.053 y a 1–2 bits en 17).
El único error real de variante sigue siendo la clase de los **92 promos EN
(Codex)**: 66 con arte distinto (MAE ≥5), 23 visibles (1≤MAE<5), 1 casi
idéntico hoy y 2 cuyo PNG EN ya da 404. Dot y Oracle comparten arte en los 92.

Nota de conteo: la tarea citaba 5.084; ningún lock da esa cifra. Lo medido es
el superconjunto: **5.444 comunes** (5.053 SHA distinto + 391 idéntico),
**32 solo-Oracle**, **5 regionales** y los **92 EN** (subconjunto de comunes).
5.053+32+1 regional distinta = 5.086 no idénticos/ausentes.

## Método (producción intacta, lab Oracle al ~90%)

- Snapshot de producción `catalog-27150a16ab03` montado **read-only** en
  contenedores lab aislados (`decklens:743fffe45eea`, `--cpus=3.6` de 4,
  `--cpu-shares=128` para que producción preempte, 10 GB RAM). Monitor host
  cada ~13 s (`monitor.log`): lab 329–358% CPU, producción 0,11–0,39% CPU,
  MemAvailable ~16,5 GiB, sin pausas; `decklens` Up y HTTPS 200 (0,58–0,65 s)
  durante la corrida principal.
- Oracle descargó los originales en paralelo (32 hilos; 5.444 optcg en 131 s)
  y ejecutó 4 workers: pasada ARM (91 s), pasada Oracle-side 5.476 cartas
  (131 s) y corrida conjunta Dot-vs-Oracle (174 s).
- Dot se reconstruyó **dentro del lab ARM** como resize exacto (aritmética
  racional INTER_AREA, half-up) + correcciones dispersas ±1 del resize x86
  exportadas desde local (`corrections-x86.bin`, 1,1 MB). Verificación dura
  por SHA256 contra los locks, no muestreo:
  - ARM + optcg = **Oracle 5.444/5.444** comunes (fuente Oracle = optcg en
    todas; ningún fallback EN).
  - x86 + optcg = **Dot 5.444/5.444** (tras rehacer OP01-120_p7: la primera
    copia local del original quedó truncada por disco lleno en /tmp; con el
    original íntegro el SHA Dot cuadra y la fila se regeneró en el lab).
  - Snapshot en disco = lock Oracle 5.476/5.476.
  - Regionales: Dot y Oracle reconstruidos 5/5.
  - EN92: x86 + EN = Codex **89/92** (excepciones abajo).
- Métricas por imagen en CSV: SHA de fichero y de píxeles decodificados
  (pre-encode y post-decode), pHash/dHash/aHash (Hamming), SSIM/PSNR/MAE/
  máx/% píxeles y canales, dimensiones de original y catálogo, formato/modo
  del original, estructura JPEG (marcadores, cuantización, Huffman, SOF,
  JFIF/EXIF/ICC), tamaño y recompresión q91/q75.

## Dot vs Oracle: distribuciones (5.053 con SHA distinto)

| Métrica | Mediana | Media | p95 | p99 | Peor |
|---|---:|---:|---:|---:|---:|
| MAE | 0,00417 | 0,00557 | 0,0143 | 0,0258 | 0,0982 (OP14-053) |
| PSNR (dB) | 69,4 | 70,3 | 81,4 | 84,0 | 55,4 |
| SSIM | 0,999985 | 0,999975 | 0,999999 | ~1 | 0,999185 (EB05-053) |
| Píxeles distintos | 0,38% | 0,51% | 1,35% | 2,34% | 9,14% |
| Dif. máx. canal | 4 | 4,0 | 7 | 9 | 14 |
| pHash Hamming | 0 | 0,006 | 0 | 0 | 2 (17 cartas a 1–2 bits) |
| dHash / aHash Hamming | 0 | 0,001 / 0 | 0 | 0 | 1 / 0 |
| Tamaño Dot−Oracle (B) | 0 | +0,07 | +21 | +32 | −51…+63 |

- Hash de píxeles decodificados: distinto en 5.053/5.053 diff, idéntico en
  391/391 same. Pre-encode también distinto en 5.053/5.053 diff; en la clase
  same el pre-encode coincide solo en 44/391 (el resto lo absorbe la
  cuantización JPEG: por eso comparten SHA).
- Correcciones frente al resize exacto: x86 mediana 78 canales, ARM 72
  (media 115/105; p99 ~900; máx 1.648/1.645 de 185.220 canales), **todas −1**
  en ambas arquitecturas: es redondeo de empates exactos, sin sesgo de color
  (media firmada por canal ~0).
- Dimensiones: catálogo 210×294 en 5.444/5.444 ambos lados. Originales
  optcg: 600×838 (4.667), 868×1213 (376) y 69×868×1212, 600×837 (131),
  500×700 (87) y cola larga hasta 302×423; formato PNG 4.482 (P 4.034,
  RGBA 449), JPEG 961, WEBP 1. Los originales grandes (868×1213) difieren
  menos (MAE mediana 0,00083) que 600×838 (0,00449): más decimación, menos
  empates. Por sufijo: base MAE mediana 0,00436; _p 0,00393; _r 0,00280;
  _v 0,00256; _pr 0,00243. Por set, medianas entre 0,00036 (PRB02) y
  0,00761 (OP13), sin ningún set anómalo. Detalle en `fase2-summary.json`.
- Estructura JPEG idéntica en 5.444/5.444: APP0 JFIF, DQT×2, SOF0 210×294
  4:2:0, DHT×4, SOS; mismas tablas de cuantización y Huffman; sin
  EXIF/ICC/comentarios. Solo cambia el scan data.
- Recompresión del decodificado: q91 nunca reproduce el fichero original
  (0/5.444 en ambos lados; segunda generación tampoco es idempotente, 0/5.444)
  y Dot/Oracle solo convergen en 1/5.053 a q91 y 349/5.053 a q75: recomprimir
  no canonicaliza; el ±1 sobrevive a la recompresión.
- Arte/impresión: 249 grupos de pHash Oracle exacto duplicado (544 prints),
  casi todos mismo código (reprints _r/_pr/_v con la misma ilustración);
  solo 1 grupo cruza códigos: OP10-103_r1 = OP10-109_v8877f2957 en pHash.
  Pares mismo código: 5.551, Hamming mediano 24, 367 a 0 y 993 a ≤4
  (impresiones casi indistinguibles por pHash), 3.510 a ≥20 (arte distinto
  por impresión, como debe ser).

## Los 92 promos EN (Codex) — prioridad real

Comparando el fichero Codex reconstruido (EN x86) contra Oracle:
MAE mediana 10,2, media 25,8, SSIM mediana 0,880, pHash Hamming mediano 6
(máx 35). Severidad: **66 arte distinto** (MAE≥5; peores P-053 112,7,
P-050 112,7, P-003 85,6, P-074 79,4, P-073 78,9, P-001 77,6),
**23 visibles** (1≤MAE<5), **1 casi idéntico** (OP04-056_p2, MAE 0,0034:
el EN actual ya es el mismo arte que optcg, así que el Codex histórico
quedó desactualizado frente a upstream), **2 sin datos** (EB02-041_pr2 y
OP07-116_pr1: el PNG EN da 404 hoy; el arte Codex ya no es reproducible
desde la URL oficial). Lista priorizada completa en `fase2-prioridades.csv`.
Dot/Oracle usan optcg en los 92: no hay que tocar producción; el riesgo es
solo si un índice se construye desde el caché Codex/EN.

## Solo-Oracle (32) y regionales (5)

- Los 32 ausentes en Dot reproducen Oracle desde EN (31) o JP
  (OP13-043_p1_jp); ninguno desde optcg (P-027…P-034 tienen fichero optcg
  pero con otro arte/bytes: la fuente que cuadra es EN). Son 17 promos P-*,
  8 OP16 _p1, EB05-034_p1, OP18-093_p1, ST21-003_p3, ST14-004 y el JP.
- Regionales: 4 idénticas Dot=Oracle (decodificado y bytes); ST32-001_p1
  difiere en 1 píxel (MAE 7,7e-05, SSIM ~1, pHash 0), misma causa arch.

## Entregables (esta carpeta y espejo en el lab Oracle)

- `fase2-dot-oracle.csv` — 5.444 filas, métricas conjuntas completas.
- `fase2-en92.csv` (92), `fase2-regional.csv` (5), `fase2-only-oracle.csv`
  (32), `fase2-oracle-side.csv` (5.476), `fase2-arm-pass.csv` (5.444),
  `fase2-prioridades.csv` (166 filas priorizadas).
- `fase2-summary.json` — distribuciones, agrupaciones por set/sufijo/
  formato/dimensión/clase, outliers, duplicados de arte.
- Scripts: `fase2_local_x86.py`, `fase2_oracle_lab.py`, `fase2_analyze.py`,
  `run-lab-oracle.sh` (límites + monitor), `transfer.py`,
  `corrections-x86.bin`, `monitor.log`, `lab.log`.
- Lab Oracle: `~/decklens-lab/benchmarks/fase2-catalogo-2026-12-15/`
  (CSV + caché de originales; producción no tocada).

## Recomendación

Nada que corregir en Dot/Oracle: tratar optcg como fuente canónica, registrar
arquitectura en el manifiesto (o resize exacto si se reconstruye algún día,
como ya recomendaba BYTES-PIPELINE.md) y no mezclar cachés x86/ARM ni
construir índices desde EN en los 92. Si se quiere cerrar el frente Codex,
los 2 EN con 404 y OP04-056_p2 demuestran que el upstream EN cambia sin
aviso: fijar hash del original por print en el manifiesto.
