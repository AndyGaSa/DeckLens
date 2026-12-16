# V20 · Revisión de pilas físicas

Comparación local con 4ba75b7, el índice base y las 41 imágenes sincronizadas de V19. Se usaron dos fotos públicas de Torneos y X (Dusk y Buizley), 18 de development15 y las siete fotos clasificadas como físicas de los 11 ejemplos históricos. Las referencias incluyen listas revisadas manualmente. Es un banco de desarrollo, sin evaluación ciega.

| Muestra | Exactas V19 | Exactas V20 | Códigos erróneos V19 | Códigos erróneos V20 |
| --- | --- | --- | --- | --- |
| Originales | 18/27 | 19/27 | 24 | 16 |
| Subconjunto recomprimido a JPEG 75 | 1/8 | 1/8 | 22 | 16 |

Cada código ausente, sobrante o con cantidad distinta cuenta una vez. No hubo cambios de correcto a incorrecto. Se comparó la nueva revisión sobre salidas del escáner V19 con los mismos píxeles. En los cinco originales con cambios se volvió a ejecutar el escáner completo V20 y coincidieron todas las cantidades. Los JPEG son variantes de desarrollo seleccionadas por dificultad y controles, no ocho mazos nuevos. No extrapolar a tráfico real ni a otras arquitecturas.

Los resultados incluyen la huella SHA-256 de cada imagen y el tiempo incremental de la revisión en CPU local. No incluyen imágenes ni identificadores personales. Para repetir con archivos locales, preparar dos carpetas de JSON con un archivo por caso que contenga una lista de tres elementos (ruta local de imagen, diccionario de cantidades de referencia, salida de app.read_print de V19). La tercera carpeta opcional usa el mismo esquema con V20 para verificar los cambios de los originales.

```sh
PYTHONPATH=. python tools/photo-v20/benchmark.py originales jpeg75 salida_completa_v20
python -m unittest discover -s tests
```

La revisión conserva detecciones solapadas como excluidas reversibles, compara tres zonas impresas y exige varias pilas concordantes para usar franjas estrechas. Omite dados y capturas digitales. Los incrementos se descartan en bloque si desbordarían el mazo. Aún hay líderes ocultos, brillos y artes distintas dentro de la misma pila que no se resuelven.
