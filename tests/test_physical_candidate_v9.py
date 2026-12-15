from copy import deepcopy
import unittest

import numpy as np
from local_leader_v9 import exterior
from physical_candidate_v9 import apply_counts, apply_role, apply_omissions


class PhysicalCandidate(unittest.TestCase):
    def test_quantity_only_existing_single_nonleader(self):
        rows=[dict(id="OP01-001",qty=1),dict(id="OP01-002",qty=1),dict(id="OP01-002",qty=1)]
        scan=dict(mode="photo",items=rows)
        cards={"OP01-001":{"kind":"Stage"},"OP01-002":{"kind":"Event"}}
        original=deepcopy(rows)
        projection={"projection":{"OP01-001":2,"OP01-002":4,"P-011":2}}
        apply_counts(scan,projection,cards)
        self.assertEqual(scan["items"],original)
        apply_counts(scan,projection,cards,write=True)
        self.assertEqual([r["qty"] for r in rows],[2,1,1])

    def test_role_replaces_only_a_visible_matched_region(self):
        cards={"OP01-001":{"kind":"Leader"},"OP01-002":{"kind":"Event"}}
        row=dict(id="OP01-002",qty=4)
        scan={"items":[row]}
        result=dict(code="OP01-001",former="OP01-002",key="OP01-001_p1",quad=[],inliers=16)
        apply_role(scan,None,cards,write=True)
        self.assertEqual(row["id"],"OP01-002")
        apply_role(scan,result,cards,write=True)
        self.assertEqual((row["id"],row["qty"],len(scan["items"])),("OP01-001",1,1))

    def test_omissions_never_resurrect_an_exclusion_or_insert_wrong_color(self):
        cards={"OP01-001":{"kind":"Leader","color":"Red"},
               "OP01-002":{"kind":"Event","color":"Red"},
               "OP01-003":{"kind":"Character","color":"Green"},
               "OP01-004":{"kind":"Character","color":"Red"}}
        scan={"items":[{"id":"OP01-001"},{"id":"OP01-002","excluded":True}]}
        matches=[dict(id=k,key=k,qty=2,quad=[[.1,.1],[.5,.1],[.5,.6],[.1,.6]],inliers=12)
                 for k in ("OP01-002","OP01-003","OP01-004")]
        apply_omissions(scan,{"proposals":matches},cards,write=True)
        self.assertEqual([x["id"] for x in scan["items"]],["OP01-001","OP01-002","OP01-004"])

    def test_lone_side_slot_requires_visible_row_support(self):
        h,w=640,960
        def row(code,x,y):
            return dict(id=code,quad=(np.float32([[x,y],[x+95,y],[x+95,y+133],[x,y+133]])/[w,h]).tolist())
        grid=[row(f"x-{n}",200+110*(n%4),80+150*(n//4)) for n in range(12)]
        self.assertIsNone(exterior(grid,(h,w)))
        start=row("outside",5,83)
        self.assertEqual(exterior(grid+[start],(h,w))[0]["id"],"outside")


if __name__=="__main__":
    unittest.main()
