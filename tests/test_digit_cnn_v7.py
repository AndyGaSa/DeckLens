import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from digit_cnn_v7 import FILTERS, INPUT_VERSION, LABELS, forward, load, predict, prepare, windows

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("train_digit_cnn",ROOT/"tools/recognition-v7/cnn/train_digit_cnn.py")
trainer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(trainer)


def seeded_model(out):
    return {"conv":np.zeros((16,FILTERS),"f"),"bias":np.zeros(FILTERS,"f"),
            "head":np.zeros((25*FILTERS,5),"f"),"out":np.array(out,dtype="f")}


class DigitCNNTests(unittest.TestCase):
    def test_bad_geometry_and_probability_order(self):
        model=dict(model=seeded_model([0,0,9,0,0]),threshold=.7,margin=.2)
        self.assertIsNone(predict(np.zeros((3,15),np.uint8),model)["quantity"])
        roi=np.full((17,20),133,np.uint8)
        out=predict(roi,model)
        self.assertEqual(out["quantity"],2)
        self.assertAlmostEqual(sum(out["probabilities"]),1,places=6)
        self.assertEqual(prepare(roi).shape,(24,24))

    def test_abstention_and_schema(self):
        roi=np.full((20,20),100,np.uint8)
        with tempfile.TemporaryDirectory() as work:
            weights=Path(work)/"test.json"
            artifact=dict(input_version=INPUT_VERSION,threshold=.7,margin=.15,labels=list(LABELS),
                          model={k:v.tolist() for k,v in seeded_model([0,0,0,0,0]).items()})
            weights.write_text(json.dumps(artifact))
            self.assertEqual(predict(roi,load(weights))["reason"],"low_confidence")
            artifact["model"]["out"]=[9,0,0,0,0]
            weights.write_text(json.dumps(artifact))
            self.assertEqual(predict(roi,load(weights))["reason"],"negative")
            artifact["validation_blocked"]=True
            self.assertEqual(predict(roi,load(weights)|{"blocked":True})["reason"],"validation_blocked")
            artifact["model"]["out"]=[9,0,0,0]
            weights.write_text(json.dumps(artifact))
            with self.assertRaisesRegex(ValueError,"weights"):load(weights)

    def test_generation_fit_and_split_contract(self):
        root=Path("/usr/share/fonts")
        paths=[root/p for p in trainer.FONT_GROUPS["train"]]
        self.assertTrue(all(not set(trainer.STYLES[s]) & set(trainer.STYLES[t])
                            for s in trainer.STYLES for t in trainer.STYLES if s!=t))
        if not paths[0].is_file():
            self.skipTest("optional local font used only by the training fixture")
        W,y,_=trainer.dataset(10,"train",paths[:1],71)
        W2,y2,_=trainer.dataset(10,"train",paths[:1],71)
        np.testing.assert_array_equal(W,W2)
        self.assertEqual(set(y),set(range(5)))
        w=trainer.train(W,y,2,71)
        self.assertGreater(float(np.sum(abs(w["out"]))),0)
        np.testing.assert_allclose(forward(W,w).sum(1),1,atol=1.e-6)
