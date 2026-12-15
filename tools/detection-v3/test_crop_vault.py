import hashlib
from io import BytesIO
from datetime import datetime,timedelta,timezone
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from crop_vault import store_crop, may_train, purge


class VaultTest(unittest.TestCase):
    def test_scopes_and_expiration_are_distinct(self):
        at=datetime(2026,1,1,tzinfo=timezone.utc)
        f=BytesIO(); Image.new("RGB",(10,10)).save(f,format="JPEG")
        raw=f.getvalue()
        consent={"affirmative":True,"scope":"store_crop","accepted_sha256":hashlib.sha256(raw).hexdigest(),
                 "ref":"store-ref","issued_at":at.isoformat(),"expires_at":(at+timedelta(days=30)).isoformat()}
        with tempfile.TemporaryDirectory() as folder:
            vault=Path(folder)/"data"
            with self.assertRaisesRegex(ValueError,"preview"):
                store_crop(vault,raw,{"storage":consent},at=at)
            entry=store_crop(vault,raw,{"storage":consent,"cropped_and_previewed":True},at=at)
            label={"sha256":entry["sha256"],"verified_by_person":True,"visible_quantity":2,"holdout":False,
                   "player_group":"p1","photo_family":"f1"}
            train=consent|{"scope":"train_from_crop","accepted_sha256":entry["sha256"],"ref":"train-ref"}
            self.assertFalse(may_train(entry,consent,label,at=at))
            self.assertFalse(may_train(entry,train,label|{"verified_by_person":False},at=at))
            self.assertFalse(may_train(entry,train,label|{"holdout":True},at=at))
            self.assertTrue(may_train(entry,train,label,at=at))
            self.assertEqual(purge(vault,{"store-ref"},at=at),[entry["id"]])
            self.assertTrue((vault/(entry["id"]+".jpg")).exists())
            self.assertEqual(purge(vault,{"store-ref"},at=at,apply=True),[entry["id"]])
            self.assertEqual(list(vault.iterdir()),[])
