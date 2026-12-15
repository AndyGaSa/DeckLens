import hashlib
import json
from pathlib import Path
import random
import tempfile
import unittest

from PIL import Image

from admit_physical import admit, digest, metrics, pack


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.proof=self.root/"proof";self.proof.mkdir()
        self.media=self.root/"media";self.media.mkdir()
        self.consents={};self.reviews={}
    def photo(self,i):
        im=Image.new("L",(136,64))
        rng=random.Random(i); im.putdata([rng.randrange(256) for _ in range(136*64)])
        p=self.media/"tmp.jpg";im.save(p,quality=95)
        sha=digest(p);p.rename(self.media/(sha+".jpg"))
        return sha
    def fixture(self,i=1,qty=3,*,event=None,partition="unassigned",sha=None):
        sha=sha or self.photo(i)
        row=dict(id=f"row-{i}",photo_group=f"photo-{i}",player_group=f"player-{i}",variant_group=f"var-{i}",
                 event_group=event or f"event-{i}",deck_group=f"deck-{i}",consent_ref=f"consent-{i}",
                 sha256=sha,partition=partition,origin="real",checked_visual=True,ambiguity="none",stack_kind="physical",
                 copies=qty,quad=[[.1,.1],[.5,.1],[.5,.55],[.1,.55]],card_code="OP01-001",
                 reviewer_ref="reviewer",annotator_ref="collector",review_evidence_ref=f"check-{i}",layout="stack",
                 flags=["glare","mixed_print"])
        c=self.proof/f"authority-{i}.receipt";c.write_text("fixture only")
        b=self.proof/f"check-{i}.receipt";b.write_text("fixture only")
        self.consents[row["consent_ref"]]=dict(scope="decklens-local-training",authority_confirmed=True,
                                              active=True,opt_in=True,sha256=sha,provenance_ref=f"authority-{i}",
                                              evidence_sha256=digest(c))
        material=json.dumps({k:row[k] for k in ("id","sha256","card_code","copies","quad","layout","ambiguity")},
                             sort_keys=True,separators=(",",":")).encode()
        self.reviews[row["id"]]=dict(checked_visual=True,annotation_sha256=hashlib.sha256(material).hexdigest(),
                                     reviewer_ref="reviewer",evidence_ref=f"check-{i}",evidence_sha256=digest(b))
        return row
    def apply(self,rows,withdrawals=None,veto=None):
        return admit(rows,self.consents,self.reviews,withdrawals or set(),veto or set(),self.media,self.proof)
    def test_reserved_not_opened_and_scope_required(self):
        valid=self.fixture()
        bad=self.fixture(2)
        (self.media/(bad["sha256"]+".jpg")).unlink()
        self.consents[bad["consent_ref"]]["opt_in"]=False
        rows,why=self.apply([valid,bad,{"partition":"reserved","sha256":"no-digest-needed"}])
        self.assertEqual(len(rows),1)
        self.assertEqual(why,{"reserved_closed":1,"no_active_affirmative_permission":1})
    def test_incomplete_or_revoked(self):
        a,b,c=self.fixture(1),self.fixture(2),self.fixture(3)
        (self.proof/"authority-2.receipt").unlink()
        self.reviews[c["id"]]["reviewer_ref"]=c["annotator_ref"]
        rows,count=self.apply([a,b,c],{a["consent_ref"]})
        self.assertFalse(rows)
        self.assertEqual(count,{"withdrawn":1,"consent_evidence_unavailable_or_mismatched":1,"no_independent_visual_review":1})
    def test_duplicates_conflicts_and_exceptions(self):
        a=self.fixture(1)
        b=self.fixture(2,sha=a["sha256"])
        c=self.fixture(3,qty=9)
        rows,count=self.apply([a,b,c])
        self.assertEqual(len(rows),1)
        self.assertEqual(count,{"duplicate_region":1,"greater_than_four_QA_only":1})
        d=self.fixture(4,qty=2,sha=a["sha256"])
        with self.assertRaisesRegex(ValueError,"conflicting"):
            self.apply([a,d])
    def test_receipt_digest_binds_annotation(self):
        row=self.fixture()
        row["copies"]=4
        self.assertEqual(self.apply([row])[1],{"no_independent_visual_review":1})
    def test_group_lock_and_zero_mass_receipt(self):
        a=self.fixture(1,event="same",partition="development")
        b=self.fixture(2,event="same",partition="evaluation")
        with self.assertRaisesRegex(ValueError,"group leakage"):
            pack([a,b],"seed")
        b["partition"]="unassigned"
        rows,components=pack([a,b],"seed")
        self.assertEqual(components,1)
        self.assertEqual({row["partition"] for row in rows},{"development"})
        rec=metrics([],0,{},dict(main_deck_regions=62,photos=4,event_groups=2),"seed")
        self.assertEqual(rec["remaining_total"],500)
        self.assertFalse(rec["meets_numeric_gate"])
