# V6 fase 4 · cantidades físicas, adjudicación visual

Se revisaron las 14 discrepancias restantes de cantidad (código entregado y
registrado) en seis fotos **físicas de desarrollo** del banco histórico
catalogado en V6. No se abrieron validación, test ni reservas. Es selección
por error, no una estimación de la tasa general. Los recortes son privados y
solo se publica el [CSV textual](visible-quantities.csv). Ningún ejemplo
queda autorizado como etiqueta de entrenamiento; ninguna regla o modelo
se ajustó con estas fotos.

Las 14 pilas visibles sostienen la cantidad de su registro, con distinta
fuerza: en ST32-002 se ven cuatro caras, pero la impresión de arriba difiere
de las tres tiras y no se leen los códigos traseros. En OP06-115 hay cuatro
caras/bordes distinguibles, con brillo y símbolos realmente cortados. El
CSV separa cantidad registrada, cantidad observada en esa pila y resultado
del escáner. La observación no excluye cartas totalmente tapadas ni
certifica el número individual impreso en cada copia parcialmente oculta.

- **case-04 / OP18-088 (2 visibles, 1 final):** dos cabeceras azules de
  coste 6 y el mismo arte/texto. La región seleccionada comienza en la copia
  parcialmente tapada de la izquierda y llega al área roja de St. Marcus a
  la derecha. Hay mezcla de códigos dentro de la geometría: no asumir que
  la segunda copia falta del catálogo ni que un pico adicional es otra copia.
  La verificación de segunda copia devuelve falso, aunque el código se
  conserva todo el recorrido.
- **case-25 / OP14-118 (3 visibles, 5 antes del límite y 4 final):** tres
  cabeceras verdes de coste 1 en una sola pila. La propuesta grande se
  superpone a la principal, invade un coste 6 vecino y sale de marco.
  El límite ya recorta de 4 bruto a 3 en la región interior, más 1 en la
  región grande. Eliminar sin más la redundancia no garantiza 3: la región
  interior puede volver a su 4 bruto. Revisar identidad de región y cantidad
  por separado.
- **case-31 / OP16-056 (3 visibles, 3 iniciales, 2 final):** tres círculos de
  coste 4 y tres bordes izquierdos con arte coincidente. El descenso aparece
  entre dos instantáneas de la traza; el verificador horizontal dio 2 tres
  veces y la sonda derecha no sostiene un recuento nuevo. Son votos
  contradictorios; preservar evidencia para revisión antes de cambiar cifra.
- El resto incluye pilas estrechas con papel foil, tiras que no repiten
  exactamente por arte/sello, y falsos conteos sobre bordes de funda.
  Para OP09-060 y OP15-119 no se ve el supuesto cuarto o tercer ejemplar.
  Las seis discrepancias de case-25 comparten una sola foto; no son seis
  fuentes independientes.

El conjunto agrupado local se etiqueta `diagnostic_only=true`,
`training_allowed=false`; los grupos son la foto/caso histórico, no cartas
aisladas. Referencia práctica para iteraciones futuras: buscar en fotos
consentidas distintos artes del mismo código, brillos y pilas a ambos lados,
y evaluar primero abstención si hay geometrías duplicadas o desacuerdo
entre señales. No rellenar el total.

**Aislamiento de OP16-056.** La traza histórica sólo registraba la
foto del estado después de `check_right_stacks`. La instrumentación
[antes/después](case-31-transition.json) verifica que fue
`verify_horizontal_counts` la que bajó 3→2; la comprobación derecha
recibió 2 y no lo cambió.
