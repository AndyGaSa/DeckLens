import json
import unittest
from check_registration import official_rows, verify


def record(n=50):
    d=dict(deckId="example",author="alias local",rank=1,thumbnailUrl="OP01-001_p1.png",
           deckCards=[{"cardNumber":f"OP01-{i+2:03d}","cardCount":n//2} for i in range(2)])
    return "<script>self.__next_f.push("+json.dumps([1,"block:"+json.dumps(d,separators=(",",":"))])+")</script>"


class TestRegistration(unittest.TestCase):
    def test_exact_and_reject_mismatch(self):
        official=official_rows(record())
        maps=[dict(alias="new-photo",author="alias local",rank=1)]
        want={"OP01-001":1,"OP01-002":25,"OP01-003":25}
        matched=verify([dict(id="new-photo",expected=want)],maps,official)
        self.assertTrue(matched[0]["verified_official_reference"])
        want["OP01-002"]=24
        self.assertEqual(verify([dict(id="new-photo",expected=want)],maps,official)[0]["different_codes"],1)

    def test_invalid_registration(self):
        with self.assertRaises(ValueError):
            official_rows(record(48))


if __name__=="__main__":
    unittest.main()
