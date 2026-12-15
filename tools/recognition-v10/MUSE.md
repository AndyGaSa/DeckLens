# Una comprobación de precisión en sombra

Usar el [protocolo aislado](https://github.com/AndyGaSa/DeckLens/blob/ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb/tools/digital-release/MUSE-READONLY.md) con release ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb en /release. Mantener el snapshot, archivos, límites, red desactivada, un núcleo, 180 segundos y montaje de solo lectura. Ningún cambio en producción. Dejar la comprobación de tres imágenes previa intacta.

Para esta prueba adicional prepara CHECK_DIR absoluto con solo check_shadow.py y gold_reference.py de esta carpeta. Añade antes de --entrypoint el montaje

    --mount "type=bind,src=$CHECK_DIR,dst=/check,readonly"

Sustituye desde --entrypoint hasta el final por

    --entrypoint python "$ARM_IMAGE" -B /check/check_shadow.py /release /qa

El script fija off y shadow, exige igualdad de salidas, verifica el hash del positivo new-001 y puntúa una copia en memoria de los conteos propuestos contra mi transcripción manual de los 17 códigos visibles. No activa candidate. Publica únicamente JSON agregado y estado de salida. Si falla conserva el informe y detente. Un positivo de desarrollo no acredita generalización.

Verificado en x86 desde la raíz de V10, con cache local y ruta al checkout aislado del release:

    python tools/recognition-v10/check_shadow.py /ruta/release /ruta/qa

Resultado local con los 5.472 archivos del catálogo anterior, distinto del índice de Oracle:

    {"proposals":15,"changes":15,"base_exact":false,"projection_exact":true,"regressions":0,"missing":0,"extra":0,"wrong_quantity":0}

También se probó localmente el candidato mediante smoke.py sobre esa misma imagen. Exacta con 15 mejoras, cero regresiones. No cambiar el protocolo de Muse a candidate.
