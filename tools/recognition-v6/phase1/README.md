# Fase 1 · dos mazos independientes, sin ajustes

V4 congelado y V5.1 congelado, con `DECKLENS_STABLE_SPAN_RETRY_V51=1`
sólo en V5.1 y los índices correspondientes. Los dos originales coinciden
por hash con la reserva previa. Ningún ajuste antes ni después de verlos.

| Medio | V4 | V5.1 |
|---|---:|---:|
| Captura digital completa | 51/51, exacta | 51/51, exacta |
| Foto física con reflejos/premios | 44/51 de la lista registrada | 44/51 de la lista registrada |

No hay diferencias entre brazos; la foto física omite siete copias
registradas de dos códigos, sin extras ni cantidades erróneas entre los
códigos encontrados. No se verificó visibilidad individual de las copias
ocultas: no es una métrica de conteo visual. **1/2 exacta** en ambos brazos
no permite concluir equivalencia ni mejora general. Esta pareja queda
sellada de nuevo como evaluación, nunca como material de desarrollo.

Una ejecución serial con afinidad de dos CPU. Mediana/máximo aproximados:
V4 7,65/9,48 s y V5.1 7,35/9,01 s; unos 1.548 MiB RSS ambos. Con n=2
no es una comparación de velocidad. No se aplicó límite duro de RAM.

[Resumen con hashes y versiones](results/summary.json) ·
[matriz](results/matrix.csv) · [por código](results/per-code.csv).
Para repetir usa `python reproduce.py --help` y los dos archivos originales
y listas selladas fuera de GitHub. No se suben imágenes ni etiquetas crudas.
