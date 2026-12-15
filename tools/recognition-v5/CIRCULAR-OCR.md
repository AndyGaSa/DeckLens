# V5 · OCR de insignias circulares en sombra

Se congelaron el OCR circular y sus dependencias antes de buscar capturas. El replay comprueba SHA-256 de `digital_corner_v4.py`, su lector base y el harness histórico. Se usó V5 `6e46b49b961cb474759608c1235013aa79ea2f35`, CPU x86_64. El código de reconocimiento congelado no tiene cambios. No se abrió ninguno de los dos casos reservados y se excluyó la captura V4 de descubrimiento.

## Evidencia independiente

- **Positivo**, otra publicación de Bandai del mismo campeonato: [gráfico oficial del segundo puesto](https://pbs.twimg.com/media/HRZv9QwW8AI08wF?format=jpg&name=orig). Se verificaron visualmente el mismo disco negro sobre la esquina superior derecha, los 15 códigos con sus cantidades y el disco «1» (control de no promoción).
- **Negativo**, [publicación original de Utrecht Regionals](https://www.reddit.com/r/OnePieceTCG/comments/1wbn1t7): gráfica BountyLog con 14 códigos/cantidades revisados y multiplicadores rectangulares abajo a la derecha, sin discos en la esquina. Mide interferencias en una pantalla digital diferente.
- Cada JPEG y sus alternativas de compresión cuentan como **una sola publicación original**. Ninguna imagen ni recorte se incluye en el repositorio. Los dos ejemplos no representan toda la distribución.

| Publicación | Correcciones | Errores introducidos | Abstenciones | Exacta antes → con sombra hipotética |
|---|---:|---:|---:|---|
| Bandai, 15 cartas | 4 | 0 | 11 | No → No |
| BountyLog, 14 cartas | 0 | 0 | 14 | Sí → Sí |

Los resultados fueron iguales con el original y con recompresión JPEG de calidad 85, 65 y 45. Son métricas con **geometría, código y recuadros fijados manualmente**, no resultados de detección de mazo completo: las condiciones iniciales de cantidad fueron 1 para el positivo y cantidades correctas para el negativo. «Exacta» se refiere a las cantidades de las 50 cartas principales anotadas; no puntúa líder, detección upstream ni catálogo. No hay muestras suficientes para cambiar la configuración de producción; mantener en sombra. Los cuatro aciertos de este nuevo original no son cuatro muestras independientes.

## Reproducción

Requiere Python, OpenCV, NumPy y el checkout que contiene el código congelado. Descarga los originales de los enlaces indicados en el manifiesto **solo para la comprobación local**; guárdalos fuera de Git como `<sha256>.jpg`. Verifica su hash; no sustituyas previews/resizes. El CLI no hace red y aborta con versiones o bytes diferentes.

    python tools/recognition-v5/circular_replay.py --manifest tools/recognition-v5/circular_manifest.json --media /ruta/privada/jpeg --output /ruta/privada/circular-replay.json
    python -m unittest discover -s tools/recognition-v5 -p test_circular_replay.py -v
    python -m unittest discover -s tests -p test_digital_corner_v4.py -v

[Informe JSON](reports/circular_replay.json) con datos por publicación, variante y código; tiempos puntuales del OCR solamente.

## Control adicional: detector automático, recuadros reales

Se repitieron los dos originales con el índice ampliado congelado V4, la versión Dot `6e46b49`, selección automática de modo y flags limpios. No se suministró ningún polígono o código al detector. Se proyectó la sugerencia circular sobre una copia de la salida sin mutar el escaneo ni cambiar umbrales. El cotejo usa códigos y, por separado, asignación uno a uno por IoU ≥ 0,45 en las coordenadas originales; ignora el líder en ambos brazos.

| Publicación | Códigos ausentes / extra | Teselas ausentes / identidad incorrecta | Cantidades erróneas antes → después | Exacta antes → después |
|---|---:|---:|---:|---|
| Bandai | 0 / 0 | 0 / 0 | 4 → 4 | No → No |
| BountyLog | 0 / 0 | 0 / 0 | 14 → 14 | No → No |

Bandai: se localizaron correctamente las 15 teselas, pero quedó una detección adicional con el mismo código `OP15-077`. El OCR recibió 16 candidatos y rechazó la cuadrícula antes de leer discos. Esto no demuestra por sí solo que baste con retirar esa detección. BountyLog: la cuadrícula pasó; se examinaron 14 regiones circulares candidatas sin emitir sugerencias. **Cero cambios** en ambos mazos. No utilizar el resultado con geometría manual para prometer mejoras de extremo a extremo. La prioridad para desarrollar este formato es comprobar la robustez de la cuadrícula en otras publicaciones, no habilitar el OCR.

En una pasada x86_64 con un hilo OpenCV: detector ~8,44 s / 6,90 s; diagnóstico circular instrumentado ~1,62 ms / 15,10 ms; pico combinado 1.676.348 KiB. No se extrapola p95 a partir de dos casos. El informe guarda las huellas individuales del índice y su inventario completo.

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/recognition-v5/circular_end_to_end.py --cache /ruta/cache-v4-ampliado --media /ruta/privada/jpeg --manifest tools/recognition-v5/circular_manifest.json --output /ruta/privada/e2e.json --csv /ruta/privada/e2e.csv
    python -m unittest discover -s tools/recognition-v5 -p 'test_circular*.py' -v

[Informe JSON](reports/circular_end_to_end.json) · [Matriz CSV](reports/circular_end_to_end.csv).

[CSV por variante](reports/circular-matrix.csv) · [CSV de cambios de cantidad](reports/circular-code-changes.csv).
