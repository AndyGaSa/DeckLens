import tempfile,unittest
from pathlib import Path
from verify_physical_cohort import validate,sha

class PhysicalManifest(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.p=Path(self.dir.name)
        (self.p/'placeholder.jpg').write_bytes(b'artificial placeholder; no photo')
        self.r={'id':'dev-demo','image':'placeholder.jpg','image_sha256':sha(self.p/'placeholder.jpg'),
          'variant_groups':['xpost:demo','event:demo'],'source_tier':'editorial_linked_source',
          'domain':'photo','flags':['glare'],'expected':{'card-demo':50,'leader-demo':1},
          'annotations':[{'reference_code':'card-demo','reference_qty':50,'visible_qty':50,'visual_row':1,'visual_column':1}]}
    def test_hash_and_counter(self):
        regions,summary=validate([self.r],self.p,set())
        self.assertTrue(regions[0]['agrees'])
        self.assertEqual(summary['visible_quantities_gt_four'],1)
    def test_veto_and_duplicates(self):
        for rows,veto in [([self.r],{'xpost:demo'}),([self.r],{self.r['image_sha256']}),([self.r,self.r],set())]:
            with self.assertRaises(ValueError):validate(rows,self.p,veto)
    def test_hash_mismatch(self):
        with self.assertRaises(ValueError):validate([dict(self.r,image_sha256='wrong')],self.p,set())
    def test_consistency(self):
        with self.assertRaises(ValueError):validate([dict(self.r,expected={'leader-demo':51})],self.p,set())
