# Puerta de decisión V5.1 · banco congelado

Tres brazos: V4 congelado, V5 corregido con su índice ampliado, y V5.1 con
ese mismo índice ampliado y el [reintento limitado de span](SPAN-RETRY.md).
La prueba de siete casos debe reproducir las diferencias V4/V5 ya publicadas.
La puerta completa exige las cuatro recuperaciones correctas, al menos 21/34
listas exactas y **ningún código/caso cuyo error absoluto aumente frente a
V4**. Pasar la puerta sólo permitiría proponer un ensayo independiente.
No autoriza abrir los reservados ni desplegar. Detectar uno de dos restaura
la base cuando V4 ya detectaba uno.

## Reproducción

Prepara el índice y el [preflight](README.md) sin tocar el original.
El JSON de configuración privado tiene claves en orden `base`,
`corrected`, `candidate`. Cada brazo declara rutas absolutas
`repo`, `manifest`, `cache`, `photos`, `lock`, el `commit` completo
de un checkout limpio y un mapa opcional `flags`. V4 usa el índice
congelado de 5.476; los otros dos el mismo ampliado de 5.480.
Sólo el candidato recibe `{"DECKLENS_STABLE_SPAN_RETRY_V51":"1"}`.
El brazo [aditivo alternativo](alternatives/ADDITIVE-SIFT.md) no es el
candidato de esta prueba; si se reproduce aparte, requiere el índice V4,
`sidecar_sha256` y los flags de su nota.

Ejecuta con el mismo Python y dependencias de V4. Archiva entradas, trazas
y configuración fuera de GitHub. Las variables designan rutas privadas
absolutas; `CHANGES` apunta al CSV publicado de V5 corregido. El recibo
de rendimiento atestigua que las corridas fueron seriales, en procesos
separados con las mismas limitaciones de hilos y sin otros escaneos
concurrentes. No es una garantía contra la carga de todo el host.

```sh
P=tools/recognition-v5-1
python "$P/serial_scan.py" --config "$CONFIG" --changes "$CHANGES" \
  --out "$PREVIEW" --preview-only
python "$P/serial_scan.py" --config "$CONFIG" --changes "$CHANGES" \
  --reuse-preview "$PREVIEW" --out "$FULL" --acknowledge-quiet-cpu
python "$P/gate.py" --base "$FULL/full-base.json" --corrected "$FULL/full-corrected.json" \
  --candidate "$FULL/full-candidate.json" --changes "$CHANGES" --out "$REPORT" \
  --performance-receipt "$FULL/performance-receipt.json" \
  --addition cards/OP17-103_v5pcc.jpg --addition cards/OP14-037_v5bandai.jpg \
  --addition cards/OP15-113_v5mirror.jpg --addition cards/OP11-041_v5mirror.jpg
python -m unittest discover -s "$P" -p test_gate.py
```

El comparador publica alias ordinales, cantidades esperadas y estimadas,
errores por código/caso, omisiones, extras, listas exactas, RSS pico y
mediana/p95 cuando dispone de un recibo que coincide con las trazas.
La preselección de siete casos no tiene tiempos comparables. Los dos
reservados nuevos quedan fuera de todas las fases.
