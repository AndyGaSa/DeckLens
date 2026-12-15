import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

from quantity_model_v2 import FEATURE_VERSION, SIDE, crop_gray, features, predict_patch, suggest
from quantity_synth_v2 import catalog_groups, iter_examples, fingerprint


class QuantityModelV2Test(unittest.TestCase):
    def make_catalog(self, root):
        import json
        rng = np.random.default_rng(42)
        cards = root / "cards"
        cards.mkdir()
        catalog = {}
        for i in range(24):
            code = f"OP01-{i+1:03}"
            for art in ("p1", "p2"):
                k = code+"_"+art
                cv.imwrite(str(cards/(k+".jpg")), rng.integers(0,256,(96,64,3), np.uint8))
                catalog[k] = {"id":code, "kind":"Character"}
        # Cross-listed reprints must remain within the same split.
        shared = (cards/"OP01-001_p1.jpg").read_bytes()
        (cards/"OP01-002_p2.jpg").write_bytes(shared)
        index = root/"catalog.json"
        index.write_text(json.dumps(catalog))
        return index, cards

    def test_splits_are_deterministic_balanced_and_disjoint(self):
        with TemporaryDirectory() as d:
            index, cards = self.make_catalog(Path(d))
            groups = catalog_groups(index, cards)
            self.assertEqual(fingerprint(groups), fingerprint(catalog_groups(index, cards)))
            seen_codes, seen_sha = set(), set()
            for split, arts in groups.items():
                codes, digests = {a.code for a in arts}, {a.digest for a in arts}
                self.assertFalse(seen_codes & codes)
                self.assertFalse(seen_sha & digests)
                seen_codes |= codes
                seen_sha |= digests
                items = list(iter_examples(groups, split, 8))
                self.assertEqual([x.count for x in items], [1,2,3,4]*2)
                again = next(iter_examples(groups, split, 8))
                np.testing.assert_array_equal(items[0].image, again.image)
                self.assertEqual(items[0].code,again.code)
                self.assertEqual(crop_gray(items[0].image, items[0].quad).shape,(SIDE,SIDE))

    def test_synthetic_model_cannot_override_legacy_even_when_flag_is_fuse(self):
        n = len(features(np.zeros((SIDE,SIDE), np.uint8)))
        w = {
            "linear_w": np.zeros((n,4), np.float32),"linear_b": np.asarray([0,5,0,0], np.float32),
            "feature_mean":np.zeros(n,np.float32),"feature_std":np.ones(n,np.float32),
            "cnn_conv": np.zeros((25,8),np.float32),"cnn_conv_b":np.zeros(8,np.float32),
            "cnn_w":np.zeros((200,4),np.float32),"cnn_b":np.asarray([0,5,0,0],np.float32),
            "linear_temperature":1.0,"cnn_temperature":1.0,
            "fusion_threshold":.8,"fusion_margin":.25,"feature_version":FEATURE_VERSION,
            "rollout":False,
        }
        patch_img=np.random.default_rng(37).integers(0,256,(150,150),np.uint8)
        q=np.float32([[60,60],[100,60],[100,110],[60,110]])
        with TemporaryDirectory() as d:
            file = Path(d)/"w.npz"
            np.savez(file,**w)
            with patch.dict(os.environ, {"DECKLENS_COUNT_V2":"off","DECKLENS_COUNT_V2_WEIGHTS":str(file)}):
                self.assertIsNone(suggest(patch_img,q,legacy_qty=3))
            with patch.dict(os.environ, {"DECKLENS_COUNT_V2":"fuse","DECKLENS_COUNT_V2_WEIGHTS":str(file)}):
                r=suggest(patch_img,q,legacy_qty=3)
                self.assertEqual(r["quantity"],2)
                self.assertEqual(r["selected"],3)
                self.assertAlmostEqual(sum(r["probabilities"]),1.,places=6)
                self.assertIsNone(suggest(patch_img,q,legacy_qty=3,standard_card=False))
            w["cnn_b"] = np.asarray([0,0,8,0],np.float32)
            result=predict_patch(crop_gray(patch_img,q),w)
            self.assertIsNone(result["quantity"])
            self.assertTrue(result["abstained"])

    def test_bad_geometry_is_rejected(self):
        small = np.zeros((100,100,3), np.uint8)
        self.assertIsNone(crop_gray(small, []))
        self.assertIsNone(crop_gray(small, [[1,1],[1,1],[1,1],[1,1]]))


if __name__ == "__main__":
    unittest.main()
