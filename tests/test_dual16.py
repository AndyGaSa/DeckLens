import unittest
from unittest.mock import patch

import numpy as np

import app
import printed_code as pc


class Dual(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((600,450,3), np.uint8)
        self.cards = {f"OP01-{i:03}":dict(kind="Character",key=str(i),color="Green") for i in range(10,30)}
        self.rows = [dict(id=code, matches=3,qty=1,excluded=False,
                          quad=[[0,0],[1,0],[1,1],[0,1]]) for code in list(self.cards)[:6]]
        self.scan = dict(items=self.rows,rotation=0,mode="digital")

    def read(self, counts):
        def apply(im,s,cards):
            for r,n in zip(s["items"],counts):
                r.update(qty=n,cornerEvidence=True)
            return s
        with patch.object(app.v,"catalog",return_value=self.cards), patch.object(
            app.v,"analyze",return_value=self.scan),patch("digital_corner.apply",side_effect=apply):
            return app.read_print(self.frame,"auto")

    def test_auto_and_undo(self):
        out = self.read([2,4,3])
        self.assertEqual(out["cornerAuto"],3)
        self.assertEqual([x["qty"] for x in out["items"]][:3],[2,4,3])
        self.assertEqual(out["cornerOriginal"],self.rows)
        self.assertTrue(all(c["qty"]==1 for c in self.rows))

    def test_no_overflow(self):
        self.assertNotIn("cornerAuto",self.read([5]))
        self.rows.extend(dict(id=code,qty=1,excluded=False) for code in list(self.cards)[6:])
        self.assertNotIn("cornerAuto",self.read([4]*20))

    def test_ocr_requires_two_votes(self):
        row=self.rows[0]
        scan=dict(items=[row])
        with patch.object(pc,"corner_lines",return_value=[1,2]),patch.object(
                pc,"read_rows",return_value=["OP01-020","OP01-022"]) as read:
            pc.verify(self.frame,scan,self.cards)
            self.assertEqual(row["id"],"OP01-010")
            read.return_value=["OP01-020"]*2
            pc.verify(self.frame,scan,self.cards)
            self.assertEqual(row["id"],"OP01-020")
            self.assertEqual(row["previousId"],"OP01-010")

    def test_protect_strong_and_duplicate(self):
        row=self.rows[0]
        self.assertFalse(pc.replace_weak(row,self.rows[1]["id"],self.cards,self.rows))
        row["matches"]=8
        self.assertFalse(pc.replace_weak(row,"OP01-020",self.cards,self.rows))

    def test_skip_tiny_print(self):
        with patch.object(pc,"corner_lines") as f:
            pc.verify(self.frame[:,:320],self.scan,self.cards)
            f.assert_not_called()
