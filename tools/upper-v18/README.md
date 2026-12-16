# V18 · Multiplicadores superiores y revisiones

[Captura de desarrollo](https://x.com/par2singular/status/2133106568329928782). Luffy.txt se transcribió para comparar las predicciones. La aplicación no utiliza las listas de esta carpeta para resolver escaneos.

Se reconstruye la cuadrícula a partir de al menos cinco cartas bien alineadas. Las propuestas necesitan insignias azules o evidencia visual. El índice complementario compara descriptores de 18 imágenes oficiales de Bandai sin modificar el volumen FAISS. sources.txt identifica los PNG por URL y SHA-256. Para regenerarlo desde la raíz con PYTHONPATH=. usar python tools/upper-v18/build.py /ruta/png. Las miniaturas ausentes del volumen se solicitan a Bandai.

Resultados de desarrollo en results.csv con python tools/upper-v18/check.py cache/posts/2133106568329928782-0.jpg. Cuatro tamaños de una misma captura. En una simulación con fuentes limitadas y detecciones reutilizadas, la variante de 600 px todavía perdió un 3. No equivale a cuatro mazos independientes.

## Orientación

Ejecutar python tools/upper-v18/orientation.py cache/posts /ruta/posts-v15. Selección de conveniencia con 11 ejemplos históricos, 20 imágenes de desarrollo y 3 recientes. 25/26 mesas horizontales y 6/8 digitales verticales. La regla de orientación sola tendría 31/34 aciertos sobre este conjunto. Hay dos mazos de una publicación y muchas fotos de una cuenta. Se conservan señales de geometría e insignias para decidir el formato.

## Torneos

Las ediciones del navegador que compartió el mazo se guardan en local durante la corrección. La revisión pública se envía al completar un líder y 50 cartas. Si falta el líder se reserva un borrador de la lectura original en el servidor, fuera de la galería. Las ediciones parciales quedan en el dispositivo. La lista publicada se consulta cada cinco segundos mientras el visor está activo. Se evitan cambios si hay una edición local o diálogo abierto. El modo Solo analizar no publica correcciones.

Buizley-manual.txt corresponde a [la segunda foto](https://x.com/buizley/status/2133098855126479260/photo/2). Revisión visual de OP01-016 (dos grupos de dos), EB04-007 (cuatro) y OP13-001 (líder). Se probó el flujo de corrección y recuperación del borrador con la respuesta de Oracle en SQLite local desechable. No se escribió esa revisión en producción.

Pruebas con python -m unittest discover -s tests y python tests/community_browser.py.
