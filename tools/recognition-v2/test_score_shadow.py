import unittest
from score_shadow import apply_candidate,metrics


class PairedShadow(unittest.TestCase):
    def test_bounds_and_abstention_match_runtime(self):
        self.assertEqual(apply_candidate(2,{"quantity":3,"abstained":False}),3)
        self.assertEqual(apply_candidate(2,{"quantity":4,"abstained":False}),2)
        self.assertEqual(apply_candidate(2,{"quantity":3,"abstained":True}),2)
        self.assertEqual(metrics([(3,2,3),(4,4,3)])["regressions"],1)
