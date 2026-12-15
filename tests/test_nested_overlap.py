import unittest

from overlap import mark_nested_duplicate_groups


def item(x0, y0, x1, y1, matches, *, code="A", qty=4):
    return {"id":code, "qty":qty, "matches":matches, "excluded":False,
            "quad":[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]}


class NestedOverlapTests(unittest.TestCase):
    def test_strong_fan_keeps_its_count_weak_nested_pin_is_reversible(self):
        front = item(.62,.63,.74,.92,49)
        nested = item(.66,.62,.73,.81,7)
        scan = {"mode":"photo", "items":[nested,front]}
        self.assertIs(mark_nested_duplicate_groups(scan),scan)
        self.assertTrue(nested["excluded"])
        self.assertTrue(nested["review"])
        self.assertEqual(front["qty"],4)
        self.assertFalse(front["excluded"])
        self.assertEqual(len(scan["items"]),2)

    def test_only_same_code_same_location_and_much_weaker_geometry(self):
        front = item(.62,.63,.74,.92,49)
        candidates = [
            item(.47,.65,.56,.81,7),
            item(.66,.64,.73,.81,25),
            item(.66,.64,.73,.81,7,code="B"),
            item(.66,.64,.73,.81,7,qty=5),
            item(.66,.64,.73,.81,7,qty=1),
            {"id":"A","qty":4,"matches":1,"quad":None},
        ]
        for c in candidates:
            with self.subTest(candidate=c):
                mark_nested_duplicate_groups({"mode":"photo","items":[front,c]})
                self.assertFalse(c.get("excluded"))

    def test_digital_grid_stays_untouched(self):
        front = item(.62,.63,.74,.92,49)
        nested = item(.66,.64,.73,.81,7)
        mark_nested_duplicate_groups({"mode":"digital","items":[front,nested]})
        self.assertFalse(nested["excluded"])
