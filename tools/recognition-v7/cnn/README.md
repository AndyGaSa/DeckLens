# V7 · CNN ligera de dígitos (experimento sintético, bloqueado)

Clasificador local 1–4 más rechazo, 24×24, ocho filtros 4×4, activación
ReLU, pooling promedio y capa final de cinco clases. Modelos y datos no
proceden de listas, casos de evaluación ni fotos. Las muestras se generan
en memoria: fondos con ruido, polaridad/contraste, tamaños, traslación,
giro, desenfoque y JPEG, letras/dígitos fuera de 1–4, líneas y badges vacíos.
Se separaron **familias completas de fuentes y estilos UI**; los estilos
se parecen a algunas interfaces pero no constituyen una prueba de éstas.

| Sintético | n | Exactitud sin rechazo |
|---|---:|---:|
| Entrenamiento | 14.000 | 84,46 % |
| Validación de fuente/estilo nuevos | 2.500 | 84,60 % |
| Prueba de tres fuentes y estilos distintos | 3.500 | 66,11 % |

La política prefijó ≤1% de lecturas falsas en negativos y ≤1% de dígitos
incorrectos, en validación. Ningún par de umbrales de la rejilla fijada
cumplió ambas condiciones. El artefacto tiene `validation_blocked=true`
y se abstiene en todos los casos (2.800 dígitos en test). **Cero falsos
positivos por bloqueo no mide calidad del lector.** No usar en fusión ni
para aceptar cantidades. Se exponen probabilidades no calibradas para
diagnóstico, sin correcciones. Entrenamiento más renders: 16,94 s CPU
x86_64 (tiempo de pared), 263.156 KiB RSS, 0 bytes de dataset escrito.
El JSON de pesos pesa 23.467 B y su huella queda en el informe. No se
midió ARM64; usar otro conjunto de fuentes exige una nueva evaluación.

## Reproducción y API

Necesita OpenCV, NumPy y Pillow ya presentes en DeckLens, además de las
fuentes locales especificadas. No se incluyen las fuentes. Con otro
directorio pasa `--font-root`; `--font-map` acepta JSON con las claves
`train`, `validation`, `test`, cada una lista de rutas relativas, y
familias disjuntas. Las huellas de la ejecución están en el informe.

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/recognition-v7/cnn/train_digit_cnn.py --out /ruta/nueva/cnn
    python -m unittest discover -s tests -p test_digit_cnn_v7.py -v

El módulo `digit_cnn_v7.load(path)` valida forma, esquema y umbrales.
`predict(roi_gray, model)` acepta únicamente ROI grayscale de insignia,
con pequeño margen, y devuelve probabilidades en orden rechazo/1/2/3/4,
`quantity` o abstención y el motivo. No acepta una carta completa y no
decide si una ROI corresponde a cantidad. La geometría/origen del badge
y el acuerdo visual entre celdas pertenecen al llamador. El módulo no lee
ni corrige ningún mazo por sí solo.

[Informe del ajuste](reports/digit_cnn_report.json) con matrices crudas y
selectivas, desglose por fuente/estilo y barrido de validación.
[Perfil CPU calentado, sin detector](reports/digit_cnn_profile.json).
