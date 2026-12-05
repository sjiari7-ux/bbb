import unittest
from tools.market_engine import analyze_order_books


class MarketEngineTests(unittest.TestCase):
    def test_best_quotes_spread_and_depth(self):
        result = analyze_order_books({"grain": {
            "buyOrders": [{"price": 9, "quantity": 2}, {"price": 10, "quantity": 3}],
            "sellOrders": [{"price": 12, "quantity": 4}, {"price": 11, "quantity": 5}],
        }}, now=100)["items"]["grain"]
        self.assertEqual(result["best_bid"], 10)
        self.assertEqual(result["best_ask"], 11)
        self.assertEqual(result["spread"], 1)
        self.assertEqual(result["visible_buy_quantity"], 5)
        self.assertEqual(result["visible_sell_quantity"], 9)
        self.assertEqual(result["coverage"], "both_sides")

    def test_invalid_orders_are_ignored(self):
        result = analyze_order_books({"x": {"buyOrders": [
            {"price": -1, "quantity": 2}, {"price": 3, "quantity": 0}, None,
            {"price": 2, "quantity": 4}], "sellOrders": []}})["items"]["x"]
        self.assertEqual(result["buy_order_count"], 1)
        self.assertEqual(result["best_bid"], 2)
        self.assertIsNone(result["spread"])
        self.assertEqual(result["coverage"], "buy_only")

    def test_quantity_imbalance(self):
        result = analyze_order_books({"x": {
            "buyOrders": [{"price": 2, "quantity": 6}],
            "sellOrders": [{"price": 3, "quantity": 2}],
        }})["items"]["x"]
        self.assertEqual(result["quantity_imbalance_pct"], 50.0)

    def test_quote_age_from_iso_timestamp(self):
        result = analyze_order_books({"x": {
            "buyOrders": [{"price": 2, "quantity": 1, "offerAt": "1970-01-01T00:01:00Z"}],
            "sellOrders": [],
        }}, now=120)["items"]["x"]
        self.assertEqual(result["newest_quote_at"], 60)
        self.assertEqual(result["quote_age_seconds"], 60)

    def test_non_object_and_empty_input(self):
        self.assertEqual(analyze_order_books(None)["items_observed"], 0)
        result = analyze_order_books({"x": {"buyOrders": [], "sellOrders": []}})
        self.assertEqual(result["items"]["x"]["coverage"], "empty")


if __name__ == "__main__":
    unittest.main()
