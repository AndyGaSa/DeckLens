# V21 · Líderes y pilas alineadas

Si falta el líder en una foto, el escáner compara puntos visuales contra un índice de 361 claves de impresión. Descarta candidatos ambiguos, de tamaño atípico o incompatibles con la mayoría de colores. Solo sustituye una carta individual solapada con evidencia mucho más fuerte y permite revisar el cambio. El índice específico se reconstruye con build.py y no sustituye al catálogo general que se actualiza diariamente.

El modo automático comprueba si hay tres franjas impresas repetidas en el mismo lado de tres códigos distintos antes de tratar una disposición recta como digital. Se conservan las preferencias explícitas y las cuadrículas con multiplicadores superiores.

## Pruebas y alcance

- Al repetir la revisión de líderes sobre las salidas locales de V20, los errores por código bajaron de 16 a 14 en 27 fotos de desarrollo. Las listas exactas siguieron en 19. En ocho JPEG recomprimidos se mantuvieron 16 errores y una lista exacta.
- El escáner completo confirmó la sustitución de P-024 por el líder OP13-001 en el caso 07 de V20. La lista sigue incompleta.
- Dos capturas digitales públicas, una réplica digital y la hoja de 17 cartas ST38 conservaron los códigos y cantidades esperados.
- Las cuatro fotos del chat solo se pudieron inspeccionar visualmente. El ensayo sintético usa cartas de catálogo y líderes japoneses. Comprueba el modo y el líder, sin validar cantidades ni reproducir las fotos originales.
- Chromium local comprobó un segundo análisis por enlace desde escritorio y la elección de imagen o enlace en móvil con una publicación simulada.

## Reproducción local

Desde la raíz, con el catálogo y el índice FAISS preparados, descargar en un directorio las cinco referencias de Bandai. El primer comando reconstruye el índice compacto. Para ejecutar las pruebas con el índice incluido, omitir la reconstrucción.

```sh
mkdir -p /tmp/leader-refs
for key in OP10-003_p2 OP14-001_p1 OP14-020 EB05-010 OP13-001_p2
do
  curl -fsSL "https://www.onepiece-cardgame.com/images/cardlist/card/$key.png" -o "/tmp/leader-refs/$key.png"
done
PYTHONPATH=. python tools/photo-v21/build.py /tmp/leader-refs
PYTHONPATH=. python tools/photo-v21/smoke.py /tmp/leader-refs
python -m unittest discover -s tests
PYTHONPATH=. DECKLENS_CATALOG_SYNC=0 DECKLENS_IDLE_WORKER=0 python tests/community_browser.py
```
