# Pilas reales: anotación local y separación

1. Reúne fotos propias o entregadas voluntariamente por quien tiene autoridad para cederlas. Documenta por separado permiso explícito para conservar la foto y entrenar un modelo local. Un enlace público o un permiso para publicar un mazo no permiten por sí solos entrenar. Nunca copies una imagen privada a la carpeta de trabajo antes de obtener consentimiento.
2. En un directorio con permisos privados, conserva una copia JPEG orientada y sin EXIF ni información personal. Abre `annotate_real.html` como archivo local en un navegador moderno. El archivo no solicita red. Carga ese JPEG, pulsa dos esquinas exteriores del grupo y cuenta físicamente bordes/costes. No etiquetes cuando no sea distinguible. Una corrección de lista ni una salida del detector sirven como verificación visual. Solapamiento es la proporción estimada de una copia posterior oculta por la copia delante; en fila regular basta con medir una copia representativa. Si las copias están separadas, marca 0 %. Usa identificadores opacos para jugador, fotografía y variantes; incluye reencuadres/fotos casi idénticas en la misma familia.
3. Guarda los JPEG con el nombre SHA-256 mostrado, las anotaciones JSONL y el registro de permisos en tu almacenamiento privado; nada de ello va a Git. El registro `consents.json` mapea ID de autorización a `{"scope":"decklens-local-training","sha256":"..." }`, con evidencia de permiso guardada fuera del dataset; la casilla de la interfaz no sustituye esa evidencia. Mantén un `withdrawals.json` local, inicialmente `[]`.
4. Genera un candidato:

       umask 077
       python tools/recognition-v2/real_labels.py --annotations /local/annotations.jsonl --media /local/jpeg --consents /local/consents.json --withdrawals /local/withdrawals.json --frozen-holdout /local/holdout.json --output /local/dataset-v1.json

`holdout.json` debe contener `player`, `photo`, `variant` y `bytes`, cada
uno una lista de IDs opacos equivalentes a los de anotación o, en `bytes`,
SHA-256 de los JPEG del test ya congelado. Une las listas con sus familias
y sus jugadores, no solo los hashes: el exportador excluye todo componente
transitivo que se solape con el holdout. Un bloqueo solo por SHA no detecta
recortes o recompresión; curar los grupos sigue siendo obligatorio.

El código balancea las cuatro clases por subconjunto y agrupa por jugador, familia de foto, variantes y huella exacta empleando componentes transitivos. Una clase vacía vacía su subconjunto; el CLI sale 2 si no hay cobertura de todos los subconjuntos. Los pseudónimos agrupadores y el permiso dependen de la curación, no de una inferencia automática. El test debe congelarse antes de entrenar; no añadas un nuevo lote a ese test ya evaluado. Guarda su manifiesto privado; compara componentes y relaciones nuevas (p. ej. fotografías casi idénticas no detectadas por SHA) antes de exportar una nueva versión. El mínimo deseable antes de comparar es 30 regiones por clase en test y 6 jugadores/familias independientes, sin contar variantes como casos independientes.

Retirada: bloquea por ID de permiso (o SHA/grupo si afecta a todas sus versiones), elimina JPEG y sus copias cuando ninguna autorización vigente los cubra, y reconstruye todos los manifiestos afectados. Retira derivados/modelos dependientes y vuelve a entrenar sin esa contribución; borrar la foto no borra lo aprendido por un modelo anterior. Mantén validación/test fuera del entrenamiento y no mezcles sintéticos.

Resultado inicial: cuatro regiones **visualmente verificadas** de dos fotos públicas del conjunto de desarrollo (1, 2, 3 y 4 copias, una región por cada cantidad). Son solo una prueba del protocolo de anotación, **0 ejemplos elegibles para entrenar**. No se usaron casos del holdout ni se generó o promocionó ningún modelo.
