# DeckLens fase 4 — ampliación del benchmark a 100 mazos

Fecha de búsqueda: 2026-12-15. Solo fuentes públicas. No se incluyen listas
de mazos QA, predicciones como referencia ni datos privados; los jugadores se
tratan por alias público cuando hace falta deduplicar.

## Conclusión

- Estado local verificado: 28 fotos con referencia = 27 mazos únicos;
  17 fotos / 16 mazos independientes y 11 fotos / 11 mazos curados.
- Para un titular honesto de **100 mazos con referencia independiente** faltan
  **84 mazos nuevos** (los curados quedan como regresión separada).
- Hay pool público suficiente **si el benchmark admite dos modalidades
  separadas**: foto física e imagen digital de torneo. No son equivalentes y
  sus métricas no deben mezclarse.
- Pool nuevo localizado: 123 mazos candidatos utilizables
  (120 imágenes digitales de torneo + 3 fotos físicas de eventos no cubiertos
  por esas imágenes), más 2 fotos físicas sin referencia exacta localizada.
  Ningún candidato nuevo está todavía ingerido: falta descargar, hashear,
  deduplicar y cruzar carta a carta contra una fuente independiente.
- En foto física verificable el pool nuevo es pequeño: 6 mazos distintos
  localizados, de los que 3 ya están en el pool digital del mismo
  jugador/evento (foto alterna, no mazo extra). Un objetivo de 100 **solo
  fotos físicas** no es alcanzable con lo localizado hoy; faltarían del orden
  de 78 mazos físicos nuevos además de los actuales independientes, cuya
  mezcla de modalidades habría que auditar antes de dar la cifra exacta.

## Asignación progresiva propuesta (100 = 70 dev + 30 test Dot)

| Tramo | Mazos nuevos | Acumulado independiente | Contenido |
|---|---:|---:|---|
| Actual congelado | — | 16 | Referencias independientes existentes |
| Dev A | 19 | 35 | Alicante Regional 16 (digital) + Atenas 1, Alicante EGB 1 y Filipinas 1 (físicas) |
| Dev B | 35 | 70 | Peoria 9 + Utrecht 7 + México 12 + Hiroshima 2 + Santiago 5 por estratos de puesto pre-registrados |
| Test Dot reservado | 30 | 100 | Kissimmee 16 + Montreal 16, excluyendo 2 jugadores que también aparecen en eventos dev |
| Reserva | 39 candidatos | — | Santiago restantes 27 + Múnich 10 + 2 excluidos por solape de jugador |

Detalle por evento, URLs, modalidad y huecos: `candidate-events.csv`.

Reglas de la reserva Dot: manifiesto y hashes congelados antes de ajustar;
sin tuning, sin inspeccionar errores por carta y una sola evaluación final.
Si se mira el detalle de fallos, ese conjunto pasa a dev y hay que reservar
otro test nuevo. Los 2 excluidos por solape de jugador no entran en el test
aunque sean del mismo evento.

## Qué cuenta como referencia exacta independiente

Un mazo solo suma al objetivo cuando cumple todo:

1. **Identidad separada**: `event_id + puesto + alias público normalizado`
   identifica el mazo; `player_group_id` agrupa alias/variantes del mismo
   jugador; `photo_id` es URL + índice de slide + SHA-256 del fichero
   descargado. Reposts y fotos alternas del mismo jugador/evento no suman.
2. **Split sin fuga**: ningún jugador, evento, foto ni repost aparece a la
   vez en dev y test. La foto alterna de un mazo va siempre a su mismo split.
3. **Referencia con procedencia distinta de la imagen de entrada**:
   organizador/Bandai, código de mazo Egman, OPTCG.GG, Limitless, ExBurst u
   otro registro público del mismo jugador/evento/puesto/líder. Si dos
   agregadores copian el mismo código de mazo, cuentan como una sola
   procedencia, no como dos verificaciones.
4. **Exactitud a nivel de código**: líder + 50 cartas, cantidades que suman
   50 y códigos de carta (nombre solo no basta cuando hay homónimos).
5. **Congelación previa**: la referencia se hashea antes de ejecutar
   DeckLens. Una predicción nunca se promueve a referencia; las discrepancias
   se resuelven desde las fuentes, no desde la salida del modelo.
6. **Modalidad etiquetada**: `physical_photo` o `digital_render`, con
   métricas separadas. El titular de 100 debe declarar la mezcla.

## Disponible / falta por fuente

- **Alicante (16 digital)**: carrusel Top 16 completo; cruce con Egman/
  OPTCG.GG y Top 4 oficial. Falta match por mazo y hashes. Hay 1 foto física
  alterna del Top 8 Enel.
- **Kissimmee (16) y Montreal (16)**: Top 16 digitales completos; reservados
  para Dot. Falta verificar alias del Top 16 de Montreal desde la fuente
  (el resumen de búsqueda trae OCR dudoso) y excluir solapes de jugador.
- **Peoria (9)**: Top 8 + 1 Top 16 en imagen; no se localizó el Top 16
  completo en imagen.
- **Utrecht (7)**: falta 1 mazo del Top 8 en las fuentes públicas localizadas.
- **México (12)**: el post dice Top 32 pero solo se localizaron 12 slides;
  campeón con foto física alterna del mismo mazo.
- **Santiago (32)**: dos carruseles del organizador cubren Top 32; el cruce
  independiente fuerte solo está localizado para el Top 4 oficial, el resto
  necesita segunda procedencia. Segundo puesto con foto física alterna.
- **Hiroshima (2)**: solo 1.º y 2.º en imagen; referencia JP a nivel de
  código pendiente de extracción desde BANDAI TCG+D/cobertura.
- **Múnich (10)**: listas compiladas porque las oficiales no se publicaron;
  no contar hasta encontrar procedencia independiente. Un jugador aparece en
  Regional y Treasure Cup: mismo grupo de split.
- **Físicas nuevas**: Atenas Top 8 (lista de torneo en OnePieceDB), Alicante
  EGB (lista digital en post separado; procedencia no organizadora) y
  Filipinas (listas publicadas en ExBurst; hay que enlazar la foto con el
  alias campeón antes de contar). Dos fotos físicas locales quedan fuera por
  no tener referencia exacta localizada.

## Siguiente paso operativo

Ingerir Dev A primero (19 mazos), publicar solo conteos y tasas de rechazo
por causa (sin listas), y congelar el manifiesto del test Dot antes de
cualquier ajuste que use Dev A/B. Si la tasa de rechazo supera el colchón de
39 candidatos de reserva, ampliar eventos antes de declarar el objetivo de
100 alcanzado.
