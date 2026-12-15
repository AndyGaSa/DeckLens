# V8 · Pilas físicas: admisión con permiso, no entrenamiento

**Estado medido:** 62 regiones V7 verificadas para QA (4 fotos, 2 eventos), **0 aprobadas para entrenamiento**. Las 62 incluyen 9 de una copia, 8 de dos, 10 de tres, 34 de cuatro y 1 con nueve. Sus regiones publicadas son rectángulos gruesos y las fotos de torneo eran públicas solo para QA local. Publicarlas o poder verlas **no** es consentimiento para usar imágenes/cortes como dataset. Aún faltan las 500 pilas aprobadas. No se ha abierto material reservado ni entrenado ningún modelo.

## Recogida local, sin activar producción

1. Una persona que pueda autorizar la aportación prepara un JPEG orientado/redactado y sin EXIF **antes de consentir**. Verifica quién puede autorizar el uso de esa foto (no solo quién la encontró). Explica por separado que aporta esta foto concreta voluntariamente para entrenamiento/evaluación locales de DeckLens, sin publicar las fotos/recortes, cómo revocarlo y cómo se conservará el recibo. Poder corregir/exportar el mazo sin consentir sigue intacto. No uses textos de torneos, metadatos de redes ni acceso público como evidencia de permiso. No enviar invitaciones automáticamente.
2. Guarda el JPEG como <sha256>.jpg y la evidencia privada como <provenance_ref>.receipt. Mantén aparte el registro privado con alcance decklens-local-training, SHA de imagen, autorización comprobada y opt-in activo. El CLI valida integridad y alcance, no la identidad ni legalidad de un recibo: una persona debe verificar el permiso de origen. No copies credenciales, contactos o texto de autorización a Git.
3. En una instancia local separada del servicio (por ejemplo, con el anotador de cuatro esquinas V3), traza **la cara frontal visible** de la pila TL/TR/BR/BL en coordenadas 0–1 sobre los bytes orientados que consentiste. Cuenta solo copias realmente visibles, no el total registrado o lo que predice DeckLens. Registra código y disposición, reflejos, solapamiento, arte mixto u otros detalles. Si no se distingue la cantidad, marca ambigüedad y conserva exclusivamente como candidato de auditoría dentro del permiso. Si la misma carta sale en dos grupos físicamente separados, anota dos regiones reales; no inventes una caja única hasta que haya un protocolo para esa observación.
4. Una segunda persona revisa código, cantidad y quad sobre la foto. Emite reviews.json y una evidencia SHA con referencia privada. Si un clic, nombre o cantidad cambia, esa revisión queda desfasada. Los registros complete_verified_deck solo se marcan si hubo comprobación independiente de la **lista completa**, no si se ven 50 y se asumió el resto. Si se devuelven imágenes, usa almacenamiento autorizado, no Git ni un formulario público por defecto.

### Contrato privado mínimo

- **Anotaciones** JSON array: id, sha256, consent_ref, photo_group, player_group, variant_group, event_group, deck_group, partition, origin, checked_visual, ambiguity, stack_kind, copies, quad, card_code, layout, annotator_ref, reviewer_ref, review_evidence_ref, flags. origin=real, stack_kind=physical, ambiguity=none solo cuando procede. layout: individual, stack o separated. Banderas válidas: glare, mixed_print, separated, overlap, sleeve, rotated, foil. partition=unassigned en una entrada nueva. Usa alias opacos con ASCII seguro, no nombres.
- **Consentimientos** por consent_ref: scope, sha256, authority_confirmed, opt_in, active, provenance_ref, evidence_sha256. **Revisiones** por id: checked_visual, annotation_sha256, reviewer_ref, evidence_ref, evidence_sha256. annotation_sha256 es SHA-256 de JSON canónico (sort_keys=True, separators=(",",":")) del subconjunto id,sha256,card_code,copies,quad,layout,ambiguity. Los archivos <ref>.receipt de ambas pruebas son privados.
- **Revocaciones** JSON array: IDs opacos, recibos o digest de foto. **Veto SHA** JSON array: hashes de reservas sin etiquetas ni rutas. Opcional --veto-groups JSON objeto por claves de grupos (event_group, deck_group, photo_group, player_group, variant_group): solo alias opacos de grupos reservados. No cargar el fichero de etiquetas evaluadoras del holdout. Un veto se comprueba antes de abrir foto. Para revisión perceptual, --near-reviewed mapa <sha_menor>:<sha_mayor>→distinct_originals únicamente tras revisión independiente de dos originales distintos.
- **Exportación** privada: el script emite approved.private.json con la forma V6 y la partición final. Para la herramienta V6 que hace el fit, conserva separado su fichero consentimientos V6, con su ámbito y prueba vigente; el comparador V8 acepta directamente el array junto a handoff.private.json,
que compromete la lista aprobada y los registros de consentimiento y retiradas.
Compatibilidad de esquema no es autorización para entrenar ahora. Las cantidades >4 quedan fuera del fit ordinario y requieren evaluación separada, no se adjuntan al conjunto 1–4.

### Volumen y variedad

Meta 500 = **125 por clase 1–4**, ideada como 100 desarrollo + 25 evaluación por clase. Se admiten grupos completos, enlazando evento/mazo/jugador/foto/variante/bytes, con semilla fija y sin usar resultados del modelo. Si hay desbalance, recoge fotos adicionales de otros eventos/jugadores, no subdividas un evento. Prioriza 1–3 (la auditoría anterior está concentrada en cuatro), con y sin brillo; fotografía varias fundas/ángulos, arte mixto, copias separadas y solapamientos, sin duplicar la misma pila. Reporta las deficiencias por clase y las banderas/layout realmente presentes. Una cuota numérica no garantiza diversidad ni autoriza fit.

Orden: evidencia y verificación → veto/retirada → identidad exacta y dHash conservador (se revisa manualmente una alerta) → rechazo de duplicados de región (conflicto = bloqueo) → particiones → recibo anónimo. Cambiar recorte, EXIF o compresión de un fichero consentido crea otra huella; no sustituyas automáticamente el original. Mantén un recibo por fuente y una política de retención/retirada. No reejecutes un fit construido antes de una revocación; invalida instantáneas y modelos afectados.

```sh
python admit_physical.py --v7-qa-receipt "$V7_SANITIZED" --out "$EMPTY_PRIVATE"
python admit_physical.py --annotations "$PRIVATE_ANNOTATIONS" --consents "$CONSENTS" \
 --reviews "$REVIEWS" --withdrawals "$WITHDRAWALS" --veto "$PROTECTED_SHA" \
 --veto-groups "$PROTECTED_GROUPS" --media "$PRIVATE_JPEGS" --evidence "$PRIVATE_RECEIPTS" \
 --v7-qa-receipt "$V7_SANITIZED" --out "$NEW_PRIVATE_SNAPSHOT"
python -m unittest -v test_admit_physical
```

Solo publicar [agregado sin datos](reports/admission-current.json) y código. Los tests son verificaciones de política con fotos ficticias; no cuentan como contribuciones reales.

El [inventario QA](reports/public-qa-inventory.json) conserva aparte cuatro enlaces nuevos foto→registro oficial. Son candidatos QA preliminares, no cuentan como pilas revisadas y no hay autorización para entrenar con esas fotos.
