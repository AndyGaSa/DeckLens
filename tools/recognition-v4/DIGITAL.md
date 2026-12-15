# V4: multiplicadores digitales, vía independiente

`DECKLENS_DIGITAL_MULTIPLIER_V4=off` es el valor predeterminado. `shadow` registra `digitalMultiplierV4` sin cambiar el mazo; `on` habilita ajustes experimentales únicamente para detecciones digitales ya reconocidas, válidas y únicas con cantidad previa 1. Para revertir, vuelve a `off`. No cambia identificaciones, no rescata cartas ausentes, no reutiliza el contador físico y no ajusta el total a 50.

Se requiere estructura homogénea con dos filas y tres columnas como mínimo. Se leen tres regiones pequeñas y acotadas cerca de la esquina inferior derecha, lejos del coste impreso. Se requiere fondo casi uniforme y contraste alto en el glifo; se comparan plantillas deterministas de OpenCV sin OCR remoto ni entrenamiento. Un dígito sin prefijo exige otros indicadores coherentes en el mismo sitio relativo. Si distintas regiones dan cantidades incompatibles, se abstiene. El valor `score` mide ajuste visual, no es una probabilidad calibrada.

Cobertura comprobada solo con fixtures de interfaz fabricados en memoria: x2/x3/x4, dígitos con corroboración, rechazo de dígito aislado, rechazo sin cuadrícula y controles off/shadow/on. Falta comparar en capturas reales de desarrollo; la esquina del multiplicador, fuentes, zoom, fondos y estilos fuera de estas hipótesis pueden causar abstenciones o falsos positivos. No se usó ningún holdout para diseñar parámetros.

    python -m unittest -v test_digital_multiplier_v4

This branch's top-level scanner enables only shadow observations; it cannot
commit either digital mode's experimental changes to live results. The
controlled replay also measures a separate circular-corner route after
visual review of the validation format. That route is generic, requires
consistent repeated badge positions, is excluded from all selection, and
has a dedicated synthetic fixture.
