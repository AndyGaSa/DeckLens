from pathlib import Path
import random
import tempfile
import unittest

from PIL import Image
from benchmark import sha, write
from curate_intake import curate


class IntakeTests(unittest.TestCase):
    def test_links_exposed_groups_and_rejects_repeated_list(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            rows=[]
            for n,(event,player) in enumerate([("a","One"),("b","one"),("b","Two"),("c","Three"),("d","Four")]):
                file=p/f"{n}.jpg"
                Image.frombytes("L",(96,96),random.Random(n).randbytes(96*96)).save(file)
                expected={"OP01-001":1,f"OP02-{(0 if n==4 else n)+1:03d}":50}
                rows.append(dict(id=f"i{n}",image=file.name,image_sha256=sha(file),player=player,
                    url=f"https://x.com/organizer/status/{1000000000+n}",variant_groups=[f"event:{event}"],
                    expected=expected,domain="photo",reference_sha256="b"*64,
                    benchmark_scope="development" if n==0 else "evaluation"))
            m=p/"private.json"
            write(m,rows)
            cfg=dict(known_sha256=[],known_posts=[],known_groups=[],known_labels=[],known_images=[],
                     sources=[dict(name="fixture",manifest=str(m),photos=str(p),
                                   registration_confirmed=True,exposed=False)])
            good,reject,groups=curate(cfg)
            self.assertEqual(groups,2)
            self.assertEqual(reject["same_list_counted_once"],1)
            self.assertEqual([x["slice"] for x in good],
                             ["new_development"]*3+["new_independent_reserved"])


if __name__=="__main__":
    unittest.main()
