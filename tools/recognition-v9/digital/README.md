# Candidato ejecutable de cantidades digitales V8

`DECKLENS_DIGITAL_QUANTITY_V8=candidate` aplica únicamente los valores
ya proyectados por el mismo lector de V8. Se conserva `shadow` para
diagnóstico y el valor por defecto sigue siendo apagado. V7 dorado no
cambia. El candidato exige código único ya identificado en una fila
activa, cantidad positiva legal y evidencia local, nunca inventa o quita
un líder, añade una carta ni completa un total.

[53 mazos, ejecución real](reports/digital-53.json) y
[matriz por caso](reports/deck-matrix.csv): **40/53** con el candidato
ante la base 39/53. Las salidas coinciden **53/53** exactamente con la
proyección V8 ya publicada; sin códigos empeorados. Dos mazos cambian:
uno pasa a exacto; en otro se corrige el conteo visible sin que aparezca
el líder fuera del encuadre. 19 errores de cantidad frente a 25.
Se mantiene el índice fijado y no se abren las 44 reservas. La prueba
corre a través de `vision.analyze` con dos CPU por lote.
