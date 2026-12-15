# DeckLens Recognition V9 · relevo para Codex

[Base y resultados V8 congelados](https://github.com/AndyGaSa/DeckLens/blob/08ba1a7b037f2fb4165d3a505a95e3ceb0651f70/HANDOFF-CODEX.md).
V9 trabaja sobre el mismo banco, sin sumar mazos, infraestructuras ni
clasificadores. Las 44 reservas de V8 siguieron cerradas durante el desarrollo.
Después se autorizaron para una sola evaluación independiente.

**Fase 1:** [informe forense y paneles reproducibles](tools/recognition-v9/forensics/FORENSIC-AUDIT.md).
Cinco casos con un error, [recortes y evidencia visual](tools/recognition-v9/forensics/visual-review.md)
y [10 omisiones catalogadas](tools/recognition-v9/forensics/omission-ledger.csv).
Ocho replays de desarrollo reproducen exactamente V8. Los cinco paneles
locales presentan original, detecciones, correspondencias SIFT aceptadas y
rechazadas, y cantidades; en Git se publica el generador y los metadatos,
no las fotos, recortes ni trazas crudas. Las cinco omisiones de test se
cuentan pero no se atribuyen sin evidencia adicional ni se usan para ajustar.

**Fase 4 (en paralelo):** [proyección V8 ejecutada](tools/recognition-v9/digital/README.md).
`DECKLENS_DIGITAL_QUANTITY_V8=candidate` dio **40/53 reales** a través
del escáner, igual a la proyección congelada en 53/53, sin regresiones.
No crea líderes ni cartas. No activado por defecto.

**Fase 2:** [recuperación localizada](tools/recognition-v9/omission/README.md).
Recortes y búsqueda exacta local con varios preprocesados, reutilizando
los quads. En nueve fotos de desarrollo, h21 recupera dos copias y una
lista exacta; se conserva el veto de color y las exclusiones previas.
h07 queda sin verificación de identidad pese a localizar la zona.
En h26 se verifica la pose y el diseño de un líder visible confundido
con un evento de arte parecido. Ninguna regla usa publicaciones, códigos
de referencia esperados o totales para rellenar.

**Fase 3:** [conteo geométrico y variantes de impresión](tools/recognition-v9/physical/README.md).
La proyección combinada sobre 25 fotos de desarrollo pasó de **16 a
21 exactas**; siete correcciones por código, cero regresiones. h04,
h15 y h23 quedan exactos por evidencia de tiras o de borde vecino;
h21 por búsqueda local y h26 por verificar el líder visible.
El ensayo de fragmentos SIFT queda diagnóstico: por sí solo corrigió
una cantidad, sin ganar exactas. Ninguna activación por defecto.

**Preparación ARM64 para Muse, independiente de V9:** [instrucciones y
recuperación](https://github.com/AndyGaSa/DeckLens/blob/caaf7182d09b1a036f08bb87c148fda0474304a6/tools/digital-release/MUSE-INPUTS-HANDOFF.md).
Ejecuté el preparador de Codex sobre el manifiesto original de desarrollo
V6 y verifiqué los tres JPEG y el manifiesto de salida. Sin presuponer
almacenamiento compartido, probé también la descarga desde los originales
públicos: reproduce el directorio byte por byte y detiene cualquier
discrepancia de SHA-256. Solo código e instrucciones en GitHub. Ningún
escaneo ARM64 ni acceso a Oracle efectuado.

**Fase 5:** [53 escaneos reales y matriz final](tools/recognition-v9/validation/README.md).
Combinado **45/53 (84,9 %)**, frente a 40/53 con V8 digital ejecutable
y 39/53 de salida V8. Se cumplió la meta ambiciosa: **cero pérdidas de
listas exactas y cero regresiones por código**. Omisiones 10→8, extras
2→1, cantidades erróneas 19→15 frente al brazo digital. Cuatro de las
cinco fotos prioritarias quedan exactas; h07 sigue sin evidencia de arte
suficiente. Las cinco mejoras completas están en desarrollo. En esta fase
todavía no se habían abierto los 44 casos nuevos. El candidato permanece local y apagado
por defecto. Sin merge, despliegue, producción ni Oracle.

## Evaluación independiente posterior · no promover V9 combinado

[Comparativa de 44 y 53 por separado](tools/recognition-v9/independent/README.md)
y [diagnóstico de la regresión](tools/recognition-v9/independent/DIAGNOSIS.md).
Se congelaron el código, flags, dependencias, catálogo e índices
antes de abrir las entradas; se publicaron y verificaron los SHA256
de las 132 predicciones antes de consultar los registros.

**44 reservas: V8 base 15/44, V8 digital 15/44, V9 combinado 14/44.**
Fotos 13/42 → 12/42; ambas capturas 2/2 en todos los brazos. V9
recuperó una identidad y acercó otra cantidad, pero perdió una lista
exacta por un falso segundo ejemplar en add-041. Frente a V8 digital:
omisiones 28→27, extras 1→1, cantidades erróneas 32→34. Media/p95
8,64/16,43 s → 10,65/20,43 s, RSS pico de ~2,1 GiB en local x86.
Los 53 históricos conservan 39/53, 40/53 y 45/53, respectivamente;
no se mezclan las poblaciones ni se reajusta el candidato.

[Release separado desde main](https://github.com/AndyGaSa/DeckLens/blob/d71e5f55bc8c6df94ec82254da0efa2d0c9bc2bb/HANDOFF-CODEX.md):
90 pruebas, verificación por HTTP y rollback por mecanismo. Los flags
quedan apagados; el port no es equivalente al candidato de la prueba
ciega. No hacer merge ni desplegar. La reserva ya vista no es un test
nuevo para futuras versiones.
