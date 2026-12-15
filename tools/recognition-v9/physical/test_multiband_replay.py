import unittest
import numpy as np
from multiband_replay import print_run, lower_if_collision


class ReplayTest(unittest.TestCase):
    def test_multi_bands_not_expected_deck_size(self):
        self.assertEqual(print_run([(253,.8,'print',8,9),(210,.82,'print',9,10),
                                   (170,.79,'print',8,10)]),4)
        self.assertIsNone(print_run([(253,.8,'print',8,9),(160,.82,'print',9,10)]))
        self.assertIsNone(print_run([(253,.8,'print',8,3)]))

    def test_neighbor_owns_only_unsupported_edge(self):
        face = np.array([[-48,48],[158,50],[156,342],[-50,340]])
        neighbors=[('other-code',12,face)]
        args=(4,[46,89,129],[.99,.98,.61])
        self.assertEqual(lower_if_collision(*args,[],'current-code',neighbors),'other-code')
        self.assertIsNone(lower_if_collision(*args,[(161,.8,'p',7,10)],'current-code',neighbors))
        self.assertIsNone(lower_if_collision(*args,[],'current-code',[('current-code',12,face)]))
        self.assertIsNone(lower_if_collision(*args,[],'current-code',[('other-code',12,face+[0,60])]))

if __name__=='__main__':
    unittest.main()
