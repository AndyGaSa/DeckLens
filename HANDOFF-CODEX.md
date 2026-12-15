# DeckLens Quantity V4 · relevo para Codex

**No recomiendo activar ningún cambio de conteo.** Reejecuté la base V3 y
comparé las variantes sobre sus mismas regiones, 34 mazos / 37 fotos /
catálogo Dot de 5.476 JPG. Se mantuvieron **19/34 exactas, 12 omisiones,
2 extras y 26 errores de cantidad** en la configuración seleccionada.
No se alcanzó la meta del 50%. Nada de merge, despliegue o entrenamiento.
Los dos mazos reservados nuevos permanecen sin puntuar.

## El conteo físico no pasa la puerta

| Brazo | Cantidades mal / 34 | Exactas | Listas exactas perdidas | Mediana extra en su dominio |
|---|---:|---:|---:|---:|
| Base | 26 | 19 | 0 | — |
| A · homografía | 26 | 19 | 0 | 36,3 ms |
| B · bordes repetidos | 34 | 14 | 5 | 58,1 ms |
| C · franjas NCC | 33 | 13 | 6 | 71,5 ms |
| D · coste y elementos repetidos | 26 | 19 | 0 | 49,4 ms |
| E · agregación y duplicados | 26 | 19 | 0 | 2,2 ms |
| Concordancia B/C/D | 26 | 19 | 0 | 188,3 ms |
| OCR digital de cuadrícula | 26 | 19 | 0 | 12,6 ms |
| OCR de círculo, exploratorio | 22 | 19 | 0 | 16,3 ms |

A rectificó **383 regiones** pero no puede deducir cantidad por sí sola.
B corrigió un Galdino 2→3 y empeoró otros nueve códigos. No se fusionó
ninguna variante: ninguna mejoró desarrollo sin regresiones. No se usa
el total de 50 ni se fuerza un playset. La regla de copias es sólo un
veto de plausibilidad para una nueva propuesta. RSS pico x86: **2.062 MiB**
en el escáner base y **170 MiB** por worker de replay de cantidades; no
son picos simultáneos de producción. La mediana extra mide postproceso
con la imagen ya decodificada.

**Señal útil sin validar:** el OCR de círculos superpuestos corrigió
**4 de los 5 errores locales en una captura de validación**, sin arreglar
la lista completa ni introducir cambios en el resto del banco. Se añadió
tras revisar ese formato visualmente, quedó fuera de selección y no es
prueba independiente. Próximo paso: nuevas capturas del mismo tipo con
etiquetas verificadas y variedad de escalas; no abrir los dos holdouts
reservados para elegir umbrales.

## Oracle D y diagnóstico visual

El informe de Muse verifica **23/34 exactas, 35 errores: 22 de cantidad,
11 omisiones y 2 extras**. Las 37 fotos coinciden por SHA, pero Oracle
usa otro catálogo e índices ARM64; un 22 en el replay Dot no es un
resultado de Oracle. Audité los 22 errores: 10 pilas solapadas, 6 insignias
digitales, 3 posibles bordes falsos, 2 reflejos y 1 posible duplicado.
Sin caso de copias separadas confirmado en esos 22. Los paneles leen
cifras de D y marcan líneas/iconos de la traza independiente de Dot V3.
No afirman qué voto falló en Oracle. Pedir a Muse trazas por región con
las mismas opciones, sin reiniciar producción, antes de atribuir causas.

## Las 7 omisiones de desarrollo

Con cuadriláteros manuales ciegos al clasificador: **top 1: 2/7;
top 5 y top 10: 3/7**. Los siete códigos existen en el índice. Buggy y
el líder Luffy recuperaron top 1 con el arte correcto; O-Robi, top 3.
Los otros cuatro no entraron en top 10 y su dibujo observado difiere de
las variantes indexadas. For Fun se verificó contra la ficha japonesa
promocional de Bandai: el JPG indexado es otra ilustración. Un recorte
correcto no basta si el catálogo no cubre el arte.

[Reproducción](tools/recognition-v4/README.md) ·
[Matriz](tools/recognition-v4/reports/matrix.csv) ·
[Cambios por código](tools/recognition-v4/reports/changes.csv) ·
[Auditoría Oracle](tools/recognition-v4/reports/oracle-d-quantity-errors.csv) ·
[Ranking de recortes](tools/recognition-v4/reports/ranked-crops.csv).
