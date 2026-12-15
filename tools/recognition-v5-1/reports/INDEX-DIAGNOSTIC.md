# V5.1 · case-04: pérdida causada por el orden de las correspondencias

La foto de desarrollo muestra dos caras azules adyacentes del mismo arte en
la región revisada de OP18-088: ambos círculos de coste 6 y dos tramos del
nombre están expuestos. El 1 de V4 era una copia visible recuperada, no la
cantidad final correcta. No se usó el total de la lista para contar.

Con los descriptores de entrada idénticos y sin flags de escaneo, V4 devuelve
1 y V5 corregido devuelve 0, también con las cuatro altas invertidas. La
primera divergencia sucede **antes de suprimir solapes, leer o contar**:
el primer ajuste afín del arte OP18-088_p1 tiene los mismos 17 pares
descriptor-consulta y 7 filas inlier. Sin embargo, la ordenación global no
estable de propietarios reordena los empates. RANSAC obtiene 6 → 5 puntos
únicos y una extensión de 204,089 → 49,939 px, inferior al umbral de 52 px.
El ajuste inicial se descarta. La segunda pasada restringida conserva la
propuesta de siete puntos, pero no recupera el código final en V5.

En los 18 descriptores que votaron por el código (17 p1 y 1 otra impresión),
los cuatro vecinos IVF no cambian de V4 a V5. Los cuatro vecinos exactos
tampoco cambian. IVF y búsqueda exhaustiva discrepan entre sí en 3/18 en
ambos índices; esa aproximación no explica esta pérdida.

Con máscaras 0 a 15 (bits Nami, Katakuri, Mihawk, OP15-113), solo
0, 1, 10 y 11 devuelven 1. Los demás devuelven 0. Invertir 10 conserva 1,
invertir 12 conserva 0, e invertir 15 conserva 0. Cuatro artes ajenas
reescaladas del catálogo congelado (OP01-001…004) también causan 0 en
ambos órdenes. El fenómeno no depende de la nueva impresión fotografiada.

Contrafactual: sustituir exclusivamente `np.argsort(owners)` por
`np.argsort(owners,kind="stable")` restaura 1 en V5 y V5 invertido y conserva
1 en V4. Con orden estable, la secuencia completa de los 18 votos coincide.
Esto restaura la base, no resuelve ambas copias. No propone activar un cambio
global sin medir los siete casos y el banco de 34.

- [Máscaras, controles y primera divergencia](case-04-factorial.csv)
- [Vecinos, correspondencias y hashes](case-04-trace.json)

Reproducción (foto e índices aportados fuera del repositorio):
```sh
OPENBLAS_NUM_THREADS=1 python tools/recognition-v5-1/index_factorial.py \
  --base /frozen/v4-cache --expanded /frozen/v5-corrected-cache \
  --photo /local/case-04.jpg --code OP18-088 --out /local/diagnostic
# Contrafactual: repetir en otro destino con --stable --masks 0 15.
# Orden seleccionado: --masks 10 12 --reverse 10 12.
# Control: usar un cache expandido aparte con las cuatro entradas ajenas,
# construido por overlay() de tools/recognition-v5/art_full_photo.py.
```
Es un diagnóstico x86 local; sus tiempos incluyen instrumentación y no
constituyen un benchmark de latencia de producción/Oracle. No se abrieron
mazos reservados ni se publica la imagen.
