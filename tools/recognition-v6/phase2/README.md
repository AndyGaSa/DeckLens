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

## Resultado de la ampliación

- [Auditoría de 18 expansiones en EN/JA](official/README.md).
- [Intentos e identidad de las 92 impresiones](recovery/REFERENCE-RECOVERY.md):
  63 imágenes equivalentes verificadas por código y edición completa; 29
  claves históricas aún abiertas. El alta adicional P-114 JA es una variante
  nueva, no la identificación concluyente de la clave ausente.
- [Recibo de las 64 incorporaciones y hashes del índice](results/catalog-build.json).

| Catálogo / mismo V5.1 estable | Exactas | Omisiones | Extras | Errores de cantidad |
|---|---:|---:|---:|---:|
| Base 5.480 | 21/34 | 8 | 2 | 24 |
| Ampliado 5.544 | **22/34** | 8 | 2 | 23 |

Sólo cambió P-048 (1→4, esperado 4), usando **una referencia ya indexada**;
la mejora es indirecta, no prueba de acierto con las nuevas artes. Ningún
código empeoró. Se mantiene la configuración V5.1 de reintento estable
en ambos brazos, sin usar la pareja independiente de fase 1 o ajustar
con test. Queda candidato de laboratorio, no desplegado.

Dos CPU por afinidad. Mediana 5,89→6,40 s, p95 13,67→14,96 s,
RSS pico aprox. 2.062→2.068 MiB. Una pasada por brazo, sin límite duro
de RAM; no concluir efecto de latencia a largo plazo.

[Resumen y consumo](results/summary.json) · [por mazo](results/matrix.csv) ·
[diferencias](results/code-changes.csv). Para repetir la comparación,
congela los mismos 34 casos y el índice ampliado con `bench.py freeze`.
Ejecuta `bench.py _worker ... all ... --trace` en la versión
`c698d666`, con `DECKLENS_STABLE_SPAN_RETRY_V51=1` y la misma afinidad
en ambos brazos. Pasa las trazas y el recibo de construcción al script
`compare_pair.py --help`. No pases las reservas ni generes etiquetas
con el escáner.
