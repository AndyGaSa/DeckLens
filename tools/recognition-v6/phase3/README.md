# Fase 3 · histórico, originales verificados y controles rendereados

[Histórico de Muse](reports/historical-147.json): 147 URLs y 147 resultados,
120 lecturas y 27 errores. Se preserva todo el histórico, pero «escaneado»
no es una etiqueta. Hay 17 mapas de referencia documentados, 16 con enlace
de inscripción oficial, ya considerados en la fase histórica.

```sh
python tools/recognition-v6/phase3/historical_147.py
```

[Control digital suplementario](reports/limitless-render-receipt.json):
42 listas de torneo publicadas por Limitless, convertidas en imágenes de
laboratorio. Las cantidades proceden de las tablas públicas de códigos,
no del escáner. La mitad usa arte alternativo donde el catálogo lo permite.
Estos renders aportan casos reproducibles pero **no son capturas
originales, ni cuentan para el mínimo de mazos genuinos, ni sirven como
entrenamiento autorizado**. La selección por torneo y las imágenes quedan
fuera de Git. Los 34 históricos y los originales nuevos son un banco
diferente.

Para recrearlos, guarda las páginas con los hashes del recibo como
`<torneo>.html` en una carpeta local de insumos y pasa el catálogo ampliado
de fase 2 y el manifiesto histórico. Esto genera archivos para un banco
aislado. No se comparten fotos, artes ni listas ciegas crudas:

```sh
python tools/recognition-v6/phase3/render_public_lists.py --html "$HTML" \
  --cache "$CATALOG" --old "$HISTORICAL34" --out "$STAGING" --per-event 6
```

## Cierre de la curación

[Protocolo de partición, entradas y puntuación](SEALING.md) ·
[recibo principal](reports/genuine.json) ·
[recibo editorial](reports/editorial.json) ·
[recibo suplementario](reports/rendered.json).

**53 casos principales**: 34 históricos y 19 nuevos originales
contrastados (17 recursos digitales de publicación y 2 fotos físicas
japonesas con registro independiente). **5/19 (26,3 %) ciegos**.
Los cinco ciegos son digitales, por lo que este corte no demostrará
generalización independiente sobre fotos físicas.

Hay también nueve fotos editoriales tras deduplicar y 36 renders tras
cuarentena/duplicados. No cuentan para 53, los 19 nuevos ni el objetivo
ideal de 100. Por separado se auditaron 14 fotos japonesas antes de
deduplicar las publicaciones; incluyen solapes, artes mixtos, reflejos y
objetos externos, sin garantizar visibilidad de cada copia.
[Auditoría de cobertura física](reports/japanese-physical-audit.json).

Nunca se montan etiquetas en la entrada del escáner. Los resultados
nuevos de desarrollo se puntúan aparte; se mantienen cerrados los ciegos.

## Comprobación de desarrollo (no ciega)

El catálogo ampliado con el motor V5.1 estable escaneó los 14 nuevos de
desarrollo, con dos CPU por afinidad. **1/14 exacto**, sin error de lectura
de archivo. Casos digitales 0/12 exactos, con 154 errores de cantidad
en códigos encontrados y un código ausente. Fotos 1/2 exacta; se compara
con registro, no con copias visibles una a una. RSS pico aprox. 1.563 MiB.
La puntuación se hizo después de fijar la huella de las predicciones y
cargar las etiquetas por separado. Ningún ciego se escaneó.

[Resumen, hashes y recursos](reports/new-development-score.json) ·
[matriz por mazo](reports/new-development-matrix.csv).
