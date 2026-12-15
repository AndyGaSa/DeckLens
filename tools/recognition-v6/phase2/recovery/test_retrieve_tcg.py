import unittest
from retrieve_tcg import map_requests


class EditionMapping(unittest.TestCase):
    def setUp(self):
        self.gap=dict(print_key="OP01-001_pr1",code="OP01-001",source_url="https://optcgapi.com/media/static/Card_Images/OP01-001_pr1.jpg")
        self.meta=dict(card_image_id="OP01-001_pr1",card_set_id="OP01-001",card_name="Luffy (Offline Regional 2025)",card_image=None)
        self.product=dict(productId=1,name="Luffy (Offline Regional 2025)",imageUrl="https://tcgplayer-cdn.tcgplayer.com/product/1_200w.jpg",url="https://www.tcgplayer.com/product/1",
                          extendedData=[dict(name="Number",value="OP01-001")])

    def pick(self,*products,meta=None):
        return next(map_requests([self.gap],meta or [self.meta],products))

    def test_exact_print_mapping(self):
        self.assertEqual(self.pick(self.product)["product_id"],1)

    def test_not_same_edition(self):
        p={**self.product,"name":"Luffy (Online Regional 2025)"}
        self.assertEqual(self.pick(p)["status"],"no_unique_exact_edition")

    def test_not_same_code(self):
        p={**self.product,"extendedData":[dict(name="Number",value="OP01-002")]}
        self.assertEqual(self.pick(p)["status"],"no_unique_exact_edition")

    def test_multiple_products_fail_closed(self):
        self.assertEqual(self.pick(self.product,{**self.product,"productId":2})["status"],"no_unique_exact_edition")


if __name__=="__main__":
    unittest.main()
