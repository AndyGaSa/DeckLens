# DeckLens V7 · lector de cantidades digitales

[Diagnóstico y esquemas](reports/DIGITAL-FORMAT-DIAGNOSIS.md) ·
[CNN sintética y experimento de abstención](cnn/README.md).

- `DECKLENS_DIGITAL_QUANTITY_V7=off` (por defecto): salida anterior.
- `=shadow`: añade evidencia a las filas, no modifica cantidades.
- `=candidate`: opción explícita **de laboratorio**, solo puede modificar la
  cantidad de una identificación única que tenga una píldora con prefijo
  explícito. No toca fotos, discos negros, códigos, total objetivo, líder
  ni exclusiones. Conserva la lectura anterior cuando se abstiene.

El diseño parte de los cuadriláteros existentes. Comprueba rejilla,
transforma una ventana pequeña con perspectiva y distingue dos familias
por forma, contraste, posición relativa y repetición. Para segmentación de
píldoras, las vecinas pueden determinar la ventana de búsqueda, nunca
la cantidad. Sigue siendo necesario encontrar color/fondo, prefijo y
glifo locales. Escoge por distancia y margen a plantillas de dígitos.
Soporta cifras explícitas además de 1–4 cuando la regla de la carta
lo permite. No corrige arte ni intenta adivinar cartas fuera de pantalla.

Experimentos de desarrollo: geometría sin rescate por vecinas,
segmentación gris en vez de color, plantillas normalizadas, OCR local
Tesseract y acuerdo entre ambos, y CNN sintética de cinco clases. La
CNN no pasó su propia calibración de fuentes/interfaces retenidas: queda
en abstención y no participa en el candidato. El OCR está solamente en la
comparación offline. Los discos son exploratorios y se mantienen en sombra.

Pruebas:

    python -m unittest discover -s tests -p '*v7.py'

`evaluate_development.py --help` separa inferencia y puntuación. Solo acepta
el manifiesto de desarrollo de 14 casos fijado en V6; no acepta un
manifiesto ciego. Los 34 originales usan el runner existente de V2 con
el catálogo ampliado de V6 y la misma base/flags en ambos brazos.
