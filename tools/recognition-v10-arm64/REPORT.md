# DeckLens v10 — precisión en sombra + front-search-v10 ARM64

Fecha: 2026-12-16 (Europe/Madrid). Producción intacta: `decklens:743fffe45eea`,
HTTP 200 (~0,02 s) antes y después de cada corrida. Sin merge, sin despliegue,
sin `candidate`.

## 1. Precisión del lector dorado en sombra (recognition-v10)

Protocolo exacto de `tools/recognition-v10/MUSE.md` sobre el protocolo
aislado MUSE-READONLY: release `ca267a55`, snapshot read-only del catálogo
canónico (nunca volumen vivo), imagen arm64 ya instalada
`decklens:743fffe45eea` (`--pull=never`), contenedor desechable sin red,
read-only, 1 CPU / 3 GB, pids 64, cap-drop ALL, timeout 180 s, montaje
`/check` solo con `check_shadow.py` + `gold_reference.py`, entrada
`python -B /check/check_shadow.py /release /qa`. Tres JPEG + `cases.json`
del commit `439f933` (hashes ya verificados byte a byte en la corrida
anterior). El script fija off y shadow, exige igualdad de salidas y puntúa
contra la transcripción manual de 17 códigos. No se activó candidate.

Resultado agregado (`v10-shadow.json`), salida no cero del script:

```json
{"proposals": 14, "changes": 14, "base_exact": false, "projection_exact": false, "regressions": 0, "missing": 0, "extra": 0, "wrong_quantity": 1}
```

- En Oracle ARM64 con el catálogo canónico: 14 propuestas (x86 local de Dot:
  15 con el catálogo anterior de 5.472), 0 regresiones, 0 omitidas, 0 extra,
  **1 cantidad incorrecta**: la proyección no es exacta en este entorno.
- La sombra no cambia ninguna salida (igualdad off/shadow exigida por el
  script, no abortó por eso).
- Un positivo de desarrollo no acredita generalización; esto tampoco
  acredita precisión independiente.

Recomendación: no avanzar a candidate con esta evidencia. La diferencia
14 vs 15 propuestas y la cantidad incorrecta entre x86/catálogo anterior y
ARM64/catálogo canónico debe resolverla Dot (¿índice, arquitectura o
catálogo?) antes de cualquier escalón. Shadow vigilado sigue siendo seguro
en comportamiento (no cambia salidas), pero la proyección no es exacta aquí.

## 2. Validación release/front-search-v10 en laboratorio ARM64

Rama desde main `743fffe`: solo búsqueda manual de una carta desde el editor,
ruta `/api/card-crop` (JPEG 210×294 → candidatos, confirmación manual).
`requirements.txt` y `Dockerfile` idénticos al release dorado: sin
dependencias nuevas, compatible con la imagen arm64 instalada y el índice
actual.

Contenedor aislado: sin red, read-only, **2 CPU / 4 GB**, pids 128,
cap-drop ALL, snapshot del catálogo read-only (copia hardlink lab con
`posts/` vacío; volumen vivo nunca montado), código de la rama montado
read-only.

- Tests de la rama: `tests/test_crop.py` **3/3 OK** en ARM64
  (bytes inválidos 422/413, solo candidatos, reranking conservador).
- Búsqueda manual real contra el índice canónico: recorte 210×294 de una
  carta del catálogo (`OP09-087`) → candidatos
  `["OP09-087", "OP16-091", "OP09-001", "OP17-023", "ST14-006", "OP12-008"]`,
  acierto top-1 y top-6.
- Latencia: primera llamada 464,7 ms (carga índice), siguientes
  107,8 / 106,2 ms. RSS pico 655.708 KiB (~0,63 GiB), muy por debajo de 4 GB.
- Producción 200 antes/después; contenedores de producción sin tocar.

Recomendación: front-search-v10 es compatible y ligero en ARM64; apto para
despliegue cuando Andy decida (reversión: revertir el commit completo, sin
migración, según su HANDOFF). No desplegado en esta validación.

## Artefactos

- Oracle: `~/decklens-lab/benchmarks/v10-2026-12-16/` (zips de ramas,
  check/, v10-shadow.json, front-v10.txt, cache-copy hardlink).
- Este directorio: JSON agregados sanitizados, informe y HANDOFF-CODEX.md.
  Sin ZIP, sin imágenes, sin rutas ni hashes por imagen.
