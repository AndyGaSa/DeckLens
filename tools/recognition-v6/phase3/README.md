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
