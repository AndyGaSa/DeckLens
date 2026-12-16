import unittest
from datetime import date
import europe


class Europe(unittest.TestCase):
    def test_queue(self):
        rows = europe.candidates()
        self.assertEqual(len(rows), 27)
        self.assertEqual({row["handle"] for row in rows}, set(europe.PROFILES))
        self.assertEqual(len({row["reference"] for row in rows}), len(rows))
        for row in rows:
            self.assertEqual(sum(row["truth"].values()), 51)

    def test_ambiguity(self):
        candidate = dict(
            event="Regional Porto", handle="Example", date="2026-01-01", place=1
        )

        def lookup(text, handle="example", day=2, n=1):
            return europe.match(handle, date(2026, 1, day), text, [candidate] * n)

        text = "I won Porto Regionals"
        self.assertEqual(lookup(text), candidate)
        self.assertIsNone(lookup(text, n=2))
        self.assertIsNone(lookup(text, handle="other"))
        self.assertIsNone(lookup(text, day=10))
        self.assertIsNone(lookup("my friend won Porto Regionals"))
        self.assertIsNone(lookup("I won in Porto"))
        self.assertIsNone(lookup("I won Paris Regionals"))
