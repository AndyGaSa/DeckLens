# V7 fase 5 · cuatro fotos de torneo con referencia independiente

Cuatro fotos físicas originales del organizador en dos grupos de evento
(Kioto Estándar y Extra), cada una emparejada por evento, participante y
puesto con la lista estructurada de la clasificación oficial BANDAI TCG+.
Las cuatro listas de 51 cartas coinciden código por código con dos
publicaciones editoriales. Las editoriales solas no bastaban para
establecer independencia; los recibos de clasificación sí separan el
registro de la fotografía. No se usaron predicciones como etiquetas.
Fuentes primarias: [registro Estándar de BANDAI](https://d.bandai-tcg-plus.com/opja/tournament/single/01M09CAXG635MZYPXB6Y29HKTN)
y [registro Extra de BANDAI](https://d.bandai-tcg-plus.com/opja/tournament/single/01M098W772RWHRXN9N0K4T0GEF).

Revisión manual: **62 regiones con cantidad visible** y coincidente con
la referencia por posición/orden; 53 pilas solapadas, 9 regiones de una
sola carta, 4 fotos con reflejos y artes/impresiones mezclados y una pila
de 9 copias. Los códigos proceden de las listas; no se leyó visualmente
cada código impreso. Los límites son rectángulos gruesos, no máscaras ni
cuadriláteros exactos de la carta frontal. No hay permiso de entrenamiento:
son diagnósticos de conteo y QA, no una evaluación ciega del modelo.

## Entregables

- [Regiones verificadas con coordenadas normalizadas](physical-verified-regions.csv).
- [Conteos por región y banderas](physical-annotations.csv).
- [Cotejo oficial Estándar](registered-standard-receipt.json) y
  [Extra](registered-extra-receipt.json).
- [Cotejo editorial](corroboration.json), [deduplicación exacta](frozen-base-dedup.json),
  [control perceptual](perceptual-dedup.json) y [veto de huellas reservadas](protected-fingerprint-dedup.json).

Ningún archivo contiene fotos, recortes, autores, listas completas ni
enlaces directos a la foto. El perfil físico se separa por evento y foto.
Hay un participante conocido de otro evento: no afirmar independencia
por jugador ni mezclar el lote con las tasas digitales. Deduplicación
por SHA, publicación y control dHash frente a los 37 archivos históricos,
14 de desarrollo V6 y dentro del lote. Un dHash distinto por sí solo no
demuestra que no exista una variante.

## Reproducción local

El manifiesto local enlaza reclamo visual, región y fuente oficial. El mapa
alias→autor/puesto y las imágenes no salen de la carpeta de QA. Los
verificadores son de solo lectura y no consultan el escáner.

    python verify_physical_cohort.py --manifest "$DEV" --photos "$PHOTOS" \
      --veto-fingerprints "$VETO" --registration-receipt "$STANDARD" \
      --registration-receipt "$EXTRA" --out "$SANITIZED"
    python check_registration.py --official-html "$REFERENCE_HTML" \
      --private-manifest "$DEV" --private-aliases "$REVIEWED_MAP" \
      --out "$RESULT_RECEIPT"
    python annotation_geometry.py --manifest "$DEV" --photos "$PHOTOS" \
      --registration-receipt "$STANDARD" --registration-receipt "$EXTRA" \
      --out "$GEOMETRY_CSV"
    python -m unittest discover -s tools/recognition-v7/physical -v
