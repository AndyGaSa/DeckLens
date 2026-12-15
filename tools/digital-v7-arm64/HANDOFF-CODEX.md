# HANDOFF-CODEX — digital-v7 ARM64 (MUSE-READONLY ca267a55)

Fecha: 2026-12-16. Producción intacta, sin merge, sin despliegue.

## Resultado
Smoke shadow NO ejecutado por bloqueo exacto: falta imagen gold-pill pública
de desarrollo conocida en Oracle. Las 6 digitales conocidas son 4 círculo
oscuro, 1 plana, 1 círculo rojo, 0 gold-pill. Manifest golden 14 casos no
está en repo ni Oracle. No se inventó selección entre 88 fotos sin referencia.
Candidate nunca ejecutado en Oracle. Detalle: REPORT.md en esta carpeta.

Verificado read-only: release ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb,
main 743fffe45eea95a78176c25b9c96233667c23ff0, diff solo hook vision.py +
digital_quantity_v7.py + test + tools; requirements/Dockerfile idénticos.
Imagen decklens:743fffe45eea arm64 pull=never viable. Snapshot catálogo
5.476 JPG, copia lab hardlinks rotos, hashes assets coincidentes, volumen
vivo nunca montado. Producción 200 ~0,02 s, 2 CPU/4 GB, ~0,1 % CPU reposo.
Sin p50/p95/RSS ARM64 que reportar: no se ejecutó smoke.

Compatibilidad (inspección): flag DECKLENS_DIGITAL_QUANTITY_V7 off/shadow/
candidate, solo mode=digital, fotos bypass. Shadow añade digitalQuantityV7
sin tocar cantidades; frontend ignora campos nuevos; sin dependencias nuevas.

## Recomendación de despliegue
NO desplegar todavía. Gate pendiente: aportar manifest 3 casos conocidos
(gold-pill + negativo + foto) y ejecutar una sola vez el comando exacto
MUSE-READONLY (network none, read-only, 1 CPU/3 GB, snapshot RO, shadow).
Si pasa: despliegue por fases flag off -> shadow en producción vigilando
latencia/errores -> candidate solo tras evidencia shadow + decisión Andy.
Nunca candidate directo.

## Rollback
Flag a off/unset y reinicio contenedor: lector ni se importa, salida original.
Sin migración, sin cambios catálogo/frontend. Rollback imagen: decklens:rollback
del redeploy webhook si hiciera falta. Contenedor QA desechable: borrar y listo.
