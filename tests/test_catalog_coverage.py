import importlib.util
from pathlib import Path
import unittest


def tool():
    p = Path(__file__).resolve().parents[1] / "tools" / "recognition-v2" / "catalog_coverage.py"
    spec = importlib.util.spec_from_file_location("catalog_coverage", p)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.tool = tool()

    def test_extract_codes_and_alt_prints_without_guessing_from_names(self):
        actual = self.tool.official_prints("""
            <img src="../images/cardlist/card/op17-054_p2.png?2026" alt="Alternate">
            <img data-src="/images/cardlist/card/P-091.jpg">
            <a href="/news/OP17-009.png">not an official card asset</a>
        """)
        self.assertEqual(actual, {"OP17-054_p2", "P-091"})

    def test_do_not_claim_upstream_art_language(self):
        self.assertEqual(self.tool.locale_from_reference("OP17-054",
            {"url": "https://optcgapi.com/media/static/Card_Images/OP17-054.jpg"}), "UNKNOWN")
        self.assertEqual(self.tool.locale_from_reference("OP17-054_p2_jp", {}), "JP")

    def test_regional_assets_do_not_imply_other_print_is_present(self):
        result = self.tool.official_gaps({"P-091", "OP01-007", "OP01-007_p1"},
            {"OP01-007"}, {"OP01-007"}, set(), {"OP01-007_p1"})
        self.assertEqual(result["codes_without_any_same_locale_recognized_print"], ["P-091"])
        self.assertEqual(result["missing_same_locale_recognition"], ["OP01-007", "P-091"])
