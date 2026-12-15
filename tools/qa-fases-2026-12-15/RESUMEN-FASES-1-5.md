# DeckLens — resumen QA fases 1–5 (2026-12-15)

Todo el trabajo fue en laboratorio aislado en Oracle (Docker sin red,
catálogo de producción en solo lectura). Producción y `main` no se tocaron.
Esta carpeta reúne fase 1, fase 2 y fase 4; la fase 3 ya vive en esta misma
rama bajo `tools/catalog-canonical/`.

## Fase 1 — Benchmark factorial (34 mazos)

Cuatro condiciones sobre los mismos 34 mazos congelados (31 dev, 1 validation,
2 test): A main + catálogo canónico (5.476 prints), B recognition-v2 con ajuste
de impresión + canónico, C main + catálogo ampliado (5.481, solo 5 de 92
ausencias recuperables), D v2 impresión + ampliado. Exactas: A 22/34,
B 22/34, C 23/34, D 23/34; errores de código 37/36/36/35. La impresión arregla
una cantidad (OP10-067) sin ganar exactas, igual que en x86. La ganancia del
ampliado no viene del arte añadido (ningún print recuperado está en las
referencias): es perturbación del índice IVF al hacer append, frágil.
Validation/test siguen 0/3 en todo. Conclusión: no hay evidencia para desplegar
impresión ni ampliado; el fallo dominante son omisiones y cantidades
(23 cartas omitidas en las cuatro condiciones). Detalle en `fase1/`
(informe, `fase1-results.json`, `freeze.json`).

## Fase 2 — Catálogo completo Dot vs Oracle

En los 5.444 prints comunes no hay ni una variante errónea: los 5.053 con SHA
distinto difieren solo por redondeo ±1 del resize `INTER_AREA` ARM/x86
(MAE máximo 0,098/255, SSIM mínimo 0,999185, pHash idéntico en 5.036/5.053).
Verificación dura por SHA256: ARM+optcg reproduce Oracle 5.444/5.444 y
x86+optcg reproduce Dot 5.444/5.444. El único error real de variante es la
clase de los 92 promos EN (Codex): 66 con arte distinto, 23 visibles,
1 casi idéntico y 2 con PNG EN en 404 hoy. Dot y Oracle comparten arte en los
92, así que producción no se toca; el riesgo es construir índices desde el
caché EN. Además: 32 prints solo-Oracle y 5 regionales explicados. Detalle en
`fase2/` (resumen, `fase2-summary.json`, `fase2-prioridades.csv` con 166 filas
y el CSV completo de 5.444 filas en tres partes
`fase2-dot-oracle.part{1,2,3}.csv` por límite de tamaño de la API;
concatenarlas en orden reconstruye `fase2-dot-oracle.csv`,
SHA256 `4aeeb616378389254472d6e86b500fe17bf843bf407c28cf24fe72e5f764091d`).

## Fase 3 — Catálogo canónico y pipeline de bytes

Ya publicado en esta rama (`tools/catalog-canonical/`, commits `c78e463` y
`39879a9`): manifiesto canónico Oracle de 5.476 JPG (manifest `27150a16…`),
cruce Dot/Codex/Oracle (32 solo-Oracle, 4 `_v` solo en Dot/Oracle, triple
común 5.440) y la explicación de bytes: hay un solo pipeline
(descargar → decode → resize 210×294 → JPEG q91) en dos arquitecturas; la
etapa sensible es el resize en color (±1 en ~0,04 % de canales). La única
diferencia real de fuente son los 92 EN de Codex. Recomendación: optcg como
fuente canónica, registrar arquitectura en el manifiesto y fijar el hash del
original por print, porque el upstream EN cambia sin aviso.

## Fase 4 — Ampliación del benchmark a 100 mazos

Estado verificado: 28 fotos con referencia = 27 mazos únicos; independientes
17 fotos / 16 mazos. Para 100 mazos con referencia independiente faltan 84
nuevos. Hay pool público suficiente solo si se admiten dos modalidades
separadas (foto física e imagen digital de torneo, métricas sin mezclar):
123 candidatos utilizables (120 digitales + 3 físicas), más 2 físicas sin
referencia exacta. Solo foto física no llega a 100 con lo localizado hoy.
Plan: 70 dev + 30 test reservado para Dot, con manifiesto y hashes congelados
antes de ajustar y una sola evaluación final. La verificación paralela cerró
identidad/procedencia de Filipinas, Santiago, Hiroshima y Atenas; quedan alias
9.º–16.º de Montreal/Alicante y el match código a código + hashes al ingerir.
Detalle en `fase4/` (README, manifiesto `candidate-events.csv`, verificación).

## Fase 5 — Reproducibilidad y Dot vs main

Regional-v1 explica el salto histórico: sin regional 16/28 exactas
(6/17 independientes), con regional 19/28 (9/17), sin regresiones; el 2/17 del
retest corría código anterior y sin caché regional. `read()`/API no pierden
frente a `analyze` en independientes; el riesgo operativo es que un entorno
sin red o sin persistencia de `cache/regional-v1` pierde 3 exactas en
silencio. El benchmark emparejado Dot `7112acc` vs main `743fffe` (28 fotos,
112 escaneos, catálogo canónico) dio resultados idénticos foto a foto
(19/28 en ambos pipelines, 0 flips): sin flags experimentales no hay mejora ni
regresión medible, y nada experimental se desplegó.

## Siguiente paso

Atacar omisiones/cantidades (regional y conteo), ingerir Dev A de la fase 4
con hashes congelados, y no construir índices desde EN en los 92. Cualquier
despliegue experimental necesita primero el test reservado sin contaminar.
