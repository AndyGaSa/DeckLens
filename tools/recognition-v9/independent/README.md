# V9 · Validación ciega de 44 mazos

**No promover V9 combinado.** En los 44 independientes bajó de **15/44**
a **14/44** exactos (34,1 % → 31,8 %); en fotos, de 13/42 a 12/42.
El **45/53** histórico no se reproduce fuera del banco sobre el que se
desarrolló. Se conserva el candidato sin ningún reajuste. Los tres brazos
completaron los 44 escaneos sin errores de ejecución.

[Freeze previo](https://github.com/AndyGaSa/DeckLens/blob/11a6b44c40d0b3c3e163adfb18a50b747cd71423/tools/recognition-v9/independent/freeze.json) ·
[Sello previo a abrir respuestas](https://github.com/AndyGaSa/DeckLens/blob/5cc97e48120af90b406efb409731351e276832f8/tools/recognition-v9/independent/prediction-seal.json) ·
[Método reproducible](METHOD.md).
Se guardaron 132 predicciones privadas, se verificó el sello remoto
byte por byte y **después** se abrieron los registros comprometidos V8.
Se puntuó la salida real del escáner, no una proyección.

## 44 independientes

| Subconjunto | Brazo | Exactas | Omisiones | Extras | Cantidad | Media (s) | p95 (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Total | V8 base | 15/44 | 28 | 1 | 32 | 8,90 | 15,62 |
| Total | V8 digital | 15/44 | 28 | 1 | 32 | 8,64 | 16,43 |
| Total | V9 combinado | 14/44 | 27 | 1 | 34 | 10,65 | 20,43 |
| Físicas | V8 base | 13/42 | 28 | 1 | 32 | 8,95 | 15,62 |
| Físicas | V8 digital | 13/42 | 28 | 1 | 32 | 8,83 | 16,43 |
| Físicas | V9 combinado | 12/42 | 27 | 1 | 34 | 10,97 | 20,43 |
| Digitales | V8 base | 2/2 | 0 | 0 | 0 | 7,84 | 8,81 |
| Digitales | V8 digital | 2/2 | 0 | 0 | 0 | 4,69 | 4,78 |
| Digitales | V9 combinado | 2/2 | 0 | 0 | 0 | 3,86 | 4,02 |

[Resumen JSON](independent44-summary.json) · [Matriz por mazo](independent44-matrix.csv) ·
[Regresiones por código](independent44-regressions.csv) ·
[Mejoras por código](independent44-improvements.csv).

V8 digital da las mismas listas que la base en los 44, incluidas las dos
capturas exactas. Esas dos son de la misma familia de pósteres y **no**
validan otras interfaces. Frente a V8 digital, V9 cambia solo tres
códigos en tres fotos: pierde la lista exacta `add-041` (OP13-099, 1→2
cuando el registro indica 1); acerca ST21-017 en `add-021` de 0 a 3
(registro 2) y OP11-106 en `add-022` de 1 a 3 (registro 4).
Ninguno de esos dos mazos llega a exacto. Los cambios dejan 27 en vez
de 28 omisiones, pero 34 en vez de 32 cantidades erróneas. El error
absoluto en copias baja 120→118 sin ganar exactas. Contar la misma
regresión contra los dos controles no equivale a dos regresiones.

## 53 históricos, no independientes

| Subconjunto | Brazo | Exactas | Omisiones | Extras | Cantidad | Media (s) | p95 (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| Total | V8 base | 39/53 | 10 | 2 | 25 | 7,93 | 15,11 |
| Total | V8 digital | 40/53 | 10 | 2 | 19 | 8,14 | 17,06 |
| Total | V9 combinado | 45/53 | 8 | 1 | 15 | 9,04 | 17,17 |
| Físicas | V8 base | 17/29 | 9 | 2 | 19 | 8,58 | 15,77 |
| Físicas | V8 digital | 17/29 | 9 | 2 | 19 | 8,89 | 17,30 |
| Físicas | V9 combinado | 22/29 | 7 | 1 | 15 | 10,75 | 17,57 |
| Digitales | V8 base | 22/24 | 1 | 0 | 6 | 7,15 | 10,54 |
| Digitales | V8 digital | 23/24 | 1 | 0 | 0 | 7,22 | 11,11 |
| Digitales | V9 combinado | 23/24 | 1 | 0 | 0 | 6,98 | 10,02 |

[Resumen JSON](history53-summary.json) · [Matriz](history53-matrix.csv) ·
[Regresiones](history53-regressions.csv) · [Mejoras](history53-improvements.csv).
Son las salidas ya registradas, no otro escaneo de los 53. Para separar
los medios en este banco se usa el modo de la base congelada. El candidato
sube de 39 a 45 exactas y no pierde ninguna lista ni empeora un código
en este conjunto. No se combinan ambos bancos en un porcentaje único.

## Recursos, diagnóstico y release

| Conjunto | V8 base (MiB) | V8 digital (MiB) | V9 combinado (MiB) |
|---|---:|---:|---:|
| 44 independientes | 2139 | 2145 | 2155 |
| 53 históricos | 2064 | 2064 | 2064 |

RSS máximo por proceso, índice incluido; media y p95 excluyen la carga
inicial del índice. En los 44, combinado consume alrededor de 2,1 GiB
de RSS y añade ~2 s de media y 4 s a p95 frente al digital. Mediciones
locales x86 de dos CPU por brazo, con concurrencia; no son una
certificación de latencia de producción. V8 base mantiene su auditoría
de póster en sombra; esa auditoría no escribe en `counts`.

[Clasificación post hoc](DIAGNOSIS.md). Los casos ya abiertos no deben
volver a utilizarse como prueba ciega; la auditoría no reajustó V9.

[Release desde main y rollback](https://github.com/AndyGaSa/DeckLens/blob/d71e5f55bc8c6df94ec82254da0efa2d0c9bc2bb/HANDOFF-CODEX.md):
flags independientes apagados por defecto, sin dependencia/catálogo
nuevo. 90 pruebas y smoke del endpoint real sobre cinco casos de
desarrollo, con paridad frente a main en off/sombra; **este port no es
el binario de la prueba ciega**. Ni merge, ni despliegue, ni Oracle.
