# DeckLens · reconocimiento v2 · relevo para Codex / Muse

**Rama:** `feature/recognition-v2`, creada desde `main` en `743fffe`.
**No se ha hecho merge ni despliegue.** Los experimentos están apagados por
defecto y no consumen APIs de pago. No subir fotos, bases de datos ni
descriptores privados a Git.

## Trabajo y evidencia

- **Banco reproducible.** `tools/launch-qa/` conserva los **147 enlaces**
  originales y el primer informe público de Muse. El resumen de sus dos tandas
  está en `tools/recognition-v2/reports/muse-historical-summary.json`. El
  retest de 37 no reemplaza al informe inicial. De `qa/overlap-counting` se
  conserva su procedencia; no se activa la heurística antigua por defecto.
  `bench.py` congela hashes de fotos, catálogo, arte, índices y pesos
  opcionales; genera comparación, trazas reales, coordenadas, señales de
  borde/coste, confusión y CPU/RAM/disco. No adivina una posición para una
  carta ausente. Foto, jugador, variantes y duplicados no deben cruzar splits.
- **Real, 34/34 sin reiniciar.** `743fffe` frente a impresión:
  **18/34 → 18/34 exactos**, **42 → 41 errores**. Se corrigió OP10-067
  (1→2) en Luka; Pudding sigue en 3/4. Las **18 omisiones y 2 códigos
  extra no cambiaron**, ni empeoró ninguna lista al activar impresión.
  Desarrollo 18/31; validación 0/1; test independiente 0/2.
  Las 17 referencias históricas dieron **8/17 → 8/17, 18→17 errores**;
  las 11 originales **8/11** y Nami **2/3**, sin cambio. No se reprodujo
  el 11/17 ni el 11/11 de Codex: fue otro caché. Los
  [resultados y matrices](tools/recognition-v2/reports/RESULTADOS.md)
  separan digital/físico, tiempo, RAM y disco.
- **Sombra, no desplegar.** Sobre los mismos 34 resultados, si se usara
  el ligero elegible se obtendrían **127 errores**; con fusión, **80**,
  frente a 41. En 378 grupos elegibles con referencia, el ligero aceptó
  361 y acertó 200 de los aceptados (ECE 0,339). La fusión aceptó 256
  y acertó 159 (ECE 0,221). A ≥0,90 hubo 89 y 38 propuestas erróneas
  respectivamente. Los recuentos de grupo único son un proxy: la
  referencia es por mazo y puede haber una copia separada no detectada.
- **Errores y candidatos.** Los seis diagnósticos están en
  `tools/recognition-v2/RECOGNITION-AUDIT.md`. Quedan casos de evento
  con poco contraste, arte localizado, vidrio/reflejo, premio, pila estrecha
  y cartas separadas. `DECKLENS_MICROPRINT_REPEAT=1` requiere bordes y
  franjas correlacionadas; `DECKLENS_ALT_PRINT_REPEAT=1` contrasta una
  tira visible con otros artes locales del *mismo código detectado*;
  `DECKLENS_SEPARATE_REGIONS=1` explora una segunda geometría disjunta.
  Los tres están apagados; no contienen nombres de jugadores ni listas.
  Una auditoría focal de la foto de Luka corrobora Señor Pink y Pudding sobre
  coordenadas reales, pero esto no garantiza recuperarlos en una lectura
  íntegra con otras coordenadas. El segundo candidato geométrico no dio
  mejora en el diagnóstico de 17 fotos sin plantillas regionales.
- **Sintético.** Renderizados 20.000 ejemplos sin guardar las imágenes: 16k
  entrenamiento, 2k validación, 2k test por códigos/impresiones disjuntos.
  Precisión en el test sintético: sonda actual **38,10 %**, ligero **77,15 %**
  bruto (**71,80 %** con abstención y retorno al anterior), CNN **65,05 %**
  bruto (**48,40 %** con retorno), fusión **63,65 %** con retorno
  (**68,5 %** de cobertura; **551 mejoras y 40 regresiones**). Entreno y
  evaluación: **154,56 s**, **162,32 s de CPU**, **129,6 MiB de RSS**,
  pesos **12.179 bytes**, 0 imágenes sintéticas persistidas. ONNX ligero
  **3.152 B**, CNN **4.616 B**, paridad máxima **1,23×10⁻⁶** en OpenCV CPU
  **x86**, no ARM. El modelo se equivoca con confianza alta en un caso real:
  **no activar para usuarios**. Matrices, métricas y exportador en
  `tools/recognition-v2/`.
- **Cobertura.** Se indexaron **5.444/5.568 impresiones** y **2.970/2.979
  códigos** del catálogo local, más cinco plantillas japonesas identificadas
  por hash. Hay **124** entradas sin fichero tras la descarga y validación,
  entre ellas EB05-034_p1, ST21-003_p3, OP18-093_p1 y OP13-043_p1_jp.
  El README de Codex registra 5.472 archivos, 28 más en total, pero no
  tenemos su lock: no se conoce qué 28 netas difieren. La procedencia
  lingüística de la mayoría de los JPG no está verificada. El
  [inventario](tools/recognition-v2/reports/catalog-inventory.json)
  lista assets, ausencias y hashes. Comparar ambos locks con
  `python tools/recognition-v2/compare_locks.py frozen-local.json frozen-muse.json`.
- **Comunidad.** Correcciones con consentimiento y ticket; código,
  cantidad y grupos separados se distinguen en el registro local. Se
  deduplican fotos parecidas, se retiran etiquetas contradictorias y se
  excluyen códigos/autores/fotos de validación del entrenamiento. El lote
  opcional versiona datos y modelos con una puerta de mejora sin regresión;
  conserva rollback. La eliminación de aportaciones purga modelos derivados.
  No se usan lecturas automáticas como verdad. `COMMUNITY.md` documenta
  `evaluate`, `promote`, `rollback` y los dos flags; ambos apagados.

## Repetir en Oracle sin tocar producción

En una carpeta nueva, con Python 3.12 y las dependencias de DeckLens
(incl. Git; Tesseract si se usa), y **un solo proceso de QA**:

```sh
git clone --branch feature/recognition-v2 https://github.com/AndyGaSa/DeckLens.git decklens-v2-qa
cd decklens-v2-qa
RUN="$(mktemp -d)"
git worktree add --detach "$RUN/base" 743fffe
git worktree add --detach "$RUN/candidate" HEAD
python3.12 -m venv "$RUN/venv"
PY="$RUN/venv/bin/python"
"$PY" -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=2
"$PY" -m unittest discover tests
"$PY" -m unittest discover -s tools/recognition-v2 -p 'test_*.py'
"$PY" -c 'import json,sys; print(json.dumps(sum([json.load(open(p)) for p in sys.argv[1:]],[])))' \
  tools/recognition-v2/bench-public-development.json \
  tools/recognition-v2/bench-extra-test.json \
  tools/recognition-v2/bench-extra-zagreb.json > "$RUN/manifest.json"

# Asigna el caché del índice ya preparado y una carpeta de fotos PUBLICAS.
ORACLE_CACHE=/ruta/al/cache
PUBLIC_PHOTOS=/ruta/a/fotos-qa-publicas
# Si no tienes las originales, intentar recuperarlas de X sin iniciar sesión:
# PUBLIC_PHOTOS="$RUN/public-photos"
# "$PY" tools/recognition-v2/fetch_public_photos.py --manifest "$RUN/manifest.json" --out "$PUBLIC_PHOTOS"
"$PY" tools/recognition-v2/snapshot_public_qa.py --source "$ORACLE_CACHE" \
  --photos "$PUBLIC_PHOTOS" --manifest "$RUN/manifest.json" --out "$RUN/assets"
"$PY" tools/recognition-v2/bench.py freeze --manifest "$RUN/manifest.json" \
  --cache "$RUN/assets" --photos "$RUN/assets/posts" --lock "$RUN/frozen.json"
"$PY" tools/recognition-v2/bench.py compare --baseline "$RUN/base" \
  --candidate "$RUN/candidate" --manifest "$RUN/manifest.json" \
  --cache "$RUN/assets" --photos "$RUN/assets/posts" --lock "$RUN/frozen.json" \
  --out "$RUN/paired" --trace --candidate-setting DECKLENS_MICROPRINT_REPEAT=1 \
  --candidate-setting DECKLENS_ALT_PRINT_REPEAT=1
```

Si faltan fotos, recuperarlas desde los enlaces públicos *antes* del
`freeze`, o usar `--allow-missing` y declarar el denominador real. Para medir
rendimiento puro repite sin `--trace`. No uses las métricas de trazas como
latencia de la web. El paquete de pesos sintéticos puede usarse con
`DECKLENS_COUNT_V2=shadow`; conserva `rollout=False`. El protocolo completo,
incluido el cálculo de matrices y la comprobación ARM, está en
[el README de QA](tools/recognition-v2/BENCHMARK.md).

## Criterio para continuar

Prioridad: las **18 omisiones** locales y las **29** comunicadas por Muse
(no son necesariamente los mismos casos). Pedir el lock y CSV de Oracle,
resolver primero las impresiones ausentes verificadas y reprobar en un
snapshot nuevo, nunca sobre el lock original. Para cartas ya indexadas:
usar huecos de la rejilla, recorte ortogonal y OCR local de código solo
como confirmación. Separar candidato de líder y objetos externos;
no rellenar hasta 50. Los CSV y los paneles de omisiones identifican
causa probable, ausencia de evidencia y coordenadas revisadas cuando
existen. Hay cuatro semillas de 1–4 copias de dos fotos de desarrollo
anotadas mediante píxeles y lista oficial; ampliar y rotular las
esquinas antes de entrenar. Mantener congeladas las fotos del test.
El benchmark ARM64 y la promoción siguen pendientes.
