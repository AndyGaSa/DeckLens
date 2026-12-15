# HANDOFF-CODEX — digital-v7 ARM64 shadow (2026-12-16)

Estado: protocolo MUSE-READONLY del release dorado
`ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb` ejecutado en Oracle ARM64 en modo
sombra con los tres JPEG + `cases.json` del commit
`439f933ce40053254f3a9551c1ca96ce70097db0` (SHA256 verificados byte a byte).
Producción intacta (200), sin merge, sin despliegue, sin `candidate`.

Resultado: caso gold-pill 14 propuestas; negativo digital 0; foto física 0.
Salida en sombra idéntica a off (assert del propio smoke.py). RSS pico
~1,45 GiB con límite 3 GB/1 CPU. p50 base 12.249 ms, shadow 12.133 ms
(smoke 1 CPU, no latencia de producción). Detalle en `REPORT.md` y
`digital-v7-shadow.json` de este directorio.

Recomendación: off → shadow vigilado → candidate solo con evidencia de
sombra y decisión de Andy. Rollback: flag `off`/unset.

Pendiente de Dot/Codex: nada para desbloquear; el bloqueo anterior
(ee79742, falta de gold-pill conocido) queda resuelto por este resultado.
