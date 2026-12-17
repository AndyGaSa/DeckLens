# V28 · Revisión de fotos físicas

Estado: **candidato experimental, no desplegado**. Base V27.1 `beae508`. Candidato congelado `86647eee26468e5ee360a1d46bafb6eee8b83254`. Por defecto `DECKLENS_PHYSICAL_V28` está desactivado; establecerlo a `1` habilita exclusivamente la revisión de fotos físicas. No cambia capturas digitales, ni el índice, ni las dependencias de inferencia.

## Resultado sobre fotografías originales

Se recuperaron 31 JPG públicos con SHA-256 coincidente con los manifiestos del repositorio. La referencia de cada foto es la lista externa existente, no una predicción. Se usó un catálogo reconstruido de 5.452 artes y el mismo índice en ambos brazos. La fuente oficial de las cinco referencias regionales opcionales no respondió; no estaban disponibles en ninguno de los brazos. Las diferencias respecto a las cifras de informes anteriores se atribuyen al entorno y catálogo reconstruidos, no a mejoras comparables entre bancos diferentes.

| Banco | Fotos | Exactas V27.1 → V28 | Omisiones | Extras | Cantidades erróneas | Error absoluto de copias |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Desarrollo | 18 | 7 → 11 | 13 → 11 | 1 → 0 | 8 → 1 | 41 → 25 |
| Europa, verificación separada | 13 | 2 → 4 | 9 → 9 | 7 → 7 | 18 → 16 | 62 → 59 |

- Desarrollo: 0 regresiones por código. Europa: 1. Ninguna lista que era exacta dejó de serlo. El caso europeo `1810052278394528161` bajó OP07-057 de 3 a 2 pese a que su referencia indica 3. No se retocó el candidato después de abrir la comparación europea.
- 31 fotografías reales, no sintéticas. Ambos bancos ya existían en el proyecto: no constituyen una prueba ciega con usuarios o mazos nuevos. Europa se mantuvo aparte durante las iteraciones de V28.
- Revisión incremental en CPU x86: media/p95 de 0,72/1,59 s en desarrollo y 0,64/1,45 s en Europa. RSS máximo del proceso de replay con índice cargado: 1.119 MiB. No son tiempos de escaneo completo ni medidas en Oracle.
- 147 pruebas unitarias aprobadas. Se volvieron a escanear las 12 fotos con cambios usando `app.read_print` y el flag activo. Las 12 reprodujeron exactamente las cantidades del replay: [confirmación de extremo a extremo](full-confirmation.csv). Las ejecuciones se hicieron en dos procesos concurrentes; los segundos de ese CSV no son un benchmark de latencia aislada.

## Cambios

- Comparación de franjas rectificadas en varias alturas de la carta contra impresiones conocidas del mismo código. Alineación de las franjas y corroboración de espaciado físico entre pilas.
- Segunda comprobación de franjas desplazadas: recupera copias cuando el marco estimado no coincide con los límites impresos. Requiere dos posiciones del patrón concordantes.
- Revisión de cantidades con evidencia de terminación del borde real o del borde de una carta vecina reconocida. No se asignan las copias necesarias para llegar a 50.
- Recuperación localizada de frentes en huecos apoyados por geometría, CLAHE, correspondencias SIFT, verificación de pose y comparación visual del catálogo. No hay un escaneo global adicional para recuperar frentes.
- Exclusión reversible de detecciones duplicadas desproporcionadas y fuera del encuadre. Posible sustitución excepcional de una pila falsa por un líder mucho mejor localizado.

Se descartaron la variante de búsqueda de descripción por múltiples vecinos y la búsqueda de apariencia sin SIFT por no aportar mejoras en desarrollo. No se añaden pesos, servicios externos o etiquetas extraídas de usuarios.

## Reproducción

Desde la raíz, con dependencias e índice preparados y JPG normalizados mediante `sources.post`, verificando los SHA-256 de los manifiestos `development15.json`, `eu25.json` y `eu22.json`:

```sh
export PYTHONPATH=.
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=2
python tools/physical-v28/benchmark.py predict --output /tmp/v28-predictions.json
python tools/physical-v28/benchmark.py score --predictions /tmp/v28-predictions.json --output /tmp/v28-matrix.csv
python -m unittest discover -s tests
```

Para dos lecturas completas de cada imagen añadir `--full` al comando `predict`. Para reutilizar escaneos previos, pasar `--replay DIRECTORIO` con JSON locales `[ruta, referencia, scan]`; no se usan las cantidades esperadas durante la inferencia. Las predicciones se escriben y se calcula su SHA-256 antes de puntuar. Las huellas del código y del catálogo están en [freeze.json](freeze.json), las predicciones y su [sello](prediction-seal.json) en [predictions.json](predictions.json), y las métricas por foto en [results.csv](results.csv). No se incluyen fotografías ni el catálogo de imágenes.

## Decisión de entrega

Conservar apagado: aún hay una regresión de cantidad en Europa, donde las omisiones no disminuyen. El aumento de exactitud es importante, pero no suficiente para certificar la calidad en producción. Revertir retirando la variable de entorno y reiniciando; no hay migraciones. El siguiente paso es una evaluación nueva y separada con más fotos físicas y las referencias regionales disponibles, antes de considerar la promoción.
