import unittest

from benchmark import combined
from deck_rules import allowed_copies, apply_copy_limits


class CopyRuleTests(unittest.TestCase):
    def item(self, code, qty, *, matches=15, key=None):
        return {"id":code,"qty":qty,"excluded":False,"matches":matches,"key":key or code}

    def test_limit_is_by_code_and_preserves_a_marked_raw_count(self):
        strong = self.item("OP15-077", 3, matches=40)
        weak = self.item("OP15-077", 3, key="OP15-077_p1")
        third = self.item("OP15-077", 2, key="OP15-077_p2")
        other = self.item("OP15-076", 4)
        scan = {"items":[weak,strong,third,other]}
        apply_copy_limits(scan)
        self.assertEqual(combined(scan["items"]), {"OP15-077":4,"OP15-076":4})
        self.assertEqual(weak["rawQty"],3)
        self.assertTrue(weak["review"])
        self.assertTrue(third["excluded"])
        self.assertEqual(strong["qty"],3)

    def test_full_playset_blocks_extra_group_instead_of_inventing_copies(self):
        a,b = self.item("OP15-077",4,matches=47),self.item("OP15-077",4,matches=7)
        scan = apply_copy_limits({"items":[b,a]})
        self.assertEqual(combined(scan["items"]), {"OP15-077":4})
        self.assertTrue(b["excluded"])
        self.assertNotIn("rawQty", a)

    def test_bandai_card_text_exceptions(self):
        items = [self.item(code,8) for code in ("OP01-075","OP08-072","OP16-042","OP18-093")]
        for item in items:
            self.assertEqual(allowed_copies(item["id"]),50)
        self.assertEqual(allowed_copies("OP18-094"),4)
        apply_copy_limits({"items":items})
        self.assertTrue(all(item["qty"]==8 and not item["excluded"] for item in items))
