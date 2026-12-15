import unittest

from compare_quantities import ARMS, choose_on_development, summarized


class SegregationTest(unittest.TestCase):
    def test_validation_gain_or_lost_exact_deck_cannot_select_arm(self):
        def row(id,split):
            base={"OP01-001":1}
            arms={name:dict(base) for name in ARMS}
            return dict(id=id,image="fixture.jpg",split=split,mode="digital",baseline=base,arm=arms,
                        valid_rectifications=0,latency_ms={},peak_worker_rss_kib=100)
        dev=row("dev","development")
        val=row("val","validation")
        val["arm"]["digital"]["OP01-001"]=2
        val["arm"]["digital_corner_exploratory"]["OP01-001"]=2
        dev["arm"]["B_edges"]["OP01-001"]=2
        truth={"dev":{"OP01-001":1},"val":{"OP01-001":2}}
        self.assertEqual(choose_on_development([dev,val],truth)["chosen"],["baseline"])
        a={"results":[{"id":k,"expected":v} for k,v in truth.items()],"measurements":{"process_peak_rss_kib":1000}}
        report,changes=summarized([dev,val],a)
        self.assertEqual(len([c for c in changes if c["regression"]]),1)
        self.assertEqual(report["selection"]["chosen"],["baseline"])
