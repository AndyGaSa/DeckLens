# Contributing to DeckLens

DeckLens is a community project for One Piece TCG players. Contributions are welcome.

## Ways to help
- **Test photos**: open an issue with a deck photo the scanner got wrong (please only share photos you have rights to share). Manually transcribed lists help most.
- **Recognition fixes**: heuristics live in `vision.py`, `geometry.py`, `strips.py` and `glare.py`. Include a benchmark run before/after.
- **Translations**: the UI is in Spanish; Catalan and English translations are welcome.
- **Docs**: README improvements, setup notes for your platform.

## Development
```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python bootstrap.py
sh run.sh
python -m unittest discover tests -v
python benchmark.py --all-photos
```

## Workflow
- Never commit to `main`. Create your own branch named `<your-github-handle>/<short-topic>` (for example `sigr3s/fix-glare`).
- Commit with your own identity and open a pull request against `main` of this repository.
- CI (`.github/workflows/ci-cd.yml`) must pass: unit tests and Bicep validation. Merging to `main` deploys to Azure using `infra/main.bicep`.

## Ground rules
- No paid inference APIs: DeckLens runs fully local.
- Do not commit card artwork, cached catalogs or model files.
- Fan project, not affiliated with Bandai. Artwork belongs to its owners.
