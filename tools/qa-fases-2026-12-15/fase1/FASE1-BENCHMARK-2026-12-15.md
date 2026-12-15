# DeckLens fase 1 — benchmark experimental factorial (Oracle lab, 2026-12-15)

Producción intacta (contenedor `decklens:743fffe45eea` Up todo el lote, sin
tocar límites ni volumen; catálogo canónico bind read-only). Experimental solo
en Docker lab `--network none`. Sintéticos OFF en las 4 condiciones
(`DECKLENS_COUNT_V2=off`, sin pesos; también `SEPARATE_REGIONS/COMMUNITY(_V2)=0`).

## Condiciones (opciones documentadas por Dot, HANDOFF-CODEX/BENCHMARK.md)

- **A** main `743fffe45eea` + catálogo canónico Oracle 5.476
  (manifest `27150a16ab03…`, hashes verificados en runner).
- **B** recognition-v2 `7112acc22276` + ajuste de impresión documentado
  (`DECKLENS_MICROPRINT_REPEAT=1` + `DECKLENS_ALT_PRINT_REPEAT=1`, el
  `--candidate-setting` del HANDOFF) + canónico.
- **C** main + catálogo ampliado: canónico + impresiones ausentes recuperadas.
  De las 92 entradas del catálogo sin fichero, solo **5 recuperables** desde
  las URLs documentadas (catalog.json → Bandai EN → Bandai JP, transform
  210×294 INTER_AREA JPEG q91): P-067, P-080, P-114, P-138, P-142 (todas vía
  Bandai JP). 87 no recuperables por esa vía. Ampliado = **5.481** prints,
  índice append-only (vectores/puntos/IVF canónicos conservados, +825 vectores
  IVF: 899.747 → 900.572), en `~/decklens-lab/models/candidate/catalog-expanded-fase1/`.
- **D** recognition-v2 impresión + ampliado.

Interpretación declarada: «catálogo ampliado Dot» = completar el canónico con
las ausencias que Dot auditó; no existe un catálogo Dot mayor que el canónico
(Dot indexó 5.444).

## Datos congelados

34 mazos Dot (31 development + 1 validation + 2 test; manifiesto concatenado
de bench-public-development + bench-extra-test + bench-extra-zagreb,
SHA256 `60adc2e51628…`), 37 fotos (34 + 3 leader_image; las 4 ausentes en
Oracle recuperadas de los posts públicos con el mecanismo documentado
`sources.post`), hashes de fotos/catálogos en `freeze.json`. Misma selección
foto/variante y referencias en A–D. Semántica bench.py de Dot:
`vision.analyze` + fallback leader_image (no `app.read()`).

## Ejecución paralelizada

3 shards round-robin (12/11/11 mazos), 1,2 CPU / 4 GB por contenedor
(techo agregado 3,6/4 núcleos = 90%; observado en spot-checks ~330% CPU
total ≈82%, picos por contenedor 93–122%). Cada shard corrió A→B→C→D.
Wall total benchmark: **10 min 53 s** (16:59:53–17:10:46 UTC) para 136
escaneos; setup (fetch + ampliación en paralelo) ~2 min.
Latencia producción muestreada cada 10 s (146 muestras incl. setup):
media 0,036 s, mediana 0,031 s, p95 0,049 s, máx 0,263 s, siempre 200;
producción al 0,12% CPU. Aviso: entre ~17:02–17:06 corrió en paralelo un
contenedor ajeno `decklens-lab-prefetch` (load hasta ~20); infló tiempos de
B-s0/C/D-s0, sin afectar exactitud ni latencia web. Tiempos por escaneo son
bajo contención de 3 workers: comparables entre condiciones, no absolutos.

## Resultados (34 mazos)

| | Exactas | Dev/Val/Test | Errores código (om/extra/cant) | Cartas om/extra | Σ|dif| | Media s | Mediana s | p95 s | Errores internos |
|---|---|---|---|---|---|---|---|---|---|
| A main+canónico | 22/34 (64,7%) | 22/31 · 0/1 · 0/2 | 37 (11/2/24) | 23/5 | 76 | 11,23 | 9,16 | 20,87 | 0 |
| B v2 impresión+canónico | 22/34 (64,7%) | 22/31 · 0/1 · 0/2 | 36 (11/2/23) | 23/5 | 75 | 11,88 | 10,01 | 21,83 | 0 |
| C main+ampliado 5.481 | **23/34 (67,6%)** | 23/31 · 0/1 · 0/2 | 36 (11/2/23) | 23/5 | 73 | 11,65 | 10,04 | 22,73 | 0 |
| D v2 impresión+ampliado | **23/34 (67,6%)** | 23/31 · 0/1 · 0/2 | **35 (11/2/22)** | 23/5 | **72** | 11,28 | 9,78 | 20,27 | 0 |

Flips foto a foto (solo 2 mazos cambian en todo el factorial):
- Impresión (A→B, C→D): Luka `2056216868952699017` OP10-067 1→2 correcto;
  sigue no exacta por OP12-071 3/4. Exactamente el efecto que Dot midió en
  x86 (42→41 errores, sin ganar exactas). Sin regresiones.
- Ampliado (A→C, B→D): `2132026475759227159` OP18-059 1→4, pasa a exacta.
  **Cautela**: ninguno de los 5 prints recuperados aparece en las referencias
  de los 34 mazos, así que la ganancia no viene del arte añadido sino de la
  perturbación del IVF al append (825 vectores nuevos en las listas). Es un
  efecto de índice, frágil, no evidencia de que ampliar el catálogo ayude;
  haría falta repetir con índice reconstruido/append distinto para atribuirlo.

Comparación con Dot x86 (5.444 prints): baseline 18/34 → impresión 18/34,
42→41 errores. En Oracle ARM64 con canónico 5.476: A ya da 22/34 y 37
errores; impresión reproduce su único arreglo (36) sin ganar exactas.
Validation/test siguen 0/3 en todas: nada de esto generaliza aún.

## Conclusión fase 1

D es la mejor combinación medida (23/34, 35 errores) pero la ventaja sobre A
es 1 mazo por perturbación de índice + 1 cantidad por impresión. No hay
evidencia para desplegar impresión ni ampliado; el fallo dominante sigue
siendo cantidades/omisiones (23 cartas omitidas, 11 códigos, en las 4).
Siguiente paso útil: atacar omisiones (regional/cantidades) y, si se quiere
atribuir el efecto catálogo, repetir C con rebuild completo del índice.

Artefactos Oracle: `~/decklens-lab/benchmarks/fase1-2026-12-15/`
(freeze.json, fase1-results.json, out/{A,B,C,D}-s{0,1,2}/result.json, logs,
prod-latency-bench.log) y catálogo ampliado en models/candidate/.
Copias locales en esta carpeta.
