import unittest

from render_public_lists import Lists, normalized


class PublicListTest(unittest.TestCase):
    def test_extracts_clean_identity_and_card_counts(self):
        p = Lists()
        p.feed('<div class="decklist-toggle">2nd Example</div>'
               '<div class="decklist" data-id="2"><div class="decklist-card" '
               'data-count="1" data-id="OP01-001"></div></div>')
        self.assertEqual(p.rows, [(2, "Example", [("OP01-001", 1)])])

    def test_incomplete_or_duplicate_code_is_not_assumed_truth(self):
        cat = {"OP01-001": {"kind": "Leader"}}
        self.assertIsNone(normalized([("OP01-001", 1)], cat))
        self.assertIsNone(normalized([("OP01-001", 1), ("OP01-001", 50)], cat))


if __name__ == "__main__":
    unittest.main()
