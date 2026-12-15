# Recognition V5.1 · auditoría aislada

No cambia producción. El banco consta de los mismos 34 casos y 37
imágenes de V4/V5. Los dos reservados no forman parte del manifiesto.
[Recibo de hashes](reports/preflight.json): ambos catálogos comparten
el mismo conjunto de fotos. Se regeneró el índice V5 corregido desde
las cuatro fuentes de [V5](../recognition-v5/reports/art-catalog-plan.json);
los archivos de catálogo e índice son idénticos al candidato anterior.

Verifica la base con `tools/recognition-v5/check_freeze.py`. Usa un
directorio de salida aislado y sigue los
[comandos de catálogo V5](../recognition-v5/README.md) para generar el índice
corregido. No utilices los reservados ni cambies flags de otras variantes.
