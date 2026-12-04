import unittest

from tools.intelligence import analyze_prices, validate_snapshot, build_intelligence


class IntelligenceTests(unittest.TestCase):
    def test_price_metrics_and_24h_change(self):
        history = [
            {"t": 100, "prices": {"iron": 10}},
            {"t": 86400 + 100, "prices": {"iron": 12}},
        ]
        result = analyze_prices({"iron": 15}, history, 2 * 86400 + 100)["iron"]
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["low"], 10)
        self.assertEqual(result["high"], 12)
        self.assertEqual(result["change_24h_pct"], 25.0)

    def test_invalid_price_is_ignored(self):
        result = analyze_prices({"iron": -1, "wood": "bad"}, [], 100)
        self.assertEqual(result, {})

    def test_quality_reports_api_errors(self):
        data = {"updated": 100, "prices": {"iron": 2}, "errors": {"regions": "404"}}
        quality = validate_snapshot(data, [{"t": 100, "prices": {"iron": 2}}], 100)
        self.assertEqual(quality["status"], "warning")
        self.assertEqual(quality["api_error_count"], 1)

    def test_missing_prices_is_error(self):
        quality = validate_snapshot({"updated": 100}, [], 100)
        self.assertEqual(quality["status"], "error")
        self.assertIn("prices missing or empty", quality["errors"])

    def test_build_output_is_json_friendly(self):
        result = build_intelligence(
            {"updated": 100, "prices": {"iron": 3}, "errors": {}},
            [{"t": 100, "prices": {"iron": 2}}],
            100,
        )
        self.assertIn("quality", result)
        self.assertIn("market", result)
        self.assertIn("iron", result["market"])


if __name__ == "__main__":
    unittest.main()
