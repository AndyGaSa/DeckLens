import unittest
from inventory import classify,code_in_scope,source

class Scope(unittest.TestCase):
    def test_scope_and_suffix(self):
        for x in ('OP18-088','PRB02-001','ST36-001','P-047'):
            self.assertTrue(code_in_scope(x))
        for x in ('OP19-001','OP18-088_p1','EB06-001','DON'):
            self.assertFalse(code_in_scope(x))

    def test_language_not_assumed_from_catalog_metadata(self):
        self.assertEqual(source('https://optcgapi.com/en-card.jpg')[1], 'unknown')
        self.assertEqual(source('https://files.bandai-tcg-plus.com/card_image/OP-JA/P/OP14-037_sample.png'), ('Bandai', 'ja'))

    def test_gap_requires_an_observed_record(self):
        row={'catalogue':True,'indexed':False,'asset':False}
        self.assertEqual(classify(row),'verified_snapshot_key_gap')
        self.assertEqual(classify(dict(row,catalogue=False)),'unmapped')
        self.assertEqual(classify(dict(row,asset=True)),'local_asset_not_indexed')

if __name__=='__main__':
    unittest.main()
