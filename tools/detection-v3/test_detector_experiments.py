import os
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
import yaml

from detector_experiments import prepare,validate


class FixtureTest(unittest.TestCase):
    def test_validate_and_prepare(self):
        with tempfile.TemporaryDirectory() as loc:
            path = Path(loc)
            (path/"annotations").mkdir()
            (path/"config").mkdir()
            (path/"config/nanodet-plus-m_320.yml").write_text("""
model:
  arch: {head: {}, aux_head: {}, backbone: {}}
data:
  train: {pipeline: {}}
  val: {}
device: {}
schedule: {warmup: {}, lr_schedule: {}}
""")
            for i,split in enumerate(("train","val","test")):
                images = path/f"{split}2017"; images.mkdir()
                Image.new("RGB",(20,20),(i*100,10,20)).save(images/"a.png")
                data = {"images":[dict(id=1,file_name="a.png",width=20,height=20,
                                      label_source="human_authored",group_id=split)],
                        "categories":[dict(id=1,name="card")],
                        "annotations":[dict(id=1,image_id=1,category_id=1,bbox=[1,1,10,10])]}
                (path/"annotations"/f"instances_{split}2017.json").write_text(json.dumps(data))
            out=path/"out"
            prepare(path,Path(os.getenv("NANO_ROOT",str(path))),Path(os.getenv("YOLOX_ROOT",str(path))),out,1)
            config=yaml.safe_load((out/"decklens_nanodet.yml").read_text())
            self.assertFalse(config["model"]["arch"]["backbone"]["pretrain"])
            self.assertEqual(config["model"]["arch"]["head"]["num_classes"],1)
            compile((out/"decklens_yolox.py").read_text(),"decklens_yolox.py","exec")
            data["images"][0]["group_id"]="train"
            (path/"annotations/instances_test2017.json").write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"leakage"):
                validate(path)
            data["images"][0]["label_source"]="auto"
            (path/"annotations/instances_test2017.json").write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"provenance"):
                validate(path)
