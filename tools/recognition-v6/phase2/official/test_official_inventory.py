import unittest
from official_inventory import SCOPED, classes, code

class Inventory(unittest.TestCase):
 def test_scope_and_playable_key(self):
  self.assertEqual(code('OP18-084_p1'),'OP18-084')
  self.assertIsNotNone(SCOPED.fullmatch('OP18-084'))
  self.assertIsNone(SCOPED.fullmatch('OP19-001'))
 def test_unknown_suffix_not_guessed(self):
  self.assertEqual(classes('OP18-084_p1',{'name':'Gunko'}),{'unknown'})
 def test_metadata_overlap(self):
  self.assertEqual(classes('OP18-084_p1',{'name':'Gunko (Manga) (Reprint)','rarity':'SP CARD'}),{'manga_claim','reprint_claim','sp_claim'})
