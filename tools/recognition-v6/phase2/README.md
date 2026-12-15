# Fase 2 · catálogo reproducible y regresiones

El V5.1 corregido de 5.480 referencias se mantiene intacto. Los materiales
se descargan a staging local; el repositorio sólo recibe manifiestos,
metadatos y huellas. Una coincidencia de código sin identidad de impresión
no recupera automáticamente un sufijo anterior. Una variante regional
verificada puede cubrir un código con una clave nueva, y se informa aparte.

El constructor sólo acepta mapas de adiciones con `key`, `code`, `file`
relativo al staging, `url`, `sha256` y evidencia de edición/URL.
No sobrescribe referencias ni entrena centroides. Reutiliza el índice,
puntos y vectores prefijo, añadiendo descriptores a los mismos centroides.
El mecanismo de ajuste estable de V5.1 se activa **en ambos brazos** de QA,
no se cambia la configuración habitual de la app.

```sh
python tools/recognition-v6/phase2/overlay_catalog.py --base "$BASE" \
  --base-lock "$BASE_LOCK" --plan "$LOCAL_PLAN" --files "$STAGING" \
  --out "$CANDIDATE" --receipt "$BUILD_RECEIPT"
python -m unittest discover -s tools/recognition-v6/phase2
```

[Prueba de construcción P-114](results/p114-build-smoke.json): el sample
oficial japonés se añadió como clave regional nueva en una copia de ensayo,
sin inferir que sea la impresión anterior ausente. No es un resultado de
precisión. Queda fuera de producción.
