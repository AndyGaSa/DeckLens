# DeckLens launch QA

This batch imports public X URLs into an **isolated** copy of the running DeckLens image. It doesn't call the live site, expose ports, share decks, serve requests, or invoke the learning worker. It mounts just the production card-art files and search index read-only. Scan images and results stay in this folder and can be deleted after review. Do not commit the runtime files.

1. Clone the QA branch separately from the deployed checkout. On the Oracle host, identify the production DeckLens container by its name in `docker ps`.
2. Run `sh tools/launch-qa/run-docker.sh <production-container-name> 14400`. It reuses the already-installed Docker image and will fail closed if the index mount is unavailable.
3. Check `docker logs decklens-launch-qa` and `tools/launch-qa/progress.json`. Detailed comparisons are in `results.jsonl`. No new dependencies or paid service are needed. If production shows queuing or this job uses too many resources, stop **only** the QA container with `docker stop decklens-launch-qa`.
4. It stops automatically after 100 successfully scanned unique posts or four hours (plus at most one in-flight case). Docker retains its exit status and logs. To resume, remove just the *stopped* QA container and rerun the wrapper from the same directory. It resumes existing results; start a fresh copy for a different scanner version.

The 147 candidate URLs are not 147 confirmed lists. `references.json` has 17 matched tournament decklists (16 Bandai registered lists and one published Toronto result), with provenance in `reference_sources.json`. Those are independent of scanner guesses; if a photo clearly differs from its submitted list, review it rather than changing the ground truth to match the scan. Separate these results from curated development data. “50 main + leader” is not an accuracy metric. Log excerpts omit URLs only if you intend to share them publicly; keep production credentials out of reports.


## Targeted replay after the first launch run

Fetch this branch. From the QA checkout run:

```sh
DECKLENS_QA_RETEST=1 sh tools/launch-qa/run-docker.sh <production-container-name> 1200
```

This tests the checkout's candidate code, with the production card index read-only. It retests the 13 internal-error links and the scored comparison cases. Outputs go to `tools/launch-qa/retest/`, without modifying the first run. Confirm in `docker logs decklens-launch-retest` and compare datasets before interpreting a changed exact count; some previously crashing posts now have scoreable images.
