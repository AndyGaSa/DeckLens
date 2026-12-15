import unittest

from circular_end_to_end import geometry,score


class EndToEndTest(unittest.TestCase):
    def test_identity_errors_are_not_absent_tiles(self):
        first=[[.1,.1],[.3,.1],[.3,.4],[.1,.4]]
        second=[[.5,.1],[.7,.1],[.7,.4],[.5,.4]]
        cards=[{"code":"A","quad":first},{"code":"B","quad":second}]
        self.assertEqual(geometry([{"id":"C","quad":first}],cards,0),
            {"unmatched_tiles":["B"],"wrong_identity":[{"expected":"A","detected":"C"}],
             "detections_off_annotated_tiles":[]})
        rot=[[1-y,x] for x,y in first]
        self.assertEqual(geometry([{"id":"A","quad":rot}],cards[:1],1)["wrong_identity"],[])
        self.assertEqual(geometry([{"id":"A","quad":rot}],cards[:1],1)["unmatched_tiles"],[])

    def test_quantity_errors_only_count_known_intersection(self):
        self.assertEqual(score({"A":1,"C":1},{"A":2,"B":3}),
                         dict(exact=False,omitted=["B"],extras=["C"],quantity_errors=["A"]))
