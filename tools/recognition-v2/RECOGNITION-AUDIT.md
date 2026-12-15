# Recognition audit, v2 experiments

## Evidence level

`audit_counts.py` from `743fffe` ran on all 17 public QA images with the
same **diagnostic subset of 553 indexed prints**, not the reference
full Oracle cache. None of the five optional Japanese recovery templates
were in this subset. This replay yielded **7/17 exact, 23 code/count
differences**, not the **11/17 and 17 differences** reported by Codex.
Do not compare totals across cache configurations or infer any photo is
fixed in production. The main comparison must use identical full catalogue
files, feature flags, JPEG hashes, CPU worker settings and optional assets.

## Individual diagnostic cases

First number observed, second registered. Regions and match evidence are
from the subset replay; a missing region has no coordinates or confidence.
The diagnosis column is an investigation priority, not an asserted cause
unless stated. These are development cases; reserve separate authors for
model selection and final evaluation.

| Public image ID | Remaining errors in diagnostic replay | Evidence / next examination |
| --- | --- | --- |
| 2117542300947816587-0 | OP17-103 0→4 | 1200×584; no region for Charlotte Katakuri despite one indexed canonical print. Verify the visible alternate artwork and possible partially hidden top card; run a contrast-normalized query on unmatched row space. Do not recover based on the registered list. |
| 2119391989384843331-0 | OP14-037 0→2, ST32-001 0→1, ST32-002 1→4 | 1477×1108; 38 geometrical matches on Oden at centroid approximately (0.582, 0.525), but no agreed cost run. The photographed leader OP13-001 Luffy is already recognized; ST32-001 Kin'emon is a missing character, not a leader. Compare the alternate Kin'emon template against the unoccupied, aligned position and inspect Oden's narrow, mixed-art fan. |
| 2126975957466829086-0 | ST25-004 0→2 | 1200×658; no region even though canonical and alternate Buggy metadata/prints are indexed. Inspect whether two physical copies are in separate groups, or identification failed before counting. A same-print geometric second hypothesis is useful only when one copy was recognized. |
| 2129161609566200292-0 | OP09-060 4→3 | 1200×710; ten geometric matches, no valid repeated cost-icon run. Stage geometry alone is not a copy count. Examine long boundaries independently of the cost header and check nearby groups before making any change. |
| 2129518712386715685-0 | EB04-058 3→4, OP06-115 1→4, OP14-104 3→4, OP14-118 4→3, OP15-113 0→1, OP17-112 1→4, OP17-114 3→4 | 3497×1999 narrow/obscured piles; valid four-copy evidence on OP17-114 (header 0.833, edge 0.715, 23 px pitch) did not pass the photo-wide acceptance gates. Other wrong piles had no valid printed run. Separate physical edge evidence from OCR and confirm the missing Zoro's printed artwork. |
| 2056216868952699017-0 | OP10-067 1→2, OP12-071 3→4 | 2048×1107. Señor Pink is not a missing identity: its quad has 45 geometric matches in the subset. The original scan quad has one weak header peak with 0.88 cost-icon match and seven narrow print sections matching 0.87–0.97 with smooth lateral drift. Pudding includes differing art: the existing run returns 3 (header 0.944, edge 0.794, 36.5 px), and the independent microprint test intentionally does not recover the fourth. |

Other subset-specific misses include OP17-044/054 (Hokkaido runner-up and
Miyagi winner), EB05-028 (Miyagi winner), and low-contrast OP18-059 (Osaka
winner). They must be retried with the identical frozen JP template assets;
we cannot derive the exact six full-cache failures solely from aggregate
upstream scores. A stray OP18-031 in the Kumamoto runner-up is also
subset-specific until replayed on the full index. For prizes/standings don't
turn partial hypotheses outside the deck grid into strong deck candidates.

## Candidate switches

- `DECKLENS_SEPARATE_REGIONS=1`: after a strong primary fit, try one
  second fit with feature points outside its padded polygon; require
  separate and sufficiently rich 2-D support, comparable scale/angle,
  low overlap and inside-image corners. On the diagnostic 17-photo
  set, baseline/candidate both produced 7/17 exact and 23 errors. Off
  by default; not a demonstrated improvement. It does not replace
  the existing gap detector.
- `DECKLENS_MICROPRINT_REPEAT=1`: after the existing high-resolution
  one-copy recheck abstains, accept one weak cost peak only if six
  separated narrow stripes match with consistent lateral drift and vertical
  offset, accompanied by a physical border before the art. No card-specific
  constants, fills or external lookup. On the original public Luka image
  and original scan quad, this changes the recheck from false to true for
  OP10-067; OP12-071 and neighboring control probes did not change.
  This case informed development; it cannot establish generalization.
  Both switches remain off unless an independent paired test qualifies them.
- No known mismatch is fixed by URL, tournament, player, filename or
  expected list. Neither experiment proposes a fixed deck size.

## Catalogue measurement

`python tools/recognition-v2/catalog_coverage.py --cache cache --official-en en-op17.html --official-jp jp-op17.html --details`

Use repeatable EN/JP inputs saved from the public Bandai card lists, with
source URLs and hashes. The tool reports listing, physical file, Mobilenet,
geometry and optional regional-template availability separately. Provide
all relevant Booster, Starter and promo catalogue pages before reporting
absolute percentages. Vendor URLs or equal code/key names do not prove
localization or illustration equality. The observed partial full-cache
download contained 5,568 catalogue print records / 2,979 codes, 3,356
images / 2,953 codes, but no finished feature/geometry index at the time
of measurement; vendor-sourced assets have unverified language provenance.

Next: add art descriptors by named locale, validate card border/shape and
colour independently with frame context, then query OCR only in bottom
code / badge regions where candidates disagree. Recover in bounded genuine
holes; evaluate false extra detections separately from missing prints.
Treat awards/standings and DON as non-deck evidence; preserve human review
for ambiguous barcodes/visuals.

The five currently listed regional templates are characters or an event, not leaders. The scorer presently aborts regional recovery without exactly one already-recognized leader; a new leader-only recovery stage needs distinct vetted localized leader artwork and holdouts (including reward/DON decoys) before exercising it. This was not the Aichi failure and no unvalidated leader heuristic is enabled.

### Additional paired checks

The complete microprint OFF/ON run on the identical 553-print snapshot,
regional templates absent and separate geometry disabled, yielded **7/17
exact on both sides, 23→22 code/count differences**. The sole changed
quantity was Luka OP10-067 (1→2); OP12-071 remained 3→4. Both versions ran
in one Python process: 119.5 s combined wall time and peak RSS 1,290,808 KiB
(Linux x86 test host; not an ARM/production capacity measurement). Luka
informed the candidate, so it remains off.

Rechecking known regional assets separately with the five explicit
templates restored Hokkaido runner-up and Osaka winner to exact on the
subset; Aichi recovered ST32-001 at 0.842 and kept its existing Luffy
leader (23 geometric matches), while Miyagi recovered EB05-028 at
0.853 but was not yet exact. Template availability changes a replay;
report both sets separately.

## Comprobación adicional de ilustraciones alternativas (v2)

`DECKLENS_ALT_PRINT_REPEAT=1` habilita un verificador fuera de producción:
dos coincidencias fuertes con separación regular proponen un desplazamiento
más; se exige un borde continuo y al menos cinco regiones estrechas del
arte impreso con un desplazamiento coherente contra una edición local del
mismo código. Opera solo sobre un código ya identificado en una foto, nunca
usa la lista real ni el total de 50. En la foto de Toronto, un Pudding con arte
distinto queda debajo de las tres ilustraciones promocionales; comprobando
los píxeles originales se recuperó la cuarta copia. Junto al conteo de Senor
Pink, el chequeo focalizado corrigió los dos códigos restantes de esa foto.
La aceptación para todos los mazos depende del A/B con el mismo índice y de
probar fotos no usadas para ajustar estas evidencias.
