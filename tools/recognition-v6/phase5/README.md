# V6 · Geometría previa al OCR circular (sombra)

Desactivado por defecto. Con `DECKLENS_DIGITAL_GRID_V6=shadow`, `vision.analyze`
devuelve `digitalGridV6` junto a las detecciones originales. No modifica
códigos, recuento, exclusiones u orden del mazo. Sin variable no añade el
campo. Conservar en sombra; esto no activa una opción de escritura.

1. Ejecuta el criterio de cuadrícula V4 sobre los cuadriláteros digitales
   de cartas, sin líder ni exclusiones. Si ya era cuadrícula, aplica el lector
   circular V4 sin limpieza.
2. Solo si falla, busca duplicados del mismo código con relación mínima de
   área 0,70, IoU ≥ 0,65 y distancia entre centros ≤ 0,22 anchos. Identidades
   conflictivas o cadenas de solape no transitivas se abstienen, sin escoger
   según el resultado. Para un componente válido, la geometría con más matches,
   menos dudas y menor índice actúa como representante.
3. Comprueba de nuevo la **misma** cuadrícula. Si pasa, el lector de círculos,
   glifos, umbrales y consenso entre anclas sigue siendo V4, sin cambios. No
   se duplica el constructor de características ni se reescanea el mazo.
4. `projection` solo expresa el cambio hipotético para códigos únicos con
   cantidad 1 y sugerencia elegible. El representante de un duplicado puede
   participar como evidencia geométrica pero **no** cambia cantidades de ese
   código: se desconoce si dos filas activas representan la misma cantidad. El
   escáner no consume `projection`; el evaluador la puntúa aparte.
   Los estados y `dropped_slots` indican abstención o colapso en la vista
   de evidencia, no eliminación de detecciones.
   Si no hay pareja de tamaño comparable, solo se permite quitar una observación
   de tamaño atípico (desviación >10% de la mediana), dejando ≥90% de cajas.
   Debe medir ≤70% del área y estar contenida en ≥85% por una única caja más
   grande del mismo código. Se conserva la cantidad activa en ambos casos.

La motivación fue el diagnóstico público ya expuesto de V5: el escáner
presentaba 16 cajas para 15 teselas en Bandai y el lector no había empezado
a leer. La corrección no se diseña para esa publicación ni para un código.
La escena BountyLog de V5 es control rectangular. Ambos son diagnósticos,
no casos nuevos para estimar generalización.

El archivo `freeze.json` fija el código antes de ejecutar el control nuevo,
que se mantiene separado. Pruebas sintéticas:

    python -m unittest discover -s tests -p test_digital_grid_v6.py -v

En una pasada local del escáner, usa mismo binario, catálogo, índice y JPEG
para base y candidato, o compara con la salida inmutable de `items` y su
proyección paralela. Cuenta diferencias por cantidad, omisiones, extras,
listas exactas y abstenciones. No compartir JPEG ni recortes.


## Diagnóstico expuesto con el escáner real

| Publicación | Cuadrícula base → candidata | Errores de cantidad | Total exacto |
|---|---|---:|---|
| Bandai | rechazada → aceptada | 4 → 3 | No → No |
| BountyLog | aceptada → aceptada; ninguna lectura circular | 14 → 14 | No → No |

Bandai tenía una caja más pequeña encerrada aproximadamente en el 95% de su
área por otra del mismo código. La vista OCR pasó de 16 a 15 cajas sin dejar
fuera ninguna detección activa. Cuatro lecturas correctas; tres cantidades
ya existentes no eran elegibles, y se proyectó una corrección (1→4).
El resultado no estima generalización ni autoriza activar el OCR.

Con los JPEG oficiales de diagnóstico fijados en `tools/recognition-v5/circular_manifest.json`
descargados por separado, y el cache local V4 ampliado:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/recognition-v6/phase5/diagnose.py --cache /local/cache-v4 --media /local/jpeg-sha-named --out /local/diagnostic.json

[Informe JSON](reports/old-diagnostic.json). El runner no accede a entradas V6.


## Evaluación independiente

Dos originales japoneses nuevos, con cabecera identificativa enmascarada
sin alterar casillas ni insignias, fueron 51/51 antes y después. Tres
controles rectangulares, cero falsos cambios circulares; no resolvimos
sus 45 errores de cantidad. Dos derivados JPEG reducidos (no muestras
independientes) también quedaron exactos sin cambios. Las siete pruebas
con salidas activas comparables se mantuvieron idénticas. La corrección
observada en el caso antiguo sigue siendo diagnóstico, no mejora demostrada
en los independientes. Mantener apagado salvo sombra.

[Protocolo, matriz y recibos independientes](INDEPENDENT-QA.md) ·
[cobertura de búsqueda de una segunda captura](reports/COVERAGE-RECEIPT.md).
