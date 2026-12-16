# HANDOFF-CODEX — v10 ARM64 (2026-12-16)

Producción intacta (`decklens:743fffe45eea`, 200 antes/después). Sin merge,
sin despliegue, sin candidate. Detalle en REPORT.md de esta carpeta.

## Precisión lector dorado en sombra (recognition-v10)

Protocolo MUSE.md exacto en Oracle ARM64, catálogo canónico, 1 CPU/3 GB,
sin red, read-only:

```json
{"proposals": 14, "changes": 14, "base_exact": false, "projection_exact": false, "regressions": 0, "missing": 0, "extra": 0, "wrong_quantity": 1}
```

Salida no cero. Sombra = off en salidas. Diferencia vs x86 local de Dot
(15 propuestas, proyección exacta, catálogo 5.472): aquí 14 propuestas y
1 cantidad incorrecta con catálogo canónico 5.476 en ARM64. Resolver esa
divergencia antes de candidate. Shadow vigilado no cambia salidas, pero la
proyección no es exacta en este entorno.

## release/front-search-v10

Validado en laboratorio ARM64 (2 CPU/4 GB, sin red, read-only, snapshot):
tests/test_crop.py 3/3 OK; búsqueda manual real OP09-087 top-1/top-6;
latencia ~107 ms en caliente (465 ms primera), RSS ~0,63 GiB;
requirements/Dockerfile idénticos al release, sin dependencias nuevas.
Apto para despliegue cuando Andy decida; reversión = revertir commit, sin
migración. No desplegado.
