import unittest

from summarize_shadow import evaluate


class ShadowTest(unittest.TestCase):
    def test_loose_hints_never_count_as_deck_recoveries(self):
        r=dict(id="id",image="img",split="test",mode="photo",status="scanned",
               expected={"OP01-001":2},detected={},differences={"OP01-001":[0,2]})
        m=dict(lock={},numpy="2",opencv="4",measurements={"process_peak_rss_kib":100,"wall_seconds_including_diagnostics":2})
        stage=dict(gate="insufficient_visual",code="OP01-001",top10=[["OP01-001",.7]],quad=[])
        a=m|{"results":[r]}
        b=m|{"results":[r|{"quadV3":[stage],"quadV3Meta":{"duration_seconds":.2}}]}
        summary,rows,_=evaluate(a,b)
        self.assertEqual(summary["counts"]["omitted_top1_unverified"],1)
        self.assertEqual(summary["counts"]["omitted_corroborated"],0)
        self.assertEqual(rows[0]["final_detected_quantity"],0)
        self.assertEqual(summary["info"]["output_changes"],0)
        with self.assertRaisesRegex(ValueError,"frozen"):
            evaluate(a,b|{"lock":{"different":1}})
