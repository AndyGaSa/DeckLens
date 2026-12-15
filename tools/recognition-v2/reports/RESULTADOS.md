# Resultado de 34 mazos congelados

Celdas: **listas exactas/total; errores por código (omisiones / códigos extra / cantidades)**. Un código sustituido cuenta como una omisión y un código adicional. Las filas por formato y por split se solapan.

| Conjunto | Baseline 743fffe | Impresión | Ligero sombra* | Fusión sombra* |
|---|---:|---:|---:|---:|
| Total | 18/34; 42 (18/2/22) | 18/34; 41 (18/2/21) | 5/34; 127 (18/2/107) | 6/34; 80 (18/2/60) |
| Desarrollo | 18/31; 27 (13/1/13) | 18/31; 26 (13/1/12) | 5/31; 108 (13/1/94) | 6/31; 62 (13/1/48) |
| Validación | 0/1; 5 (0/0/5) | 0/1; 5 (0/0/5) | 0/1; 5 (0/0/5) | 0/1; 5 (0/0/5) |
| Test independiente | 0/2; 10 (5/1/4) | 0/2; 10 (5/1/4) | 0/2; 14 (5/1/8) | 0/2; 13 (5/1/7) |
| Capturas digitales | 5/7; 6 (1/0/5) | 5/7; 6 (1/0/5) | 5/7; 6 (1/0/5) | 5/7; 6 (1/0/5) |
| Fotografías físicas | 13/27; 36 (17/2/17) | 13/27; 35 (17/2/16) | 0/27; 121 (17/2/102) | 1/27; 74 (17/2/55) |
| development/digital | 5/6; 1 (1/0/0) | 5/6; 1 (1/0/0) | 5/6; 1 (1/0/0) | 5/6; 1 (1/0/0) |
| development/photo | 13/25; 26 (12/1/13) | 13/25; 25 (12/1/12) | 0/25; 107 (12/1/94) | 1/25; 61 (12/1/48) |
| test/photo | 0/2; 10 (5/1/4) | 0/2; 10 (5/1/4) | 0/2; 14 (5/1/8) | 0/2; 13 (5/1/7) |
| validation/digital | 0/1; 5 (0/0/5) | 0/1; 5 (0/0/5) | 0/1; 5 (0/0/5) | 0/1; 5 (0/0/5) |

*Contrafactual calculado en el mismo análisis de impresión. En sombra no cambió ninguna salida real. Solo se permite una corrección de ±1 en grupos elegibles; no puede recuperar códigos omitidos. El CSV también incluye CNN en sombra.

## Calibración en fotos reales (proxy de grupo único)

| Modelo | N | Aceptadas/acertadas | ECE | Brier | ≥0,90 erróneas | Correcciones/regresiones |
|---|---:|---:|---:|---:|---:|---:|
| cnn | 378 | 321/187 | 0.296 | 0.712 | 57 | 5/66 |
| fusion | 378 | 256/159 | 0.221 | 0.658 | 38 | 5/44 |
| linear | 378 | 361/200 | 0.339 | 0.772 | 89 | 5/91 |

Los labels son cantidades totales del mazo; una pila separada puede quedar fuera de cuadro o sin detectar. No son calibración sobre regiones humanas ni permiten entrenar con predicciones.

## Recursos del análisis con trazas (Linux x86_64)

- Baseline: 232.6 s de pared, 373.2 s CPU (incluye procesos hijos), pico Python 2077 MiB RSS, pico de un hijo 2077 MiB.
- Impresión y modo sombra: 237.6 s de pared, 381.3 s CPU (incluye procesos hijos), pico Python 2077 MiB RSS, pico de un hijo 2077 MiB.
- Activos del índice: 676.5 MiB; fotos: 52.0 MiB. No equivale a latencia del servidor.

## Omisiones: primera revisión visual, no causalidad demostrada

| Causa principal asignada | Códigos |
|---|---:|
| arte alternativo ausente | 4 |
| ilustracion japonesa | 3 |
| parcialmente oculta | 2 |
| reflejo | 4 |
| separada | 0 |
| rotacion | 0 |
| clasificacion lider | 1 |
| seleccion foto | 1 |
| sin evidencia suficiente | 3 |

`seleccion_foto` es una hipótesis para el líder de ClydeTCG, no un fallo
demostrado del importador. `separada` y `rotacion` no tienen un caso aislado
confirmado aquí. En Sugar hay rotación de región y oclusión, pero se
clasificó por oclusión. Los recortes muestran también posibles factores
secundarios, y se mantuvo el plano de contexto cuando no hay localización.

La guía de auditoría vincula cuatro semillas de conteo reales verificadas
por foto y registro; no se ajustó ni se desplegó el modelo con ellas.

## Archivos

- [A/B, matrices y cambios por código](real-paired.json), [medidas por grupo](comparison.csv) y [calibración](calibration.json).
- [Inventario y hashes](catalog-inventory.json). El lock completo incluye el SHA-256 de cada JPG y se entrega en el paquete privado.
- No se publican fotos ni correcciones de usuarios. Las trazas, CSV detallados y paneles públicos de prueba se entregan aparte.
- Oracle: 29 omisiones, 4 códigos extra y 10 errores de cantidad comunicados por Andy; sin su lock y CSV no se pueden emparejar casos ni atribuir diferencias a la versión.
