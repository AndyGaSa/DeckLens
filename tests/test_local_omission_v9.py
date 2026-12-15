import os
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np
from omission_recovery_v9 import apply_shadow, deck_membership, fit, overlap, seed_slots


class Recovery(unittest.TestCase):
    def test_exact_affine_and_mirror_rejected(self):
        points=np.float32([[12,15],[60,30],[120,45],[166,57],[170,110],[20,188],[105,192],[136,216],[65,214]])
        rng=np.random.default_rng(42)
        descriptors=np.float32(rng.random((len(points),128)))
        good=points*np.float32([[1.1,.95]])+np.float32([26,38])
        fit_good=fit(points,descriptors,good,descriptors)
        self.assertIsNotNone(fit_good)
        self.assertEqual(fit_good[0],len(points))
        mirrored=good.copy();mirrored[:,0]=245-mirrored[:,0]
        self.assertIsNone(fit(points,descriptors,mirrored,descriptors))
    def test_grid_interior_nomination_not_overlap(self):
        frame=np.zeros((600,1200,3),np.uint8)
        q=np.float32([[0,0],[90,0],[90,132],[0,132]])
        boxes=[q+np.float32([x,y]) for y in (70,253) for x in (100,227,354,481,608) if (x,y)!=(354,70)]
        proposals=seed_slots(frame,boxes)
        self.assertTrue(any(label=="between_aligned_cards" and
                            np.linalg.norm(s.mean(0)-[399,136])<12 for label,s in proposals))
        self.assertFalse(any(overlap(s,b)>.35 for _,s in proposals for b in boxes))
    def test_membership_preserves_existing_exclusion_and_leader_colors(self):
        scan={"items":[{"id":"L","qty":1},{"id":"exclude","excluded":True}]}
        catalogue={"L":{"kind":"Leader","color":"Blue Yellow"},
                   "exclude":{"kind":"Character","color":"Blue"},
                   "still-red":{"kind":"Character","color":"Red"},
                   "ordinary":{"kind":"Character","color":"Blue"},
                   "otherleader":{"kind":"Leader","color":"Blue"}}
        self.assertEqual(deck_membership(scan,catalogue,"exclude"),"prior_excluded_code")
        self.assertEqual(deck_membership(scan,catalogue,"still-red"),"leader_color_incompatible")
        self.assertEqual(deck_membership(scan,catalogue,"otherleader"),"no_unique_leader_or_main_deck_role")
        self.assertIsNone(deck_membership(scan,catalogue,"ordinary"))

    def test_flag_is_shadow_and_never_touches_items(self):
        results={"mode":"photo","items":[{"id":"a","qty":3}]}
        fake={"state":"proposed","proposals":[{"id":"b","qty":1}]}
        with patch.dict(os.environ,{},clear=True):
            self.assertIs(apply_shadow(None,results,None,None,None,None),results)
        with patch.dict(os.environ,{"DECKLENS_LOCAL_OMISSION_V9":"shadow"},clear=True),              patch("omission_recovery_v9.inspect",return_value=fake):
            hit=apply_shadow(None,results,lambda:None,None,None,None)
        self.assertEqual(hit["items"],results["items"])
        self.assertNotIn("localOmissionV9",results)
        self.assertEqual(hit["localOmissionV9"],fake)
