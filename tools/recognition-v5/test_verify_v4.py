"""Assertions for exact-list/code metrics and frozen rerun parity."""
import unittest
from copy import deepcopy
from verify_v4 import compare, recount


def fixture():
    return dict(lock={"photos":1},measurements={},opencv="test",numpy="test",
                results=[dict(id="a",image="image.jpg",split="development",expected={"A":4,"B":2,"C":1},
                              detected={"A":3,"B":2,"D":1},status="scanned",seconds=0.1)])


class VerifyV4(unittest.TestCase):
    def test_distinct_error_types(self):
        row=recount(fixture())["by_split"]["all"]
        self.assertEqual(row,dict(cases=1,exact=0,scan_errors=0,omissions=1,extras=1,qty_errors=1))

    def test_exact_parity_not_just_same_metrics(self):
        a,b=fixture(),fixture()
        self.assertEqual(compare(a,b)["cases_with_changed_scan_output"],0)
        b["results"][0]["detected"]["A"]=2
        self.assertEqual(compare(a,b)["cases_with_changed_scan_output"],1)
        b=deepcopy(a)
        b["lock"]["photos"]=2
        with self.assertRaisesRegex(ValueError,"frozen inputs"):
            compare(a,b)
