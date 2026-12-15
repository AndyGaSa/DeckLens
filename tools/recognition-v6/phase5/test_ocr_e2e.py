import unittest
from ocr_e2e import compare, project


class Shadow(unittest.TestCase):
    def test_is_hypothesis_only(self):
        live={"OP01-001":1,"OP02-003":2}
        self.assertEqual(project(live,{"OP01-001":4}),{"OP01-001":4,"OP02-003":2})
        self.assertEqual(live,{"OP01-001":1,"OP02-003":2})
    def test_invalid_changes_rejected(self):
        for bad in ({"new":3},{"x":4},{"y":1},{"y":True},{"y":3.0}):
            with self.assertRaises(ValueError):
                project({"x":2,"y":1},bad)
    def test_full_list_includes_leader(self):
        summary=compare({"leader":1,"copy":4,"missing":3},{"leader":1,"copy":1,"unexpected":2})
        self.assertEqual(summary,dict(exact=False,missing=1,extra=1,wrong_qty=1,absolute_error=8))
