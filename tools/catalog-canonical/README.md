# DeckLens catálogo canónico Oracle — 2026-12-15

Manifest ID: `27150a16ab03da28bce0ba5ff8a2ed9063dc34e31d54abaa0d9a1b48723e37da`
(definición reproducible dentro de `catalog-oracle-full.json`).
Instantánea versionada en Oracle (copia real, solo lectura):
`~/decklens-lab/models/production/catalog-27150a16ab03/`
— `cards/` (5.476 JPG), `regional-v1/` (5 PNG), `catalog.json`, `index.npz`,
`local.ivf`, `points.npz`, `model.onnx`, manifiesto, comparación y script.
No publicado en GitHub. Producción no tocada (solo lectura).

## Cifras

- Oracle: 5.476 JPG en `cards/` (todos 210×294, todos en `index.npz`;
  vectores 5476×1868), catálogo 5.568 entradas / 2.979 códigos,
  92 entradas sin fichero, 0 ficheros fuera de catálogo/índice.
- Versiones verificadas en contenedor `decklens:743fffe45eea`:
  Python 3.12.16, OpenCV 4.12.0, NumPy 2.2.6, FAISS 1.13.2, Pillow 13.0.0.
- Dot (QA-34 `frozen-local.json`): 5.444 JPG, subconjunto estricto de Oracle;
  32 impresiones solo en Oracle; 0 solo en Dot. Pero 5.053/5.444 hashes
  difieren (solo 391 iguales): el caché Dot no es byte-idéntico a producción.
- Codex (rama `qa/catalog-crosscheck`, `tools/catalog-crosscheck/`):
  5.472 con lock (`DeckLens-5472.json`), subconjunto estricto de Oracle por
  nombre. Le faltan exactamente 4 frente a Oracle, variantes `_v` que Dot y
  Oracle sí tienen: `OP12-015_va21a21ad7`, `OP12-062_v3c6f9a660`,
  `OP13-057_v5eba4eb82`, `ST13-003_vc9e4a94d3`. Frente a Dot: 32 solo en
  Codex (los 32 solo-Oracle), 4 solo en Dot (esos mismos), 5.440 comunes con
  5.348 hashes iguales y 92 distintos. Codex vs Oracle: solo 386/5.472
  byte-idénticos. Triple común 5.440: 385 todos iguales, 4.963
  Codex=Dot≠Oracle, 6 Dot=Oracle≠Codex, 86 tres hashes distintos.
  `hashes-completado.csv` completa la columna Oracle de `DeckLens-hashes.csv`
  (92 cartas = los 92 Codex≠Dot + 5 regionales).
- Regional-v1: 4/5 idénticos Dot=Oracle; `ST32-001_p1.png` difiere
  (Oracle `83f91ade…`, Dot `4839eb3e…`); reproducido hoy desde la URL JP
  da el hash Oracle.
- `catalog.json` y `model.onnx` idénticos Dot=Oracle; `index.npz`,
  `local.ivf`, `points.npz` difieren.

Detalle completo y listas: `comparison-dot-codex.json`.

## Reproducir en Dot (sin copiar el snapshot)

```sh
python3 verify_or_download.py verify   --manifest catalog-oracle-full.json --root cache
python3 verify_or_download.py download --manifest catalog-oracle-full.json --root cache
```

Descarga desde las URLs del manifiesto replicando la transformación de
producción (cartas: decode color → resize 210×294 INTER_AREA → JPEG q91;
regionales: decode gris → 96×135 → PNG) y solo instala si el SHA256 coincide;
si el arte upstream cambió, deja `<fichero>.unmatched` y lo reporta.
Muestra verificada 2026-12-15 (11 cartas incl. extras/`_jp` + 2 regionales):
reproducción = hash Oracle exacto. Requiere OpenCV 4.12.0 para bytes JPEG
idénticos. `index.npz`/`local.ivf`/`points.npz` no se descargan: copiar del
snapshot o reconstruir (`vision.build()` + `geometry.build()`).
