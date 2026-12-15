# DeckLens · integración comunitaria local V6

Rama independiente desde `main` `743fffe`. Desactivada por defecto. No
montar en producción, no exponer por túnel, no cargar fotografías reales.

- [Pruebas, uso local y límites](docs/community-v6-local.md)
- [Aplicación ASGI de laboratorio](community_local.py)
- [Integración de escaneo y consentimiento HTTP](tests/test_community_local.py)
- [Formateador TXT de la interfaz](tests/community_local_txt.cjs)

Esta rama llama al decodificador y a `vision.analyze` reales de DeckLens
desde un proceso Uvicorn en loopback. No inicia los trabajadores ni
escribe métricas o registros de aprendizaje de la aplicación habitual.
El ensayo utiliza un único fixture ficticio, fijado por SHA.

Corrección de código y cantidad, TXT sin consentimiento ni creación de
base de datos; tickets por región de un solo uso, con caducidad y vinculados
a una identidad local. Se reenvía la imagen sólo al aceptar el recorte
expresamente; se verifica la huella y se rectifica el área exacta sin
conservar el original. Se probaron duplicados, conflictos, revisión,
borrado y exportación. La exportación QA no contiene píxeles ni autores;
el conjunto de entrenamiento quedó vacío por ser ficticio.

Chromium verificó el flujo de escaneo real, modificación de código y cantidad,
y descarga del TXT exacto. Sin consentimiento, el almacenamiento quedó vacío.
Las pruebas HTTP verificaron aparte los flujos con consentimiento y revisión.

[V6 de reconocimiento en su rama](https://github.com/AndyGaSa/DeckLens/tree/feature/recognition-v6).

[Resultado de las pruebas locales](tools/community-v6/reports/local-qa.json): 79 pruebas Python, más el formateador TXT en Node.
