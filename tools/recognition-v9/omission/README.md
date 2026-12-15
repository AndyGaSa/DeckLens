# V9 · Omisiones localizadas (solo desarrollo y sombra)

El objetivo es encontrar caras ausentes a partir de huecos alineados, extremos apoyados por otra fila o contornos del tamaño de una carta cerca del mazo. El módulo recibe píxeles, geometría de lectura y catálogo; **nunca** recibe alias de caso, foto esperada, referencia de torneo, lista esperada, total objetivo ni etiquetas. No repite una detección de imagen completa. Explora como máximo 14 ventanas y 12 artes sugeridas por cada escala. Usa tres variantes locales (gris, CLAHE y CLAHE reescalado) para recuperar RootSIFT, ANN solo para preseleccionar artes, coincidencias exhaustivas exactas dentro de cada arte preseleccionado y ajuste geométrico robusto. Marca requisitos de soporte, extensión, margen, tamaño y solape. No se propone ninguna copia extra de un código ya leído.

La primera variante encontró un código retenido por color/exclusión. La versión conservadora final hereda la decisión de exclusión y exige líder único, coincidencia de color de mazo y rol de evento, escenario o personaje. Por diseño se abstiene si no hay líder, si el candidato sería un líder o si la geometría no autoriza una ranura. Esta regla no contiene ningún código especial. Las cantidades son hipótesis con el contador geométrico existente sobre una cara nueva; no se fuerza 50. El lector de dados solo se explora en la variante experimental débil con presencia de varios dados de base; no se cambia el contador real.

El test débil de pose/embedding es una ablation separada, no un fallback activado. Exige acuerdo y margen de la apariencia congelada sobre el recorte ajustado. Tener una fotografía localizada y un arte parecido no basta. La región con glare de h07 cae dentro de una ranura, pero no aporta una pose verificable; sus cuatro copias inscritas se indican por un dado, no por cuatro caras visibles. h26 no generó una ranura y el líder es deliberadamente fuera del alcance. La única recuperación observada es un código de dos copias en h21.

## Enganche

Copia el módulo a la raíz del experimento. Llama a apply_shadow después de copiar/limitar cantidades con el scan real y solo como diagnóstico (DECKLENS_LOCAL_OMISSION_V9=shadow). Los consumidores deben tratar localOmissionV9.proposals como hipótesis; no añadir al decklist ni al resultado de producción.

```python
from geometry import library as geometry_library
from omission_recovery_v9 import apply_shadow

result = apply_shadow(im, result, catalog, geometry_library, CARDS, copies)
```

Sin flag devuelve exactamente la salida original. Con flag añade un campo a una copia superficial; no cambia elementos, códigos ni cantidades en la salida real. Un wrapper puede publicar solo conteos de propuestas, no sus píxeles o coordenadas privadas.

## Reproducción del diagnóstico

Usa solo los nueve JPG de desarrollo aprobados (h03, h06, h07, h09, h15, h21, h23, h26, known-development-13). No usar ni abarcar nuevas reservas. Cada uno debe figurar en las entradas históricas/desarrollo locales con SHA exacto y una foto. V8 congelado ef17e8a, catálogo V6 ampliado 5.544, flags de V8 emparejados. El runner no acepta listas esperadas. La puntuación sucede en otro paso, después de que inferencia haya guardado su huella. Compara los diccionarios de la base contra el archivo de V8 en todos los casos y falla si cambia alguno. Los cuadros retenidos de la pasada inicial se pueden reutilizar; no se ejecuta un segundo escaneo global para evaluar el filtro de pertenencia o la variante débil.

```sh
python replay_local.py --case h07 --case h21 [...otros casos de desarrollo...] \
 --inputs "$V8_IMAGE_ONLY" --photos "$DEV_MEDIA" --repo "$PINNED_V8" --cache "$FROZEN_CACHE" \
 --lock "$FROZEN_LOCK" --out "$PRIVATE_INITIAL"
# En la repetición final, añade --reuse-scan "$PRIVATE_INITIAL".
# En la ablation débil, añade --reuse-scan "$PRIVATE_INITIAL" --weak.
python score_local.py --inference "$FINISHED_PRIVATE_PREDICTIONS" --truth "$DEV_LABELS" \
 --archived "$ORIGINAL_V8_OUTPUTS" --out "$SANITIZED_METRICS"
python -m unittest -v test_local_omission
```

Queda en sombra. Los controles de desarrollo no sustituyen una validación independiente. No adjuntar trazas privadas completas, originales ni recortes.

## Medición final en nueve fotos de desarrollo

| Variante | Exactas | Omisiones | Extras | Error absoluto | Regresiones por código |
|---|---:|---:|---:|---:|---:|
| Salida real congelada | 3 | 4 | 1 | 19 | — |
| Proyección SIFT sin conservar exclusiones (control negativo) | 3 | 3 | 2 | 18 | 1 |
| Pose débil y test de apariencia, exploratorio | 3 | 4 | 1 | 19 | 0 |
| SIFT local final, con veto de exclusión y colores | **4** | **3** | **1** | **17** | **0** |

En h21 se recuperó la cara ST25-004 con 30 correspondencias compatibles y dos copias estimadas, sin alterar la salida real. El falso positivo del primer pase era una promoción de un código ya excluido por el lector normal, no un fallo de recuperación de arte. En h07, la ventana ocupaba el 82% del rectángulo visual de revisión relativa al menor; no hubo pose local suficiente aun con CLAHE. En h21, la ablation débil tuvo una coincidencia correcta de apariencia pero puntuación 0,689 por debajo del umbral predefinido 0,74, y se abstuvo. En h26 (líder) y known-development-13 no se obtuvo un nuevo candidato. Los resultados son hito de desarrollo, no mejora independiente ni garantía para todo el banco.

El coste incremental medido del último replay local fue **2,43 s** de mediana, 4,64 s máximo y 694.436 KiB de RSS para el proceso de replay (sin un segundo escaneo global, no RSS combinado de producción). La latencia y la muestra hacen improcedente activar. Dejar apagado por defecto y no integrar como decisión de lista. La proyección evaluada se reproduciría en el CSV, no es el comportamiento live.

[Resumen final](reports/final/summary.json) · [Matriz anonimizada](reports/final/matrix.csv) · [Cambio hipotético](reports/final/hypothetical-changes.csv) · [Control sin veto](reports/initial/summary.json) · [Ablation de apariencia](reports/weak/summary.json).

## Reclasificación de un líder realmente visible

En un panel sin líder reconocido, un control separado revisa solo una
detección fuera de la fila, no un lugar vacío ni el mazo completo.
Un recorte de alta resolución aporta una pose SIFT con puntos repartidos;
se comprueba el rol en la **esquina impresa de poder** contra la carta
originalmente clasificada. Ambos necesitan solaparse en la misma región.
Se exige un único líder apoyado, colores compatibles y deja intacto todo
otro resultado. En h26 se verificaron 14 correspondencias únicas y
poder NCC 0,697 frente a 0,272 de la confusión de arte. La salida solo
se puede modificar con el flag local explícito y no genera líderes
fuera de cámara. El test completo del combinado figura en validación.
