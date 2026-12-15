# V7 · diagnóstico digital de desarrollo

El modo digital ya acierta **12/12**. En las **11 capturas de Deckvine**,
el escáner identifica todos los códigos y no añade ninguno, pero deja
**todas las cantidades en 1**. Hay 153 cantidades incorrectas: 105 son 4→1,
25 son 2→1, 22 son 3→1 y una es 5→1. Son rejillas de seis columnas, la última
fila puede estar incompleta y el líder es una tarjeta destacada aparte.
El multiplicador es texto oscuro `×N` sobre una píldora amarilla, dentro
de la esquina superior derecha. El código se imprime debajo de cada carta.

La ruta base, con solo el retry geométrico V5.1 activo, busca una insignia
roja grande en el centro o una forma circular oscura en la esquina. La
píldora clara con glifos oscuros no se caracteriza con esos lectores; una
lectura vacía conserva 1. Es un problema de **lectura de cantidad**, no un
fallo de decidir modo, ni una justificación para rehacer detección u OCR
de códigos. El generador de esquemas no cambia la aplicación.

**La captura móvil TCG+ es otro formato.** Rejilla clara de cinco columnas,
con dígitos blancos sobre discos negros que cruzan el vértice superior
derecho. El 5 de la carta que admite más de cuatro copias se distingue:
la base leyó 3. Las plantillas base de dígitos se limitan a 1–4, por lo que
5 no es una salida representable de esa ruta. Hay 17 códigos principales
visibles; los 17 se identificaron. El líder registrado no aparece como
carta: solo se ve el encabezado «Leader 1» junto a controles del sitio.
No es un fallo dentro de lo que se ve, aunque el mazo registrado quede
incompleto. No inferir el código del líder ni completar el total.

| Medida en desarrollo digital | Resultado |
|---|---:|
| Capturas ya clasificadas digital | 12/12 |
| Exactas, tanto visibles como registradas | 0/12 |
| Errores de cantidad (código encontrado) | 154 |
| Omisiones visibles / registradas | 0 / 1 |
| Códigos extra | 0 |
| Error absoluto de cantidad visible / registrado | 390 / 391 |

[Esquema abstracto sin cartas](digital-formats-schematic.svg) ·
[matriz por alias](digital-development-formats.csv) ·
[recibo de comparación](digital-development-summary.json).
Solo se inspeccionaron las entradas indicadas en el manifiesto público de
desarrollo, nunca las cinco nuevas ni las dos históricas reservadas. No se
publican fotos, recortes, listas, jugadores ni URLs de origen. Una revisión
al alza de más de cuatro copias requiere el dígito realmente visible y una
excepción permitida para ese código; una lectura débil debe abstenerse.
