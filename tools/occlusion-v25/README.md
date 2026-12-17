# DeckLens V25

## Banco europeo de desarrollo

El [ranking de Chinoize](https://x.com/Chinoize_/status/2133252800255512686) sirve para localizar cuentas. El puesto anual no es el resultado de cada torneo. A las [cuatro fotos anteriores](../../eu22.json) se añaden [15 publicaciones con registro de Limitless](../../eu25.json). Se cruzaron el jugador, el evento, la fecha, el resultado y la imagen del mazo. Para «top 16» se conserva el puesto específico de la clasificación. El índice de imagen empieza en cero. No se distribuyen fotos. Se conserva el SHA-256 del JPEG normalizado por sources.post. Una imagen diferente no se acepta aunque coincida el autor.

[Resultados por publicación](real.csv) de app.read_print en automático. Exacta significa mismo líder y mismas cantidades por código, sin extras. Los errores cuentan códigos, no copias. Son pruebas de desarrollo, sin estimación de rendimiento en usuarios nuevos. Se reutilizó el resultado en rutas sin cambios y se volvieron a escanear las capturas digitales y los mazos de ST13-003 afectados. Ninguna de las 13 fotos activó la búsqueda de instancias giradas.

| Entrada | Exactas V24 → V25 | Omitidos | Extras | Cantidades erróneas |
|---|---:|---:|---:|---:|
| Digital | 1 → 6 de 6 | 11 → 0 | 0 → 0 | 53 → 0 |
| Mesa | 1 → 2 de 13 | 18 → 8 | 3 → 3 | 20 → 19 |

Se excluyó [Toulouse](quarantine.json) tras comprobar que la imagen suma 49 y muestra dos Kuzan frente a tres en el registro. El lector devuelve lo visible. La discrepancia fue detectada durante el diagnóstico. Solo las fotos físicas pasan al flujo de evaluación de pilas. Las capturas son pruebas locales. No se ha entrenado una red neuronal.

Para repetir, en un entorno con catálogo e índice local, normalizar cada publicación con sources.post usando una carpeta temporal para sources.POSTS. Ejecutar desde la raíz con esa carpeta como argumento. El script comprueba la huella antes de leer. El acceso a X puede variar.

```sh
PYTHONPATH=. python tools/occlusion-v25/real.py /ruta/normalizadas
```

## Cruces y giros

Se conserva la reconstrucción anterior. Solo con abundante evidencia se reconsideran cartas descartadas por proximidad. Se requieren al menos 14 correspondencias geométricas, separación entre centros y superficie visible respecto a cada vecino. Se evitan reimpresiones superpuestas, excesos por código y reconstrucciones que superen 50. El líder sigue protegido.

Las escenas -3 a -1 son los tres diagnósticos V23, semillas 1171–1173. Las escenas 0–26 usan las [listas de GumGum](../eu-v22/candidates.json) en orden de archivo con semilla 2500 + índice, JPEG 65, reflejo, desenfoque y giros. Son 27 disposiciones generadas de 20 composiciones distintas. No son fotos originales ni test ciego. Se comparan ambas funciones de fusión con los mismos puntos. El CSV cuenta copias y el número de códigos cuyo error absoluto creció. Para reproducir con el índice local y la versión de referencia de GitHub:

```sh
tmp=$(mktemp -d)
git show 2531d93:instances.py > "$tmp/base25.py"
PYTHONPATH=".:$tmp" python tools/occlusion-v25/bench.py
```

[Medición de solapamientos](simulated.csv). Los tres diagnósticos V23 pasan de 1 a 3 exactos. En las 27 escenas de GumGum se pasa de 8 a 19 exactas, de 57 a 35 copias omitidas y se mantienen 5 extras. Ningún código aumenta su error absoluto. Si se toma únicamente la primera aparición de cada composición, se pasa de 7 a 12 exactas en 20 escenas. La escena 0 concentra 25 omisiones y 4 extras. El filtro de proximidad no resuelve los casos donde falla el reconocimiento inicial. En esta ejecución las cantidades de referencia antes de la modificación coinciden con la salida final de V24 en las 30 escenas.
