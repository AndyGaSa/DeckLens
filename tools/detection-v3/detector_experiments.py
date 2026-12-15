"""Generate one-class detector configs after validating manually annotated COCO splits."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
import yaml


def validate(dataset):
    seen_groups = set()
    seen_images = set()
    for split in ("train", "val", "test"):
        data = json.loads((dataset / "annotations" / f"instances_{split}2017.json").read_text())
        if [(c["id"], c["name"]) for c in data["categories"]] != [(1, "card")]:
            raise ValueError(f"{split}: expected a single card category with ID 1")
        images = {}
        groups = set()
        for row in data["images"]:
            file = Path(row["file_name"])
            if file.parts != (file.name,) or row["id"] in images:
                raise ValueError(f"{split}: duplicate ID or nested image path")
            if row.get("label_source") not in {"human_verified", "human_authored"} or not row.get("group_id"):
                raise ValueError(f"{split}: unverified image provenance or missing group")
            path = dataset / f"{split}2017" / file
            fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
            if fingerprint in seen_images or row["group_id"] in seen_groups:
                raise ValueError(f"{split}: image/group leakage or duplicate image")
            seen_images.add(fingerprint)
            groups.add(row["group_id"])
            with Image.open(path) as im:
                if im.size != (row["width"], row["height"]):
                    raise ValueError(f"{split}: dimensions disagree with COCO")
            images[row["id"]] = row
        seen_groups.update(groups)
        if not images or not data["annotations"]:
            raise ValueError(f"{split}: empty split")
        annotations = set()
        for ann in data["annotations"]:
            row = images[ann["image_id"]]
            x,y,w,h = ann["bbox"]
            if (ann["id"] in annotations or ann["category_id"] != 1
              or not (x >= 0 and y >= 0 and w > 0 and h > 0
                      and x+w <= row["width"] and y+h <= row["height"])):
                raise ValueError(f"{split}: invalid annotation")
            annotations.add(ann["id"])


def prepare(dataset, nano, yolox, output, epochs):
    validate(dataset)
    if epochs < 1:
        raise ValueError("epochs must be positive")
    output.mkdir(parents=True, exist_ok=True)
    (output / "decklens_yolox.py").write_text(f"""
from runpy import run_path
NanoExp = run_path({str(yolox / 'exps/default/yolox_nano.py')!r})['Exp']
class Exp(NanoExp):
    def __init__(self):
        super().__init__()
        self.exp_name = 'decklens_yolox'
        self.num_classes = 1
        self.data_dir = {str(dataset)!r}
        self.output_dir = {str(output)!r}
        self.seed = 1987
        self.max_epoch = {epochs}
        self.warmup_epochs = 0 if self.max_epoch == 1 else 1
        self.no_aug_epochs = min(2, self.max_epoch)
        self.eval_interval = 1
        self.data_num_workers = 2
        self.mosaic_prob = 0.0
        self.flip_prob = 0.0
        self.multiscale_range = 0
        self.random_size = (13, 13)
""")
    config = yaml.safe_load((nano / "config/nanodet-plus-m_320.yml").read_text())
    config.update(save_dir=str(output / "decklens_nanodet"), class_names=["card"])
    arch = config["model"]["arch"]
    arch["backbone"]["pretrain"] = False
    for head in ("head", "aux_head"):
        arch[head]["num_classes"] = 1
    for split in ("train", "val"):
        d = config["data"][split]
        d.update(img_path=str(dataset / f"{split}2017"),
                 ann_path=str(dataset / "annotations" / f"instances_{split}2017.json"))
    config["data"]["train"]["pipeline"]["flip"] = 0.0
    arch["detach_epoch"] = min(10, max(0, epochs - 1))
    config["device"].update(workers_per_gpu=2, batchsize_per_gpu=8)
    config["schedule"].update(total_epochs=epochs, val_intervals=1)
    config["schedule"]["warmup"]["steps"] = 1
    config["schedule"]["lr_schedule"]["T_max"] = epochs
    (output / "decklens_nanodet.yml").write_text(yaml.safe_dump(config, sort_keys=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "nano", "yolox", "output"):
        p.add_argument("--"+name, required=True, type=Path)
    p.add_argument("--epochs", type=int, default=30)
    a = p.parse_args()
    prepare(a.dataset.resolve(), a.nano.resolve(), a.yolox.resolve(), a.output.resolve(), a.epochs)
