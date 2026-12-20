# Experiment: <short-name>

- Date:
- Branch / commit:
- Baseline file: `lab/baselines/<name>.json`

## Hypothesis
If we <change>, then <metric> will <improve/hold> because <reason>.

## Expected effect per axis
| Axis | Expected | Acceptable limit |
|------|----------|------------------|
| Exact lists / codes / wrong / missing | | no regression |
| p50 / p95 wall time | | +10% |
| CPU time | | +10% |
| Peak memory | | +20% |
| Cost per 1000 scans | | |

## Change
What was implemented (files, parameters).

## Commands
```
docker run --rm --cpus 2 --memory 4g -v "${PWD}:/app" -v decklens-data:/app/cache -e LAB_IMAGE=decklens --entrypoint python decklens lab/run.py --name <name> --hypothesis "<text>"
python lab/compare.py lab/baselines/<base>.json lab/runs/<run>.json
```

## Results
Paste the compare output.

## Decision
ACCEPT / REJECT / ITERATE, with reasoning and the next hypothesis.
