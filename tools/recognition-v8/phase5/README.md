# V8 · Benchmark real ampliado: 105 mazos

[Recibo del banco](reports/intake-receipt.json) · [42 cruces japoneses
verificados](reports/japan-official-joins.json) · [cómo reproducir
esos cruces](japan/README.md).

- **53** casos anteriores no modificados. Los cinco ciegos de V7 cuentan
  solo como regresión histórica, no como prueba independiente de V8.
- **46** fotos adicionales con registro oficial independiente: 42
  originales de 22 grupos de torneo; 4 de Kioto ya curadas en V7 y no
  incluidas en los 53. Los registros dicen qué mazo se inscribió, no qué
  fracción de cada pila se ve. No son datos de entrenamiento.
- **6** gráficos digitales oficiales publicados, emparejados por evento,
  puesto y líder visible con registros estructurados: cuatro Alicante
  (desarrollo) y dos Burdeos. No son renders elaborados por DeckLens.
  Fuentes: [Alicante](https://d.bandai-tcg-plus.com/open/tournament/single/01M8V9RDZ1GMQ0NKSY3NEVB5EE)
  y [Burdeos](https://d.bandai-tcg-plus.com/open/tournament/single/01M7FV4SJVKXPNAJV4G1DD0K6G).
- **44 nuevas reservas no escaneadas:** 42 físicas y 2 digitales. El resto
  de la ampliación es desarrollo (4 y 4). Ninguna reserva se usó para
  elegir, entrenar o calcular las cifras de exactitud. Los dos digitales
  reservados comparten familia de diseño: no cubren todos los formatos.
- Una gráfica parcial publicada con cuatro cantidades ×4 rectangulares,
  cotejadas con un registro independiente de UKGE, queda fuera de 105:
  solo muestra 17 de las 51 cartas registradas.

Admisión: registro oficial y original emparejados por una persona; veto
por SHA/post conocido, multiconjunto exacto y dHash perceptual frente a
los 53 y a los nuevos. No se suponen etiquetas del escáner. Se aplicó la
agrupación transitiva por persona/alias declarado, publicación, variante,
foto y evento. Se excluyeron antes cuatro hashes de imágenes protegidas
en el prefiltrado japonés; ningún duplicado pasó el cruce final. El
anexo público contiene verificadores y huellas, no fotos ni listas.

## Evaluación: sin regresiones, por debajo del 80 %

[53 casos: métricas](reports/known-53.json) y
[matriz anónima](reports/known-53-matrix.csv). Ambos brazos usan el
catálogo de 5.544 referencias bloqueado en V6 y la misma geometría.
Se ejecutó el escáner real con V7 activo **solo en local** y V8 en sombra,
contrastando contra las salidas V7 previamente congeladas.

| Sobre las 53 listas | V7 | V8 salida real | V8 proyección de cantidades |
|---|---:|---:|---:|
| Exactas | 39 (73,6 %) | 39 (73,6 %) | **40 (75,5 %)** |
| Cantidades incorrectas | 25 | 25 | **19** |
| Omisiones | 10 | 10 | 10 |
| Códigos extra | 2 | 2 | 2 |
| Regresiones por código | — | 0 | 0 |

Hacían falta 43/53 exactas para superar el 80 %. La proyección arregló
las cinco cantidades de la captura digital de validación histórica
(ya existían todos los códigos); también leyó correctamente el 5 visible
de la captura de desarrollo cuyo líder no se ve. La comparación no
justifica promover nada: faltan más interfaces independientes y las
reservas nuevas no se abrieron.

[Anexo de desarrollo de 8 nuevos](reports/intake-development-8.json) y
[matriz](reports/intake-development-8-matrix.csv): los 4 pósteres de
Alicante ya eran exactos en base y quedan igual, con o sin la prueba de
panel; las 4 fotos de Kioto quedan 1/4 exactas (lista registrada).
[Control físico](reports/physical-probe.json): tres variantes de reglas
V4 sobre 25 fotos de desarrollo, 16/25 exactas y mismas salidas en todas.
No se activaron bordes ni fusión.

## Reproducción

1. Ejecuta `curate_intake.py --private-config … --out …` con los originales
   localmente: el JSON enlaza manifiestos por fuente, inventario
   histórico (SHA, persona/evento/variantes) y etiquetas privadas.
   La salida separa los manifiestos y referencias de desarrollo/reserva.
   Copia solo los archivos de la partición de desarrollo a su directorio
   aislado; **no montes las 44 reservas** en el contenedor de inferencia.
2. Congela imagen, repositorio limpio, catálogo e índice. El ejecutor
   `benchmark.py scan` acepta únicamente nombres, alias, partición y
   SHA-256 de las imágenes. Para el análisis V8 usa `ef17e8a` con
   `DECKLENS_STABLE_SPAN_RETRY_V51=1`,
   `DECKLENS_DIGITAL_QUANTITY_V7=candidate`,
   `DECKLENS_DIGITAL_QUANTITY_V8=shadow` y
   `DECKLENS_DIGITAL_PROMO_V8=shadow`.
   Las opciones son solo para la instancia local. Si hay lotes paralelos,
   `join` valida que cubren exactamente el manifiesto esperado.
3. Tras comprometer las predicciones, ejecuta `benchmark.py score`
   contra sus etiquetas privadas y exporta solo métricas y alias.
   Los 53 se reportan separados del desarrollo nuevo. El campo
   `quantity_projection` no es una salida del escáner para usuarios.

La medición fue x86-64, 2 CPU por proceso y pico ~2.064 MiB en los
53; los tiempos coexistieron con otros tamaños de lote, sin cota de
inferencia en ARM64. Pasaron 132 pruebas del escáner y pruebas adicionales
de admisión, comparación de modelos, cruces de registro y métricas.
