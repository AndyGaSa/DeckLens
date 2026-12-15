# V9 · Fragmentos SIFT con desplazamiento coherente

Experimento geométrico local, sin entrenamiento. Rectifica la cara frontal
según el cuadrilátero orientado del escáner, incluyendo márgenes alrededor.
Busca fragmentos RootSIFT de hasta seis impresiones del mismo código,
excluyendo zonas de plantilla poco distintivas. Exige coincidencias
distintivas, ancla delantera verificada, desplazamiento casi común y soporte
espacial en la franja que debería quedar visible. Consolida variantes de
arte que explican el mismo desplazamiento en una única copia; ignora
propuestas con direcciones incompatibles. No compara listas, torneos o
totales esperados. El módulo no se carga desde el escáner principal.

`apply(image, scan, reference_root, mode="shadow", catalog=...)` devuelve
diagnósticos y `candidate_projection`; `mode="project"` habilita también el
mapa separado `projection`, sin editar `scan` en ningún modo. Omite códigos
duplicados, líderes/DON mediante catálogo, dados y límites no ordinarios.
Solo se permite aumentar una copia al haber evidencia adicional. La
ausencia de fragmentos no demuestra que sobre una copia: no baja el conteo.

## Resultado de desarrollo (no promocionar)

- 25 fotos históricas aisladas: **16/25 → 16/25 exactas**, 18 → 17 errores
  por código, una corrección y cero regresiones. El cambio está en h31;
  el mazo sigue sin ser exacto.
- h04: 1 frente a 2; no se verificó un ancla suficiente de las dos
  ilustraciones candidatas, y se abstuvo.
- h15: 1 frente a 4; ancla manga de 78 coincidencias, sin desplazamientos
  suficientes de los fragmentos de arte regular. La prueba unitaria de
  artes mixtas **no** implica resolver esta foto real.
- h23: 4 frente a 3; ancla de 24 coincidencias, sin prueba auxiliar fuerte.
  No se baja una cantidad por ausencia de evidencia.
- x86_64, un hilo de OpenCV, decodificación y pasada adicional sobre
  geometría congelada: mediana 990,26 ms, p95 2.513,74 ms, pico del proceso
  208.352 KiB. No es un tiempo de escaneo completo ni medida ARM64.

No se abrieron los 44 casos reservados y no se cambió producción. Pese a
una mejora puntual, el coste y la falta de mejoras en listas exactas no
justifican integrar el contador en el flujo principal.

## Reproducción

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python tools/recognition-v9/fragments/replay.py --manifest /private/dev.json --manifest-sha256 322ed799b8e2ab3c51b75e8e5a4def92b178b3e890c7ca91410439d9f685c970 --images /private/development-jpeg --cache /private/frozen-v8-cache --output /private/replay.json
    python -m unittest discover -s tests -p test_fragment_offsets_v9.py -v

[Informe comparativo](reports/dev-fragments.json) · [Diagnósticos de foco](reports/priority-fragments.json).
No se incluyen archivos de imágenes o referencias de publicaciones.
