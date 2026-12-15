# DeckLens: efecto del catálogo y del ajuste de impresión

**Conclusión.** Recuperar el arte añadió 6 códigos esperados antes ausentes y dejó 0 omisiones nuevas. El ajuste de impresión añadió 0 códigos y dejó 0 omisiones nuevas. En las 18 omisiones originales, B detectó **6/18** (**4** cantidades exactas); C, **6/18** (**4** exactas). A→B ganó dos listas exactas y perdió una: además de los dos códigos recuperados parcialmente, OP09-078 pasó de 4→2 y P-048 de 4→1. B→C solo corrigió OP10-067 de 1→2. Los dos mazos del test independiente no mejoraron.

**Control.** Se ejecutaron 34 mazos con 37 fotos públicas congeladas (incluye líderes auxiliares), las mismas referencias y el mismo motor 7112acc. A: 5.444 JPG. B: A + los 32 JPG exclusivos de Codex, todos con su SHA exacto. C: B + microimpresión y corroboración de arte para repeticiones. Se conservaron los cuatro JPG exclusivos de Dot, y los 92 compartidos con hash distinto no se sustituyeron. Los modelos sintéticos estuvieron apagados. No se rehízo el índice base: las 32 entradas se agregaron sobre sus vectores y cuantizador IVF congelados.

Cada celda: **listas exactas/total · errores por código (omisiones/códigos extra/cantidades)**.

| Subconjunto | A · 5.444 | B · 5.476 | C · 5.476 + impresión |
|---|---:|---:|---:|
| Total | 18/34 · 42 (18/2/22) | 19/34 · 40 (12/2/26) | 19/34 · 39 (12/2/25) |
| Desarrollo | 18/31 · 27 (13/1/13) | 19/31 · 25 (7/1/17) | 19/31 · 24 (7/1/16) |
| Validación | 0/1 · 5 (0/0/5) | 0/1 · 5 (0/0/5) | 0/1 · 5 (0/0/5) |
| Test independiente | 0/2 · 10 (5/1/4) | 0/2 · 10 (5/1/4) | 0/2 · 10 (5/1/4) |
| Digital | 5/7 · 6 (1/0/5) | 6/7 · 5 (0/0/5) | 6/7 · 5 (0/0/5) |
| Física | 13/27 · 36 (17/2/17) | 13/27 · 35 (12/2/21) | 13/27 · 34 (12/2/20) |

## Qué queda por resolver

En las **12 omisiones restantes**: ocho sin recorte candidato en la zona revisada; dos con recorte pero fuera del top 10 (OP16-106 y OP16-110); una suprimida por solapamiento (OP13-001); una sin ubicación confirmada (OP14-020). Priorizar generación de regiones, no el contador.

- **Catálogo confirmado:** Sugar, Otama, Sanji y Galdino de México tenían una variante identificada visualmente que faltaba y ahora está indexada; Galdino japonés comparte ilustración con la nueva variante inglesa, no necesariamente la edición. O-Robi ya tenía su arte exacto y no obtuvo propuesta en su zona. Para 13/18 no se pudo afirmar la clave de la edición exacta.
- **Etapas:** en regiones revisadas, hubo 3/16 propuestas en A y 8/16 en B. El código esperado subió de 0 a 5 casos en top 1 (también top 3/5/10); el CSV separa sin propuesta de propuesta sin coincidencia. El recorte base no aplica un umbral de confianza al ranking. No se atribuye un corte de color/confianza sin señal.
- **Geometría y selección:** OP13-001 obtuvo un ajuste geométrico en A, pero perdió por solapamiento frente a P-024 (13 frente a 15 correspondencias). La otra imagen pública de Clyde era una tabla de rondas con avatares, no una foto válida del líder; el escáner la confundió con OP11-062 fuera del banco congelado. No se confirma un fallo de selección en ese caso. Los recortes con brillo/ocultación siguen siendo hipótesis cuando no hay una etapa registrada.

## Hashes y datos reales

- **92/92 pares cruzados:** 21 ilustraciones distintas, 56 misma ilustración con cambios de render, sello o impresión, 15 prácticamente equivalentes y compatibles con recodificación. No se infiere el historial de compresión.
- **Muse:** ID canónico verificado, mismos 5476 nombres de JPG: 392 hashes iguales y 5084 distintos. De los 32 añadidos, 1 coincide con Oracle por SHA y 31 no. Coinciden 4/5 referencias regionales; difiere ST32-001_p1.png. El modelo base y los metadatos coinciden; los tres índices no. Diferente SHA no prueba arte distinto. La mejora controlada de B no mide el catálogo de producción de Oracle. Ver muse-canonical.csv.
- **Anotador local:** comprobado en Chromium sin peticiones de red. Guarda rectángulo normalizado, cantidad, orientación, funda, reflejo y solapamiento. El exportador exige permiso verificable por SHA, respeta retirada y balancea por clase sin cruzar familias, jugadores ni holdout. Cuatro regiones públicas revisadas (una por clase) sirven solo para comprobar el protocolo; **0 autorizadas para entrenar**.

CSV: abc-summary.csv, abc-effects.csv, abc-per-code.csv, original-18-omissions.csv, omissions-by-stage.csv y perceptual-review.csv. Locks, recuperación exacta y comandos están en este directorio y su README. Sin merge ni despliegue.
