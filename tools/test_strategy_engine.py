import unittest
from tools.strategy_engine import build_strategy, compare_decisions, simulate_trade


class StrategyEngineTests(unittest.TestCase):
    def test_market_opportunity_requires_fresh_two_sided_book_and_depth(self):
        data = {"updated": 1000}
        analytics = {"order_book": {"items_observed": 1, "items": {
            "steel": {"best_bid": 10, "best_ask": 10.05, "spread_pct": 0.499,
                      "visible_order_count": 6, "quote_age_seconds": 120, "coverage": "both_sides"}}}}
        result = build_strategy(data, analytics, now=1100)
        self.assertEqual(result["opportunity_radar"][0]["target"], "steel")

    def test_unknown_quote_age_does_not_qualify_as_opportunity(self):
        analytics = {"order_book": {"items": {"steel": {
            "best_bid": 10, "best_ask": 10.05, "spread_pct": 0.499,
            "visible_order_count": 6, "coverage": "both_sides"}}}}
        result = build_strategy({}, analytics, now=100)
        self.assertFalse(any(x.get("target") == "steel" for x in result["opportunity_radar"]))

    def test_partial_battles_are_risk_not_complete_coverage(self):
        result = build_strategy({}, {"military": {"status": "PARTIAL", "cursor_available": True,
                                                   "active_battles_observed": 3}}, now=100)
        self.assertTrue(any(x["title"] == "Battle list is partial" for x in result["risk_radar"]))

    def test_wide_spread_and_one_sided_books_are_risks(self):
        analytics = {"order_book": {"items": {
            "grain": {"best_bid": 1, "best_ask": 1.2, "spread_pct": 18.18,
                      "visible_order_count": 2, "coverage": "buy_only"}}}}
        result = build_strategy({}, analytics)
        titles = [x["title"] for x in result["risk_radar"]]
        self.assertTrue(any("Wide visible spread" in x for x in titles))
        self.assertTrue(any("One-sided" in x for x in titles))

    def test_trade_simulator_applies_fee_to_sale_proceeds(self):
        result = simulate_trade(10, 2, 3, 5)
        self.assertAlmostEqual(result["buy_cost"], 20)
        self.assertAlmostEqual(result["net_revenue"], 28.5)
        self.assertAlmostEqual(result["net_profit"], 8.5)

    def test_trade_simulator_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            simulate_trade(0, 1, 2, 0)
        with self.assertRaises(ValueError):
            simulate_trade(1, 1, 2, 100)

    def test_decision_comparator_ignores_missing_or_invalid_profit(self):
        result = compare_decisions([{"name": "A", "net_profit": 3}, {"name": "B"},
                                    {"name": "C", "net_profit": 7}])
        self.assertEqual(result["best_by_supplied_net_profit"]["name"], "C")
        self.assertEqual(len(result["options"]), 2)

    def test_quality_warnings_become_priorities_and_risks(self):
        result = build_strategy({}, {"quality": {"status": "warning", "warnings": ["history too short"]}})
        self.assertEqual(result["what_to_do_today"][0]["category"], "data")
        self.assertTrue(any("history too short" in x["detail"] for x in result["risk_radar"]))

    def test_empty_input_has_safe_fallback(self):
        result = build_strategy(None, None)
        self.assertTrue(result["what_to_do_today"])
        self.assertTrue(result["opportunity_radar"])


if __name__ == "__main__":
    unittest.main()
