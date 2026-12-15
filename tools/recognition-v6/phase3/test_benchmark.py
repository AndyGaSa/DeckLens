import random
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from prepare_benchmark import digest_image, prepare
from score_sealed import run


class Intake(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.historical=[self.row(0,player="old-player")]
    def row(self,i,player=None,variant=None):
        p=self.root/f"{i}.jpg"
        rng=random.Random(i)
        im=Image.new("L",(136,64))
        im.putdata([rng.randrange(256) for _ in range(136*64)])
        im.save(p,quality=95)
        return dict(id=str(i),url=f"https://x.com/player/status/{i}",image=p.name,
                    image_sha256=digest_image(p)[0],player=player or "player"+str(i),
                    variant_groups=[variant or "deck"+str(i)],source=f"https://example.org/registered/{i}",
                    expected={f"OP01-{i:03}":50,"OP00-001":1},domain="photo",
                    visibility="registered_only")
    def test_paired_groups_stay_together_and_old_player_not_blind(self):
        corpus=[self.row(1,player="Old player"),self.row(2,variant="same"),
                self.row(3,variant="same"),self.row(4),self.row(5),self.row(6)]
        a, counts,_=prepare(self.historical,self.root,[(x,self.root) for x in corpus],"test",{})
        b,_,_=prepare(self.historical,self.root,[(x,self.root) for x in reversed(corpus)],"test",{})
        parts={r["id"]:r["part"] for r in a}
        self.assertEqual(parts,{r["id"]:r["part"] for r in b})
        self.assertEqual(parts["1"],"new_development")
        self.assertEqual(parts["2"],parts["3"])
        self.assertGreaterEqual(sum(value=="blind" for value in parts.values()),2)
        self.assertFalse(counts)
    def test_exact_and_approximate_dedupe(self):
        row=self.row(1)
        duo=dict(row,id="2",url="https://twitter.com/foo/status/2")
        other=self.row(3)
        (self.root/other["image"]).unlink()
        with Image.open(self.root/row["image"]) as im:
            im.save(self.root/other["image"],quality=90)
        other["image_sha256"]=digest_image(self.root/other["image"])[0]
        a,counts,_=prepare(self.historical,self.root,[(x,self.root) for x in (row,duo,other)],"test",{})
        self.assertEqual(len(a),1)
        self.assertEqual(counts,{"hard_duplicate_post_or_image":1,"near_duplicate_requires_review":1})
    def test_quarantine_supplements_and_reject_as_genuine(self):
        real=self.row(1)
        art=dict(self.row(2),source_kind="rendered",rendered_from_list=True,expected=real["expected"])
        a,counts,_=prepare(self.historical,self.root,[(art,self.root)],"test",{})
        self.assertEqual(len(a),0)
        self.assertEqual(counts["missing_invalid_media_or_provenance"],1)
        b,counts,_=prepare(self.historical,self.root,[(art,self.root)],"test",{},supplemental=True,quarantine=[real])
        self.assertEqual(len(b),0)
        self.assertEqual(counts["supplemental_overlap_with_genuine_intake"],1)
    def test_scanner_errors_separate_from_card_errors(self):
        truth={"x":{"expected":{"C":4},"visibility":"registered_only"}}
        media={"x":{"domain":"photo"}}
        a,_,_=run(media,truth,{"fails":{"x":{"status":"error"}},
                              "scans":{"x":{"status":"scanned","counts":{"C":3,"D":1}}}})
        self.assertEqual(a["fails"]["all"]["scanner_errors"],1)
        self.assertEqual(a["fails"]["all"]["missing"],0)
        self.assertEqual(a["scans"]["all"]["wrong_qty"],1)
        self.assertEqual(a["scans"]["all"]["absolute_error"],2)
