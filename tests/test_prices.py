import unittest
from unittest.mock import patch

import prices


class PriceTests(unittest.TestCase):
    def test_lowest_valid_market_price_per_code(self):
        rows = [{"card_set_id": "OP01-077", "market_price": value}
                for value in (None, "NaN", "", -1, 0, "0.435", 1.99)]
        self.assertEqual(prices.minimums(rows), {"OP01-077": 44})

    @patch.dict(prices._cache, clear=True)
    def test_partial_sources_cached(self):
        data = {"allSetCards": {"OP01-077": 43}, "allSTCards": {},
                "allPromos": {"OP01-077": 90}}
        with patch.object(prices, "_load", side_effect=data.get) as load:
            for _ in range(2):
                self.assertEqual(prices.market(), {
                    "cents": {"OP01-077": 43}, "partial": True})
            self.assertEqual(load.call_count, 3)
