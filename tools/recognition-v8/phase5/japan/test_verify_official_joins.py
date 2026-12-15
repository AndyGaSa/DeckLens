import json
import unittest
from check_registration_v8 import official_rows
from verify_official_joins import norm

def html(*entries):
    rows='\n'.join(json.dumps(x,separators=(',',':'),ensure_ascii=False) for x in entries)
    return '<script>self.__next_f.push('+json.dumps([1,rows])+')</script>'

def fixture(deck, leader='op99-001_p1.png'):
    return dict(deckId='fake',author='架空',rank=1,thumbnailUrl='https://invalid.example/'+leader,
                deckCards=[dict(cardNumber=f'OP98-{i:03d}',cardCount=4) for i in range(1,13)]
                + [dict(cardNumber='OP98-099',cardCount=2)])

class RegistryTests(unittest.TestCase):
    def test_historical_lowercase_leader(self):
        deck=official_rows(html(fixture('fake')))[('架空',1)]
        self.assertEqual(deck['OP99-001'],1)
        self.assertEqual(sum(deck.values()),51)

    def test_missing_leader(self):
        with self.assertRaises(ValueError):
            official_rows(html(fixture('fake','photo.jpg')))

    def test_broken_main(self):
        deck=fixture('fake')
        deck['deckCards'].pop()
        with self.assertRaises(ValueError):
            official_rows(html(deck))

    def test_unicode_alias_no_loose_substring(self):
        self.assertEqual(norm('タッツー'),norm('たっつー'))
        self.assertNotEqual(norm('ツー'),norm('たっつー'))

if __name__=='__main__':
    unittest.main()
