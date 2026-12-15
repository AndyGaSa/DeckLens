import unittest

from trace_omissions import overlaps, summarize


class TraceTest(unittest.TestCase):
    def test_rotate_back_to_review_region(self):
        quad = [[.7,.1],[.8,.1],[.8,.2],[.7,.2]]
        self.assertTrue(overlaps([.1,.2,.2,.3], quad, 1))
        self.assertFalse(overlaps([.1,.2,.2,.3], quad, 0))

    def test_code_assets_do_not_imply_print_identity(self):
        result = summarize({"code":"X-1","image":"a"}, {}, [], {}, {"X-1"},
                           {"cards/X-1.jpg":"digest"}, {"X-1"})
        self.assertEqual(result["exact_asset"],"unknown_print")
        self.assertIsNone(result["top10"])
        self.assertIsNone(result["candidate_regions"])

    def test_rank_is_local_to_reviewed_region_and_photo(self):
        q = [[.1,.1],[.4,.1],[.4,.4],[.1,.4]]
        event = dict(stage="candidate_region", photo="a", quad=q, rotation=0,
                     ranked=[("Y-2",.9),("X-1_alt",.7)])
        result = summarize({"code":"X-1","image":"a"}, {"rect":[.1,.1,.4,.4]},
                           [event,dict(event,photo="other",ranked=[("X-1",.9)])],
                           {},set(),{},set())
        self.assertEqual(result["candidate_regions"],1)
        self.assertFalse(result["top1"])
        self.assertTrue(result["top3"])

    def test_verified_asset_missing(self):
        result = summarize({"code":"X-1","image":"a"},
                           {"verified_exact_key":"X-1_alt","verification_evidence":"read unique mark"},
                           [],{},set(),{},set())
        self.assertEqual(result["exact_asset"],"verified_print_missing")


if __name__=="__main__":
    unittest.main()
