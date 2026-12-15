# Evaluación ciega única

Se usa el mismo lote de 5 capturas sellado en V6, no un corte nuevo.
La versión, las opciones y el catálogo deben figurar en
`reports/freeze.json` antes de abrir cualquier archivo del lote. No se
permite ajustar este candidato con los resultados.

1. Lee del recibo público V6 las huellas selladas del manifiesto de
   imágenes y de las etiquetas. Prepara un directorio con las cinco
   imágenes exactas y manifiesto sólo de imágenes. No montes las etiquetas.
2. Ejecuta `tools/recognition-v6/phase3/scan_without_labels.py` **una vez por
   brazo** con `--input`, `--input-sha256`, `--images`, `--repo`,
   `--commit`, `--cache`, `--lock`, `--lock-sha256` y `--output` tal
   como fija la [política V6](../recognition-v6/phase3/SEALING.md). Usa dos
   CPU, las opciones congeladas, los commits limpios y la misma caché.
3. Calcula y registra ambos SHA de predicción antes de abrir etiquetas.
   Puntúa con `tools/recognition-v6/phase3/score_sealed.py` pasando
   exactamente las huellas fijadas y ambos brazos. Conserva los archivos
   crudos fuera de Git. Publica métricas/casos anónimos, no códigos ni
   listas del conjunto ciego.
4. Si el resultado no confirma la mejora, no recalibrar contra este
   conjunto. Queda agotado como reserva para este candidato.

## Resultado sellado

[Predicciones comprometidas antes de puntuar](reports/blind-prediction-commitments.json) ·
[Resumen](reports/blind-summary.json) · [Matriz anónima](reports/blind-matrix.csv).

| Medida en los cinco originales reservados | V6 | V7 |
|---|---:|---:|
| Listas exactas | 0/5 | **5/5** |
| Cantidades incorrectas | 70 | **0** |
| Error absoluto en copias | 176 | **0** |
| Omisiones, extras, errores de escaneo | 0 | 0 |

Los cinco responden al lector de multiplicador explícito en píldora,
único autorizado a escribir cantidades. Es evidencia independiente de
esa interfaz, **no** de otros estilos digitales ni fotos. Cada brazo se
ejecutó una vez, con las huellas comprometidas antes de puntuar, y no
se modificó el candidato después.
