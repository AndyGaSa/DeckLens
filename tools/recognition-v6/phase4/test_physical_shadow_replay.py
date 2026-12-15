import unittest

from physical_shadow_replay import keep_before_downgrade


class ShadowGuardTest(unittest.TestCase):
    def test_preserves_lowered_quantity_and_leaves_other_changes(self):
        def estimator(frame, result, cards):
            result["items"][0].update(qty=2, reason="changed", review=True)
            result["items"][1].update(qty=4, review=True)
        a,b={"qty":3,"review":False},{"qty":3,"reason":"old"}
        keep_before_downgrade(estimator)(None,{"items":[a,b]},None)
        self.assertEqual(a,{"qty":3,"review":False})
        self.assertEqual(b,{"qty":4,"reason":"old","review":True})
