# Quantity feedback and candidate lifecycle

`DECKLENS_COMMUNITY_V2=0` (default) retains the existing no-image opt-in
feedback and legacy calibrated suggestions. The experiment is separate from
the synthetic count model. It does not update MobileNet, change a recognized
code, force the total to 50, or automatically change a user's deck.

## Intake, privacy, and labels

1. A user must explicitly consent and submit a valid, expiring, server-issued
   region ticket. The server keeps fixed-size descriptors under the existing
   hashed browser identity; no photo, crop, URL, account name or ticket is stored
   with the label. The DB, evaluations, model weights and snapshots are local.
2. The schema records `code`, `quantity`, `confirmation` or `separate_groups`.
   API clients can mark `layout: "separate_groups"`; the existing UI keeps its
   compatible behavior. Code fixes and verified single-group count fixes remain
   separate. A multi-group observation never labels the single-crop model.
   Quantity features come only from explicit verification when the code stayed
   unchanged, or the pre-existing trusted public reference workflow. A raw
   prediction by itself is not a label.
3. Group near-identical whole photos transitively. Deduplicate same-code
   observations; quarantine a leaf when trusted examples disagree. If two real
   groups of the same code legitimately have different counts, this conservative
   quarantine is intentional until both regions have distinct verified marks.
4. Partition by author and repeated photo; discard from training every code
   that occurs in validation (all variants follow the code). Holdout decisions
   cannot change on the basis of specific names or post IDs.

## Training, gate, and rollback

At `DECKLENS_COMMUNITY_V2=1`, the existing idle, time-limited worker can run
a bounded prototype evaluation. It compares against the legacy predictor
trained on the same permitted fold. Candidate abstention keeps the older
suggestion; proposed count changes are limited to one copy. Require at least
16 training and 8 evaluation photos, multiple evaluation authors/classes,
fewer errors, improvements on at least 3 independent photos and no increase
in any evaluated error. This is a conservative candidate gate, not a universal
claim about unopened decks or match rates.

```sh
# In an isolated environment, with access to the private feedback DB:
python community_model_cli.py evaluate
python community_model_cli.py status
# Explicit opt-in; still cannot bypass the gate:
python community_model_cli.py promote
python community_model_cli.py rollback
```

Set `DECKLENS_COMMUNITY_V2_AUTO_PROMOTE=1` *only after* reviewing a real staged
batch and deciding automatic promotion is suitable. The candidate artifact
records schema, dataset digest, model version and aggregate prototypes only. It
otherwise does not become active. A rollback to a valid prior artifact is
allowed only if it matches the surviving dataset; otherwise use the legacy
path. Turning off `DECKLENS_COMMUNITY_V2` also reverts immediately without
rebuilding the catalogue. When a contribution is deleted (or the TTL expires),
a model tied to the old dataset is not loaded. A deletion also purges derived
artifacts so they cannot be resurrected during rollback.

Do not upload user DBs, source fingerprints, private model artifacts or photos
to Git or run project benchmarks against the live service. Export only
aggregate validation metrics. This branch does not enable any model in
production.
