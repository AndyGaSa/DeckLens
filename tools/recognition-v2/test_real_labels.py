import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from real_labels import build


class RealLabelsTests(unittest.TestCase):
    def test_balance_player_photo_variants_and_withdrawal(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            consents = {}
            for photo in range(40):
                content = f"fixture-{photo}".encode()
                sha = hashlib.sha256(content).hexdigest()
                (root / f"{sha}.jpg").write_bytes(content)
                consent = f"consent-{photo}"
                consents[consent] = {"scope": "decklens-local-training", "sha256": sha}
                for i in range(1, 5):
                    rows.append(dict(id=f"r-{photo}-{i}", player_group=f"p-{photo//2}",
                        photo_group=f"photo-{photo}", variant_group=f"variant-{photo//3}",
                        consent_ref=consent, reviewer_group="reviewer", sha256=sha, copies=i,
                        box=[i/10, .1, .05, .2], orientation="horizontal" if i>1 else "none",
                        sleeves="black", reflection="mild", overlap_percent=70 if i>1 else 0,
                        consent_scope="decklens-local-training", origin="real", checked_visual=True))
            # A public flag or the annotation dialog alone are not authorization.
            rows.append(dict(rows[0], id="public", consent_ref="unverified"))
            rows.append(dict(rows[4], id="synthetic", origin="synthetic"))
            result = build(rows, {"consent-0"}, root, consents)
            self.assertEqual(result["exclusions"], {"withdrawn": 4, "not_eligible": 2})
            held = build(rows, set(), root, consents,
                         frozen_holdout={"bytes":[rows[0]["sha256"]]})
            self.assertGreater(held["exclusions"]["frozen_holdout"],4)
            self.assertNotIn(rows[0]["sha256"],
                             {r["sha256"] for q in held["splits"].values() for r in q})
            components = set()
            for split in result["splits"].values():
                counts = [sum(row["copies"] == n for row in split) for n in range(1, 5)]
                self.assertEqual(len(set(counts)), 1)
                ids = {row["component"] for row in split}
                self.assertFalse(components & ids)
                components |= ids
            duplicate = dict(rows[5], id="contradiction", copies=3)
            with self.assertRaisesRegex(ValueError, "contradictory"):
                build(rows + [duplicate], set(), root, consents)


if __name__ == "__main__":
    unittest.main()
