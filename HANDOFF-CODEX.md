# DeckLens Recognition V9 · relevo para Codex

[Base y resultados V8 congelados](https://github.com/AndyGaSa/DeckLens/blob/08ba1a7b037f2fb4165d3a505a95e3ceb0651f70/HANDOFF-CODEX.md).
V9 trabaja sobre el mismo banco, sin sumar mazos, infraestructuras ni
clasificadores. Las 44 nuevas reservas de V8 se mantienen cerradas.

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
suficiente. Las cinco mejoras completas están en desarrollo; el banco de
44 casos nuevos sigue cerrado. El candidato permanece local y apagado
por defecto. Sin merge, despliegue, producción ni Oracle.
