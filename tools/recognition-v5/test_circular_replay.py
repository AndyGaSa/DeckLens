import json
from pathlib import Path
import tempfile
import unittest

import cv2 as cv
import numpy as np

from circular_replay import evaluate, sha


class ReplayTest(unittest.TestCase):
    def test_hash_duplicate_and_compression_identity(self):
        image = np.full((300, 450, 3), 255, np.uint8)
        code = "OP01-010"
        with tempfile.TemporaryDirectory() as work:
            media=Path(work)
            ok, jpeg=cv.imencode(".jpg", image)
            self.assertTrue(ok)
            digest=sha(jpeg.tobytes())
            (media/(digest+".jpg")).write_bytes(jpeg.tobytes())
            case=dict(post="synthetic-test",sha256=digest,source="fixture only",
                      baseline_assumption="no badge, correct",
                      cards=[dict(code=code,base=1,qty=1,circle=False,
                                  quad=[[.1,.1],[.3,.1],[.3,.4],[.1,.4]])])
            results=evaluate([case],media)["posts"][0]["jpeg_replays"]
            self.assertEqual([r["jpeg_quality"] for r in results],[None,85,65,45])
            self.assertTrue(all(r["exact_shadow_in_annotated_main"] and r["abstentions"] == 1 for r in results))
            with self.assertRaisesRegex(ValueError,"duplicate"):
                evaluate([case, dict(case,post="another-post")],media)
            (media/(digest+".jpg")).write_bytes(b"corrupted")
            with self.assertRaisesRegex(ValueError,"drift"):
                evaluate([case],media)

    def test_published_manifest_has_two_disjoint_originals(self):
        case_file = Path(__file__).with_name("circular_manifest.json")
        manifest=json.loads(case_file.read_text())
        self.assertEqual(len({case["post"] for case in manifest}),len(manifest))
        self.assertEqual(len({case["sha256"] for case in manifest}),len(manifest))
        for case in manifest:
            self.assertEqual(sum(r["qty"] for r in case["cards"]),50)
            self.assertEqual(len({r["code"] for r in case["cards"]}),len(case["cards"]))
