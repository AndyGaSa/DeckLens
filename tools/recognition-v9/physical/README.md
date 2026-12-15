# V9 · Repeticiones físicas sin entrenamiento

[Alternancia de impresiones y borde vecino](PHYSICAL-MULTIBAND.md) ·
[Fragmentos SIFT por desplazamiento](../fragments/README.md) ·
[Proyección combinada en desarrollo](reports/combined-dev.json).

- **h04:** la vista SIFT estaba anclada en la copia de atrás. La segunda
  copia se verifica a la derecha con cuatro bandas de la **misma
  impresión**, bordes propios y desplazamiento alineado. El código con
  coste igual contiguo no satisface la prueba de arte. La rama derecha
  corrige una cantidad en 25 fotos de desarrollo, sin otros cambios.
- **h15:** tres tiras de otra impresión del mismo código se alinean en
  varias bandas debajo de la ilustración manga. No se asignan cuatro
  copias por defecto.
- **h23:** los dos primeros picos están respaldados. El tercero débil
  coincide con ambos extremos del borde de otra carta identificada y no
  tiene apoyo de impresión propia. Esa evidencia permite quitar la
  supuesta cuarta copia, no la ausencia de coincidencias por sí sola.
- **SIFT por desplazamiento:** agrupa correspondencias de las variantes
  conocidas y exige soporte realmente visible. En las mismas 25 fotos
  solo corrige una cantidad y no gana mazos exactos por sí solo; no
  participa en el combinado activo. Ninguno de los cinco casos exigió
  agregar dos pilas completamente separadas. No se activa una fusión
  espacial sin evidencia independiente.

Los tres algoritmos de activación opt-in son `DECKLENS_PHYSICAL_V9`,
`DECKLENS_ROLE_V9`, `DECKLENS_LOCAL_OMISSION_V9`. `shadow` guarda
propuestas y `candidate` las aplica solo en local. Opciones ausentes:
sin ninguna de estas operaciones. La rama de rol verifica un líder
visible en una detección concreta, no busca uno fuera de cuadro.
Lecturas incompatibles de una misma región se abstienen.
