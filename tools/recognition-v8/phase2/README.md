# V8 · alternativas de cantidades digitales (solo sombra)

DECKLENS_DIGITAL_QUANTITY_V8=shadow agrega exclusivamente evidencia al
resultado. inspect(image, scan, catalog) es una función de diagnóstico sin
mutaciones. El resultado contiene estado, formato, lecturas por índice de
región y un diccionario separado projection. La proyección **no se aplica**.
Por defecto está desactivado; «on» y «candidate» no activan esta ruta.
El archivo y la ruta dorada activa de V7 no se modifican.

Requiere modo digital, rejilla geométrica repetida, cartas reconocidas y
código único. Nunca propone código, líder, recorte ausente ni total.
Lee discos negros con dígitos claros, rectángulos planos arriba/abajo y
números libres únicamente fuera del borde de la carta en el pie claro.
Confirma un solo formato con varios anclajes repetidos y coherentes. Los
números libres necesitan mayor cobertura y símbolos distintos. Dos
formatos en conflicto indican abstención. Los pares sugieren la caja de un
disco unido visualmente a arte oscuro, pero en esa caja se vuelve a exigir
fondo oscuro y **el propio dígito local**; ninguna cantidad se copia de los
pares. Los casos >4 requieren lectura inequívoca y la excepción del
catálogo de reglas. En duda conserva completamente el resultado previo.

## Evidencia y límites

- new-017, desarrollo V7, captura móvil con 17 grupos visibles: 17/17
  lecturas y una sola corrección proyectada, 3→5. El líder registrado no
  figura como carta visible y no es propuesto. Cantidad visible exacta
  antes no, después sí. No hay cambio en el resultado original.
- Diagnóstico V5 ya expuesto: en los 15 códigos del mazo principal, tres
  proyecciones correctas, errores 4→1, sin errores introducidos.
- En los dos círculos japoneses ya expuestos y los tres controles
  rectangulares V6 con píldoras doradas, se abstiene. No es un acierto de
  lectura. Los rectángulos de alto contraste y cifras libres sin recuadro
  están verificados en fixtures sintéticos, no en un banco real diverso.
- No se usaron los cinco antiguos blind para ajuste, ni las dos reservas
  históricas, ni ningún caso nuevo sellado. No hay activación automática.

Integrar apply después de V7, leyendo el catálogo ya cargado y
conservando los items del resultado como fuente oficial. El scanner no
debe consumir internamente projection. No se requiere OCR en red
ni dependencias nuevas.

    python -m unittest -v test_digital_quantity_v8
    python replay_exposed.py /private/v7 /private/v6/phase5 /private/v6/phase3/final-genuine /private/exposed-metrics.json

El replay requiere que el módulo de la base V7 y sus dependencias estén en
PYTHONPATH. No versionar las imágenes ni las etiquetas privadas.

## Resultado gráfico con panel incrustado

`digital_promo_v8.py` busca un panel claro aislado y un campo contrastado;
prueba después dos regiones a escalas distintas. El panel debe contener
una cuadrícula con varias cartas distintas y el lateral **un líder
realmente visible**, con correspondencias propias. Se abstiene si se pierde
cualquier detección fuerte de base. El lector especializado puede proponer
cantidades de códigos ya ubicados en el panel. Las identidades nuevas y
su aceptación quedan separadas de la salida activa.

Activa solo el diagnóstico con `DECKLENS_DIGITAL_PROMO_V8=shadow`.
`DECKLENS_DIGITAL_QUANTITY_V8=shadow` activa los otros formatos sin afectar
`items`. Las dos rutas nuevas están desactivadas por defecto. El archivo
que implementa las píldoras doradas V7 conserva sus mismos bytes.
