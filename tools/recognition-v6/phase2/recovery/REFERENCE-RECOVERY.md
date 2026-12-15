# V6 · recuperación de las 92 claves faltantes

Se recorrieron los 92 registros de `verified-local-gaps.csv` sin modificar
el índice congelado. Resultado: **63 referencias equivalentes con imagen
descodificada y lista para el índice experimental; 29 no recuperadas**.
No equivalen a 63 ilustraciones únicas: algunas son ediciones del mismo
arte con un sello distinto. No se infiere idioma ni cobertura mundial.

| Ruta | Resultado |
|---|---|
| URL exacta del inventario OPTCG API | 0/92 imágenes válidas: 63 HTTP 404, 24 sin respuesta HTTP, 5 HTTP 200 no válidos como imagen de carta |
| Metadata OPTCG API + TCGCSV (grupo TCGplayer 17675) | 77 coincidencias exactas y únicas de código y título completo de edición; 15 abstenciones |
| CDN de imagen indicado por el producto | 48 imágenes válidas; 29 fallos de la ruta |
| Un reintento por ruta alternativa del mismo product ID | 15 de esos 29 recuperados |

La evidencia de equivalencia es un enlace de metadata: clave congelada →
título completo y código en OPTCG API → un solo producto con código y título
idénticos en TCGCSV → imagen ligada al mismo ID. El SHA del original verifica
los bytes descargados, no acredita que sean bytes de Bandai ni que
coincidan con un archivo histórico inaccesible. Se verifican dimensiones,
descodificación, colisiones de hash entre códigos y duplicados exactos
frente al índice congelado; se inspeccionó visualmente una muestra. No
sustituimos por similitud de nombre, por una versión de otro idioma o por
un sufijo supuesto. Los sellos de evento, versiones en línea/presenciales
y ediciones de colección no son intercambiables.

- P-138/P-142: imágenes con producto exacto de Live Action Edition Vol.2.
- P-114: esta recuperación no lo añade; existe una verificación TCG+ oficial
  separada. P-700 no se recuperó aquí.
- ST13-016_pr1 no se acepta: un comercio dice Illustration Box Vol.1 pero
  enlaza la imagen de 623071, que TCGplayer identifica como Vol.2 Textured.
- P-072_pr1: la edición recuperable en metadata añade Oda Stamped Signature;
  no se confirmó que sea la única impresión del título original resumido.
- Doce títulos regionales antiguos no distinguen Online de Offline.
  Un fallo de HTTP no demuestra que esa impresión no exista.

## Reproducción

Python con OpenCV (entorno habitual de DeckLens); usar los scripts adjuntos
en el mismo directorio. No guardar fotos, binarios ni textos privados en Git.

```sh
python retrieve.py /frozen/verified-local-gaps.csv /staging/first --jobs 3

# Guardar los JSON públicos como allSetCards.json, allSTCards.json,
# allPromos.json bajo /staging, usando https://optcgapi.com/api/{nombre}/
# Guardar https://tcgcsv.com/tcgplayer/68/17675/products como tcg-promos.json.
python retrieve_tcg.py /frozen/verified-local-gaps.csv /staging /staging/edition --jobs 2
python retry_tcg.py /staging/edition/attempts.jsonl /staging/follow
python ready.py /staging /frozen/v5.1-corrected /staging/final /frozen/verified-local-gaps.csv
python -m unittest -q test_retrieve_tcg
```

`final/index-ready.json` contiene rutas relativas a la raíz del staging,
más ambos SHA, producto, fuentes y títulos de edición. `final/attempts.csv`
conserva una fila por clave con todas las rutas y estados; `summary.json`
conserva el recibo de los metadatos de origen. El número de imágenes no
equivale a mejoras de reconocimiento: hace falta comparar por código y
coste de inferencia contra V5.1. No se han leído reservas ni usado Oracle.
