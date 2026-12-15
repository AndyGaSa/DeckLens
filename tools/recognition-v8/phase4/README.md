# V8 · Cantidades físicas: protocolo de comparación

**0 regiones reales elegibles confirmadas.** Los ejemplos públicos y las
anotaciones de QA no son permisos para entrenamiento. No se leyeron fotos
ni etiquetas reservadas, ni se generaron pesos entrenados ni métricas de
exactitud. El inventario con el registro disponible vacío no leyó archivos
de imagen; `train` se negó antes de crear un directorio de modelos.

La comparación queda preparada fuera del escáner: logit ordinal ligero
(V6) contra MobileNetV3-Small sin preentrenamiento, y legacy como referencia.
Ambos reciben la misma región rectificada de la foto. Solo sombra, con
abstención fija a 0,70 / 0,15 de margen y retorno a legacy; no se ajusta
nada con los datos de evaluación. No se fuerza un total de 50. Python,
NumPy y OpenCV bastan para inventario/ordinal; el MobileNet necesita
PyTorch CPU, torchvision correspondiente y ONNX solo para entrenar/exportar.
Su evaluación usa OpenCV DNN, no PyTorch ni servicios externos.

## Datos y comparación

- JSON array privado de fase 3 con los campos de V6: `id, photo_group, player_group,
  variant_group, consent_ref, sha256, partition, origin, checked_visual,
  ambiguity, stack_kind, copies, quad`. Añade `event_group, deck_group,
  card_code, layout, reviewer_ref, review_evidence_ref`. Todos los
  identificadores son opacos. `layout`: single, horizontal, vertical,
  mixed, separated; también acepta individual/stack de fase 3. Documenta el área completa y excluye pilas ambiguas
  o recortes invasivos de otro código. El cuadrilátero normalizado sigue
  siendo el de la carta frontal; no se generan etiquetas por predicción.
- Consentimiento privado vinculado al SHA de la foto y probado por una
  persona que tiene autoridad para concederlo. Reutiliza el registro y
  alcance V6 `decklens-local-training`; la finalidad editorial no cuenta.
  Guarda el registro de retiradas fuera de Git. Si cambia, se bloquea
  la comparación con pesos anteriores hasta revisar contribuciones y
  reentrenar. El CLI exige 100 regiones de desarrollo y 25 de evaluación
  por cantidad, además de cinco fotos y dos eventos independientes por
  cantidad en desarrollo. Esto no autoriza activar el modelo.
- Particiones disjuntas por foto, familia de variantes, jugador, evento y
  mazo. La preparación solo recibe desarrollo y evaluación autorizados;
  nunca le pases los dos conjuntos reservados del proyecto.
- **Legacy congelado:** JSON privado con `engine_sha256`, `index_sha256` y
  `regions: {id:{qty,card_code,region_sha256}}`. El hash de región usa
  `region_hash` sobre SHA del JPEG y su quad para exigir emparejamiento
  exacto. Códigos mal identificados o cantidades fuera de 1–4 no se
  completan: se declaran no emparejados. Para listas completas, campo
  opcional `decks: {deck_group:{reference_is_complete,paired_ids,
  baseline_counts,expected_counts}}`, con referencia independiente
  completa, cantidades de **todos** los códigos (incluidos errores de
  omisión/extra) y conjunto de IDs emparejados. No confundir exactitud
  en regiones emparejadas con listas exactas completas.
- Informe privado: matrices de confusión, precisión de conteo, MAE,
  abstenciones, mejoras/regresiones, exactitud de mazos completos,
  CPU mediana/p95 por ROI y RSS de proceso. Los tiempos excluyen
  extracción de JPEG y rectificación, no representan latencia de página
  ni ARM64.

Ejecuta la admisión de fase 3 de nuevo cuando cambie el consentimiento
o las retiradas. El comparador no acepta listas sin el recibo de admisión
que compromete anotaciones, consentimientos y retiradas vigentes.

Desde la raíz, tras preparar los datos privados:

    BASE="--annotations /private/admission/approved.private.json --admission-receipt /private/admission/handoff.private.json --consents /private/consents.json --withdrawals /private/withdrawals.json --media /private/jpeg"
    python tools/recognition-v8/phase4/count_models.py inventory $BASE --output /private/inventory.json
    python tools/recognition-v8/phase4/count_models.py train $BASE --models /private/version-new --output /private/training.json
    python tools/recognition-v8/phase4/count_models.py evaluate $BASE --models /private/version-new --legacy /private/legacy.json --output /private/evaluation.json

`--arches ordinal` permite probar solo el ordinal con datos autorizados
sin instalar nada más. Sin muestras, verifica únicamente la admisión,
partición y contabilidad de evaluación con fixtures y sin entrenamiento:

    python -m unittest discover -s tools/recognition-v8/phase4 -p test_count_models.py -v

Smoke **únicamente de mecánica** del exportador:

    python tools/recognition-v8/phase4/smoke_dummy_onnx.py

MobileNet sin entrenar, entrada con ceros, peso temporal eliminado al salir:
[recibo del smoke](reports/dummy-onnx-smoke.json). No es un modelo utilizable
ni una prueba de calidad. No se entregan pesos ficticios.
