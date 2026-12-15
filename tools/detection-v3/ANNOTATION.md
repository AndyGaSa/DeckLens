# Anotación de detección V3 (sin conexión)

1. Pide permiso explícito para conservar la foto y para entrenar localmente; una foto pública o compartir una lista no lo concede. No descargues ni copies una imagen privada antes. Conserva una versión JPEG orientada sin EXIF ni información personal. Trabaja siempre fuera del repositorio y con `umask 077`.
2. Abre `annotate.html` como archivo local en un navegador moderno, carga el JPEG y guarda la copia con el SHA mostrado como nombre. Marca las 4 esquinas **de cada carta física**, no del conjunto de la pila, en orden horario desde arriba a la izquierda. Registra rol, pila/individual y visibilidad. Cuando una esquina no es visible, marca el polígono como verificado solo si hay evidencia suficiente para colocarla; de lo contrario, conserva el borrador sin verificar para revisión. No marques una imagen completa si faltan cartas anotables. DON/premio/líder se marcan para evaluar el filtrado posterior; no equivalen a mazo principal. Cantidad visible y código son opcionales, nunca inferidos de la predicción. Descarga un JSONL por foto completada y combínalos. No publiques los JSONL ni las fotos.
3. Usa etiquetas opacas de jugador, foto y variantes. Reencuadres/fotos casi idénticas comparten familia; congela el test antes de entrenar. El exportador rechaza cualquier grupo presente en más de un subconjunto.
4. Custodia la prueba de consentimiento por separado. El registro privado `consents.json` mapea referencia a `{"scope":"decklens-v3-local-training","sha256":"..." }`. La casilla de la interfaz no autoriza por sí sola. El registro privado `withdrawals.json` es una lista de referencias, SHA o grupos bloqueados. Para exportar:

       python tools/detection-v3/export_labels.py --input /private/docs.jsonl --consents /private/consents.json --withdrawals /private/withdrawals.json --media /private/jpeg --output /private/export-v1

Con `--copy-images` también crea `images/{train,val,test}`; déjalo desactivado si no hace falta duplicar material. El exportador ignora fotos incompletas, no consentidas, no reales, retiradas o con alguna región no verificable. Evita usar material incompleto como fondo negativo. Las salidas COCO guardan un solo objeto «card» y sus atributos; OBB usa clase 0 y cuatro puntos normalizados, sin reducir la perspectiva manual a rectángulo. Algunos entrenadores convierten esos puntos en un rectángulo rotado; para métricas de perspectiva usa los polígonos COCO originales. La ausencia de etiquetas se indica con 0; no es un resultado de entrenamiento.

## Aportaciones voluntarias de recortes: diseño, no desplegado

- Opt-in separado de correcciones globales. Primero vista previa del recorte, sin la foto completa, luego autorización afirmativa para conservar y entrenar localmente. Rechaza fondos con personas/identificadores y elimina EXIF reexportando. Sin permiso, solo corrección de sesión/global según reglas existentes, sin conservar pixels para entrenar.
- Crea ID de aportación aleatorio y comprobante de retirada no asociable públicamente. Guarda hash de bytes, grupo opaco de origen/variantes y permisos en registro privado; el recorte va a un directorio distinto sin acceso público. No publiques enlaces ni nombres. El permiso de un recorte no cubre foto completa, fotos hermanas ni usos posteriores. Limita la retención del recorte a 90 días sin nueva autorización; conserva solo referencias opacas necesarias para auditar/bloquear reingestas.
- No derives etiquetas de predicciones. Separa correcciones de código, cantidad y copias separadas. Un verificador humano confirma pixeles/evidencia; contradicciones o registros duplicados se quedan fuera hasta conciliación. Lotes y modelos llevan manifiesto de huellas, versiones y conjunto de test externo al entrenamiento.
- La retirada bloquea la referencia y elimina recortes y copias, restaura un modelo independiente si hay un candidato afectado, reconstruye manifiestos y reentrena desde una versión anterior no contaminada. Incluye exportaciones, cachés y caducidad de copias de seguridad; registra la retirada sin conservar el recorte. Una foto vista en un enlace público no tiene excepción.

Para comenzar desde detecciones (también sin conexión), crea un JSON de
propuestas ligado al SHA y cárgalo en el anotador:

```sh
python tools/detection-v3/annotation_proposals.py --trace /private/B.json \
  --photo /private/posts/ID-0.jpg --case ID/0/main > /private/propuestas.json
```

Dibuja cuatro esquinas o pulsa **Ajustar región** y arrastra cada esquina.
Toda propuesta importada empieza sin verificar; editar una región elimina
la marca de verificación del formulario. No conserva código ni cantidad
propuestos por el detector.

### Prototipo local de contribución

`crop_vault.py` no escucha red ni lo llama la app. Test de referencia de
vistos/retiradas: `test_crop_vault.py`. Para una aportación real, muestra solo
el recorte y guarda una autorización afirmativa para los bytes presentados
en un registro privado. Con `--vault /private/crops store --crop ... --permission ...`
se exige `cropped_and_previewed=true` y un objeto `storage` con `scope=store_crop`,
`affirmative=true`, `accepted_sha256`, `ref`, `issued_at` y `expires_at` ISO UTC.
Normaliza a JPEG sin EXIF, rechaza duplicados y limita a 90 días. La función
`may_train` exige un segundo permiso `train_from_crop` para el SHA sanitizado,
más etiqueta humana y grupos opacos, y rechazo del holdout. Su salida no
equivale a alta en un dataset; hay que aislar jugadores/familias mediante el
exportador y mantener el test reservado. `purge --withdrawals ...` solo
muestra qué caducó/se retiró; `--apply` elimina bytes y metadatos locales.
No retiene a escondidas ni limpia derivados externos: aplicar el flujo de
retirada anterior antes de reentrenar. Meta inicial: 500 pilas confirmadas
por una persona con permiso; saldo actual para entrenar: 0.
