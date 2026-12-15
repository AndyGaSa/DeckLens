# DeckLens Fase 3–4 — 7 fotos + SStorm: QA34 (x86) vs Oracle (ARM64)

Fuentes: `DeckLens-QA-34.zip` (manifest-public, catalog-inventory,
frozen-local, errors/omissions, traces before=743fffe / after=print,
HANDOFF-CODEX), `reproducibility-2026-12-15/*.json` +
`pipeline-differences.csv` + `catalog-manifest.json`, fotos QA en Oracle
(`~/decklens-launch-qa-src/tools/launch-qa/run/cache/posts`, SHA verificados
en vivo) y catálogo de producción leído vía contenedor lab read-only.
Detalle por código en `diferencias.csv` (19 filas: 7 fotos + variante SStorm A).

## Hechos que separan las causas

- **Mismas fotos y mismas referencias**: SHA256 idénticos QA34↔Oracle en las
  7 fotos y en SStorm A/B; `expected` idéntico entre manifest QA34 y repro.
- **Mismo `catalog.json`** (`cce7fb8e…`) y mismo `model.onnx` (`c1c51358…`)
  en QA34 y producción. Lo que difiere es el **catálogo de impresiones /
  índice FAISS**: QA34 indexó 5.444 prints (`index.npz 5ae61f88…`,
  `local.ivf d5f2a2f3…`, `points.npz a245bbe2…`); producción tiene 5.476
  JPG en `cards/` (`index.npz fd42cc88…`, `local.ivf 4bf329dd…`,
  `points.npz 7b1b6ed6…`). Neto +32 prints, no los «28» del README antiguo
  (5.472) que cita el handoff. Cruzando `catalog-oracle-full.json` (lock
  Oracle generado hoy en esta carpeta, manifest `27150a16…`) con el
  `frozen-local.json` de QA34: hay exactamente **32 prints solo en Oracle**
  (entre ellos `EB05-034_p1`, `OP13-043_p1_jp`, `OP16-056_p1`,
  `ST21-003_p3`, `OP18-093_p1`, 8 prints OP16 `_p1`, 17 promos `P-*` y
  `ST14-004`), **0 solo en QA34**, y de los 5.444 nombres comunes solo 391
  tienen el mismo SHA256: **5.053 JPG difieren en bytes** (producción:
  210×294, JPEG q91 vía `prepare.py`; la URL que ganó por fichero no quedó
  registrada). El índice FAISS no difiere solo por +32 prints: está
  construido desde imágenes casi todas distintas.
- **Regional-v1**: 4 de 5 plantillas con hash idéntico QA34↔producción
  (EB05-028_p1, OP17-044_p1, OP17-054_p2, OP18-059); **ST32-001_p1 difiere**
  (QA34 `4839eb3e…` vs producción `83f91ade…`). Ninguna de las 7 fotos usa
  ST32-001, así que no afecta a esta muestra, pero impide declarar los dos
  snapshots regionales idénticos.
- **Arquitectura**: QA34 corrió en Linux x86_64 (OpenCV 4.12.0, NumPy 2.2.6,
  paridad ONNX solo x86); Oracle es aarch64 con las mismas versiones de
  OpenCV/NumPy y FAISS 1.13.2. Índice y arquitectura cambian a la vez:
  **no son separables** con los datos actuales (ver abajo).
- **Pipeline**: en Oracle A=`analyze`, B=`read()`, C=API dan lo mismo en las
  7 fotos salvo el líder de 2132033706021781812 (B/C exactas, A no). QA34
  evalúa por mazo con `leader_image` cuando existe, equivalente a B en ese
  caso, no a A.

## Por foto: causa probable y evidencia

1. **2121536113978253715-0** (independiente, JP) — *regional + cantidad*.
   Sin regional Oracle pierde EB05-028/OP17-044/OP17-054 (45/51); con
   regional, exacta en A/B/C. QA34 (con regional) detecta esas tres pero
   pierde 1 copia de OP17-040: traza `_analyze` 2ª escala qty=4 →
   `recover_gaps` qty=3. Regional demostrado; la cantidad OP17-040 es
   índice-FAISS vs ARM/x86 no separable.
2. **2126975706169225699-0** (independiente, JP) — *print ausente en QA34 +
   regional*. QA34 omite OP16-056 0/4: `OP16-056_p1` está en
   `unavailable_local_prints` (solo muestra inglesa); producción tiene
   `cards/OP16-056_p1.jpg` y detecta 4/4 con y sin regional. OP18-059 es
   regional puro (Oracle 0/2→2/2; QA34 2/2, regionalScore 0.851).
3. **2129893698787782803-0** (curada) — *catálogo/índice*. QA34 omite
   EB05-033 (sin región confirmada, pilas/reflejos) y ST21-003
   (`ST21-003_p3` no descargado en QA34 + reflejo saturado; producción lo
   tiene). Oracle exacta en las 6 condiciones (A/B/C × absent/present), así
   que no es regional ni pipeline. ST21-003 atribuible al print ausente;
   EB05-033 solo probable índice/prints extra.
4. **2131140144006938760-1** (curada, líder en la propia foto) —
   *catálogo/índice*. QA34 omite EB05-034 (`EB05-034_p1` no descargado +
   oclusión parcial) y OP18-088 (qty=0 en todas las etapas, causa sin
   evidencia en omissions). Producción tiene `EB05-034_p1.jpg`; Oracle
   exacta en las 6 condiciones. EB05-034 atribuible; OP18-088 probable
   índice, no demostrado qué print.
5. **2132026475759227159-0** (independiente, JP) — *regional cantidad*.
   La única de las 7 que Oracle no clava ni con regional: OP18-059 0/4 →
   1/4 en A/B/C. QA34 exacta: `recover` qty=1 (regionalScore 0.875) →
   `check_print_runs` expande a 4; en Oracle esa expansión no ocurre.
   Misma foto, mismo `catalog.json`, misma plantilla OP18-059 (hash
   idéntico): la expansión 1→4 depende del índice/points o de ARM/x86.
6. **2132033706021781812-0** (curada, digital) — *pipeline/líder*. El líder
   OP18-060 está en la segunda foto (`-1`, 467×745): QA34 lo incorpora vía
   `leader_image` (reason «Segunda imagen», matches=78) y Oracle B/C
   también (exactas); Oracle A de una foto da 50/51. No es catálogo,
   regional ni arquitectura.
7. **2132275806915502155-0** (curada, digital JP) — *print ausente en
   QA34*. OP13-043 0/4 en QA34: `OP13-043_p1_jp` no descargado, solo otros
   renders; producción tiene `cards/OP13-043_p1_jp.jpg` y Oracle es exacta
   en las 6 condiciones.

**SStorm 2132503403301405050** (variantes A=`-0`, B=`-1`, dos listas Franky
en un post) — *pipeline/selección de variante*. QA34: A y B exactas
(baseline y print). Oracle `analyze` exacto en ambas fotos, absent y
present; pero `read()`/API para la referencia A seleccionan la foto B
(`selected_photo=…-1.jpg`) y devuelven la lista B (6 códigos difieren).
No es catálogo/FAISS/regional/ARM: es la selección de foto de `read()`
cuando un post contiene dos mazos del mismo líder.

## Qué NO se puede atribuir aún (índice vs arquitectura)

- **Índice FAISS vs ARM64/x86** en OP17-040 (foto 1), la expansión OP18-059
  1→4 (foto 5), EB05-033 (foto 3) y OP18-088 (foto 4): QA34 y Oracle
  difieren a la vez en prints indexados (5.444 vs 5.476), hashes de
  `index.npz/local.ivf/points.npz` y arquitectura. Separarlo exige correr
  el *mismo* índice en x86 y ARM64, o ambos índices en la misma máquina;
  ninguno de los dos locks lo permite hoy (QA34 no trae el índice de
  producción ni viceversa, y reconstruirlo está fuera de alcance).
- **Qué explica EB05-033/OP18-088**: el lock Oracle ya identifica los 32
  prints extra y ninguno es de esos códigos; sus JPG comunes
  (`EB05-033.jpg`, `OP18-088.jpg/_p1`) difieren en bytes entre snapshots.
  Sin correr el mismo índice en ambas arquitecturas no se separa
  «JPG/índice distinto» de «ARM64 vs x86», ni qué URL de origen ganó en
  producción para cada JPG (no quedó registrada).
- **ST32-001_p1 regional distinto** entre Dot/QA34 y producción: la
  reproducción de hoy desde la URL JP da el hash Oracle (`83f91ade…`), así
  que el snapshot Dot quedó desactualizado en esa plantilla; en estas 7
  fotos no interviene.

## Cruce Codex completado (rama qa/catalog-crosscheck)

Con `tools/catalog-crosscheck/DeckLens-5472.json` (+ `DeckLens-delta.csv` y
`DeckLens-hashes.csv`; el zip no hizo falta extraerlo):

- **Los 4 prints que faltan en Codex frente a Oracle** son variantes `_v`
  que Dot y Oracle sí indexan (con bytes distintos entre Dot y Oracle):
  `OP12-015_va21a21ad7`, `OP12-062_v3c6f9a660`, `OP13-057_v5eba4eb82` y
  `ST13-003_vc9e4a94d3`. Codex es subconjunto estricto de Oracle por nombre
  (0 solo en Codex) y ninguno de los 4 códigos interviene en las 7 fotos.
- **Codex vs Dot**: 5.440 comunes, 5.348 con el mismo SHA256 y 92
  distintos; 32 solo en Codex (exactamente los 32 solo-Oracle frente a Dot)
  y 4 solo en Dot (los 4 de arriba). Neto +28, como decía el conteo.
- **Hashes**: Codex vs Oracle solo 386/5.472 byte-idénticos. En el triple
  común (5.440): 385 todos iguales, 4.963 Codex=Dot≠Oracle, 6
  Dot=Oracle≠Codex, 0 Codex=Oracle≠Dot y 86 con tres hashes distintos.
  Codex y Dot comparten pipeline de bytes; producción es la distinta.
- Las 92 filas de cartas de `DeckLens-hashes.csv` son exactamente los 92
  comunes Codex≠Dot; Oracle coincide con Dot en 6 (P-011, P-037, P-043,
  P-050, P-062, P-085) y es un tercer hash en 86. Columna Oracle completada
  en `hashes-completado.csv`; detalle en `comparison-dot-codex.json`
  (`codex_missing_vs_oracle`) y 4 filas nuevas en `diferencias.csv`.
- `catalog.json` idéntico en los tres (`cce7fb8e…`). El crosscheck no trae
  hashes regionales de Codex, así que regional-v1 sigue Dot vs Oracle 4/5.
- **Efecto de la rama Dot/recognition-v2** (`feature/recognition-v2`,
  candidato `1572c07` según HANDOFF-CODEX; no hay ninguna rama llamada
  «Dot» en el lab ni en los adjuntos): sus resultados QA34 son x86 con el
  índice de 5.444 prints y flags de impresión/sombra; no predicen el
  resultado ARM64 con catálogo de producción. Por eso la evaluación
  preparada abajo corre la rama tal cual, sin flags experimentales.
- **Latencia/RAM comparables**: QA34 midió con trazas en x86
  (232,6 s/34 mazos); no es latencia web ni comparable con ARM64.

## Evaluación Dot preparada (sin ejecutar la rama)

En esta carpeta: `dot-eval-oracle.sh` (corre en Oracle), `dot-benchmark.py`
(runner A=`analyze` + B=`read()` sobre las 28 fotos del repro, referencias
congeladas en `dot-references.json` extraídas de `reproducibility.json`).

Garantías: catálogo de producción exacto bind **read-only** con hashes
SHA256 verificados antes de escanear (5 ficheros + 5 plantillas regionales
+ 5.476 JPG; aborta si hay deriva), **sin reconstruir índice** (solo
symlinks a `/ref`, incluido `regional-v1`, que `lab-run.sh` omitía),
**sin ONNX** (no instala ni importa ONNX Runtime; aborta si aparece en
`sys.modules`; `model.onnx` es el de producción que main ya usa vía OpenCV
DNN, con hash fijado), **sin activar experimental** (ningún flag
`DECKLENS_MICROPRINT_REPEAT/ALT_PRINT_REPEAT/SEPARATE_REGIONS/COUNT_V2`
se pasa al contenedor y el runner aborta si alguno viene activo), Docker
`--network none`, 2 CPU/6 GB, secuencial, guardas de load<3,2 y
MemAvailable>4 GiB, producción intacta.

Comandos (la rama aún no está en el lab; el clone es paso explícito y
separado, no lo hace el script):

```sh
# 1) checkout de la rama en el lab (una vez, con red; no toca producción)
~/workspace/decklens/bench-oracle.sh \
  'git clone --branch feature/recognition-v2 https://github.com/AndyGaSa/DeckLens.git ~/decklens-lab/src/recognition-v2'
# 2) copiar dot-eval-oracle.sh, dot-benchmark.py y dot-references.json a
#    ~/decklens-lab/benchmarks/dot-eval/ en Oracle
# 3) verificación de catálogo sin escanear
~/workspace/decklens/bench-oracle.sh \
  'CHECK_ONLY=1 sh ~/decklens-lab/benchmarks/dot-eval/dot-eval-oracle.sh'
# 4) evaluación completa con control main emparejado (mismo catálogo/fotos)
~/workspace/decklens/bench-oracle.sh \
  'RUN_MAIN=1 sh ~/decklens-lab/benchmarks/dot-eval/dot-eval-oracle.sh'
# subconjunto rápido 7 fotos + SStorm:
#   PHOTOS=2121536113978253715-0.jpg,2126975706169225699-0.jpg,2129893698787782803-0.jpg,2131140144006938760-1.jpg,2132026475759227159-0.jpg,2132033706021781812-0.jpg,2132275806915502155-0.jpg,2132503403301405050-0.jpg,2132503403301405050-1.jpg
```

El script aborta si el checkout no existe, está sucio o su commit no es
`1572c0712c5ab3909a0b22a035c7140e94ab6055` (sobreescribible con
`EXPECTED_COMMIT=`/`SRC_DIR=` si «Dot» es otro checkout). Resultado en
`~/decklens-lab/benchmarks/dot-eval/out-dot-<commit>/result.json`, comparable
fila a fila con el repro `present` (main: A 19/28, B 19/28) y con el control
`RUN_MAIN=1` en las mismas condiciones.
