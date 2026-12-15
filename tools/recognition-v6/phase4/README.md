# V6 · Cantidades físicas ordinales (solo investigación)

**0 ejemplos autorizados confirmados. No se entrenó un modelo.** El inventario
de desarrollo accesible solo contiene ejemplos públicos de diagnóstico y no
incluye un registro de consentimiento para estos archivos. No se consultaron
las etiquetas ni los bytes de los dos casos reservados. No se produjo un
benchmark real, pesos entrenados ni métricas a partir de sintéticos.

`ordinal_stack.py` es un CLI fuera del escáner. Ajusta un logit ordinal de
efectos proporcionales con tres umbrales ordenados, pero solo si hay al menos
cinco grupos de foto con etiqueta por clase. Extrae gradientes y resúmenes
de la cara rectificada, sin código, mazo, usuario, referencia predecida ni
pesos aprendidos de la versión sintética. Las cifras de probabilidades no
están calibradas; abstención fija de 0,70 y margen 0,15, con fallback a
legacy. No se cambian cantidades del escáner ni se busca un total de 50.

## Registros privados

- JSONL por región: `id, sha256, photo_group, player_group, variant_group,
  consent_ref, partition, origin, checked_visual, stack_kind, ambiguity,
  copies, quad`. Identificadores opacos. `partition`: development, evaluation
  o reserved. Mismo jugador, foto, reencuadre o variante visual va al mismo
  conjunto. `origin=real`, `stack_kind=physical`, `checked_visual=true`,
  `ambiguity=none` y `copies=1..4` para entrar. Cuadrilátero de la cara
  frontal en píxeles **normalizados** respecto al JPEG ya orientado: superior
  izquierda, superior derecha, inferior derecha, inferior izquierda. Guarda
  oclusión, reflejo y evidencia (bordes, costes repetidos, copias separadas)
  en el registro privado. No incluyas una región con incertidumbre visual.
- El registro independiente de permisos es un JSON cuyo índice es
  `consent_ref`, con `{scope:"decklens-local-training",sha256:"…",
  authority_confirmed:true,provenance_ref:"…"}`. Conserva la prueba original
  donde corresponda, nunca en Git. Una casilla, una publicación, una
  corrección de mazo y un resultado automático no conceden consentimiento.
- Lista JSON de retiradas con referencia, SHA o grupos bloqueados. Para
  retirar, elimina fotos, recortes y copias autorizadas, invalida modelos
  derivados y vuelve a ajustar. El modelo y los manifiestos son privados.
- Usa JPEG sin EXIF ni información personal con nombre `<sha256>.jpg`.
  Usa `umask 077`. Separa físicamente cohortes reservadas; el CLI no recibe
  conjuntos sellados y no acepta entrenamiento de «evaluation» ni «reserved».
- El baseline privado es un JSON con `engine_sha256`, `index_sha256` y
  `quantities:{id:{qty,region_sha256}}`, fijado antes de revelar etiquetas y para la misma
  región del mismo JPG. Calcula la huella con `region_hash` usando solo SHA-256 del JPEG y su cuadrilátero; cualquier discrepancia aborta. No puntúes mazos sin detección casando a ojo el código;
  omisiones y ambigüedades quedan fuera y se informan como no emparejadas.

Ejecutar desde la raíz con un directorio privado, usando nuevos nombres de
salida; sustituye `inventory` por `train` para ajustar solo desarrollo:

    python tools/recognition-v6/phase4/ordinal_stack.py inventory --annotations /private/regions.jsonl --consents /private/consents.json --withdrawals /private/withdrawals.json --media /private/jpeg --output /private/inventory.json
    python tools/recognition-v6/phase4/ordinal_stack.py evaluate --annotations /private/regions.jsonl --consents /private/consents.json --withdrawals /private/withdrawals.json --media /private/jpeg --model /private/model.json --legacy /private/legacy.json --output /private/evaluation.json

Los tests usan fixtures pequeños y no se reportan como resultados del modelo.
Para una decisión independiente hará falta un lote más amplio con regiones
visualmente verificadas, laterales limpios, control de agrupación y evidencia
de lados izquierdo/derecho; no utilizar fotos públicas del benchmark para ajustar.

La auditoría de desarrollo encontró tres controles importantes: un rectángulo
que invade una carta de otro código, dos detecciones que reclaman una misma
pila y un recuento derecho que contradice tres cabeceras a la izquierda. Son
diagnósticos, no ejemplos de entrenamiento. Anota `ambiguity` distinta de
`none` cuando no puedas atribuir inequívocamente las copias al cuadrilátero.
No incluyas como filas independientes las detecciones duplicadas de una misma pila.

## Diagnóstico medido y contrafactual del contador actual

En 25 fotos de desarrollo del banco histórico quedaron 14 errores de
cantidad (3 omisiones y 1 extra aparte). Doce de los 14 ya estaban en la
primera lectura y no cambiaron. Las etapas archivadas son snapshots, no
atribuyen causalidad a funciones no instrumentadas. La
[lectura antes/después](reports/case-31-transition.json) confirma que el
verificador horizontal bajó 3→2 en un caso con tres cabeceras visibles.
El contador derecho no lo bajó.

[Auditoría de 14 errores visibles](reports/PHYSICAL-VISUAL-AUDIT.md) ·
[CSV visual](reports/visible-quantities.csv) ·
[traza por etapa](reports/stage-audit.csv). OP18-088 tiene el
cuadrilátero mal anclado, y OP14-118 tiene dos regiones en la misma pila;
un clasificador aislado de cantidades no arreglaría esas dos geometrías.

Probé evitar, **sólo en replay local**, cualquier bajada del verificador
horizontal. [Resultado completo](reports/physical-replay.json):
16/25 exactas y 14 cantidades erróneas antes y después, cero diferencias
de cantidad final. En el caso 3→2, la razón pasó de «Bordes de la pila
revisados» a «Costes y bordes repetidos»: una etapa posterior volvió a
elegir 2. No es una mejora que activar. Ni esta regla ni el modelo
ordinal cambian el runtime de la rama.

`count_stage_audit.py`, `trace_count_transition.py` y
`physical_shadow_replay.py --help` reproducen las pruebas con las trazas
y caché de fase 2. El replay abre sólo desarrollo físico del manifiesto
histórico. Las regiones visuales del informe no tienen permiso de
entrenamiento; no se incorporaron al modelo ni se guardaron sus fotos en Git.
