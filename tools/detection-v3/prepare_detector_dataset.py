"""Stage protected detector data through the consent-gated V3 exporter."""
import argparse
import json
from pathlib import Path
import tempfile

from detector_experiments import validate


def stage(docs, consent, withdrawn, media, output):
    # This intentionally uses the consent-gated preparation step, not an
    # arbitrary pre-exported COCO file, and checks consent again each staging.
    from export_labels import SPLITS, export, prepare

    approved = prepare(docs, consent, withdrawn, media, include_images=True)
    by_sha = {row["sha256"]: row for row in docs}
    if not approved:
        raise ValueError("No complete consented human annotations")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        tmp = Path(tmp)
        export(approved, tmp/"export")
        dataset = tmp/"dataset"
        (dataset/"annotations").mkdir(parents=True, mode=0o700)
        for split in SPLITS:
            data = json.loads((tmp/"export"/f"{split}.coco.json").read_text())
            for im in data["images"]:
                doc = by_sha[Path(im["file_name"]).stem]
                # The exporter has already checked each player, photo and
                # variant group independently; include stable player group
                # so the generic validator can check photo grouping too.
                im.update(label_source="human_verified", group_id=doc["player_group"])
            (dataset/"annotations"/f"instances_{split}2017.json").write_text(json.dumps(data))
            images = tmp/"export"/"images"/split
            if images.exists():
                images.rename(dataset/f"{split}2017")
        validate(dataset)
        if output.exists():
            raise FileExistsError(output)
        dataset.chmod(0o700)
        dataset.rename(output)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("input","consents","withdrawals","media","output"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    docs=[json.loads(line) for line in a.input.read_text().splitlines() if line.strip()]
    stage(docs,json.loads(a.consents.read_text()),set(json.loads(a.withdrawals.read_text())),a.media,a.output)
