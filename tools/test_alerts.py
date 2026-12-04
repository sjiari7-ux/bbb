import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import alerts


class MarketSignalTests(unittest.TestCase):
    def test_auto_signal_uses_historical_range(self):
        cfg = {"enabled": True, "pos_low": 0.15, "pos_high": 0.85,
               "min_points": 12, "min_range_pct": 3}
        self.assertEqual(alerts.auto_signal([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 50, 60], 10, cfg)[0], "buy")
        self.assertEqual(alerts.auto_signal([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 50, 60], 100, cfg)[0], "sell")

    def test_evaluate_detects_automatic_buy_opportunity(self):
        cfg = {
            "auto": {"enabled": True, "pos_low": .15, "pos_high": .85,
                     "min_points": 12, "min_range_pct": 3},
            "buy_below": {}, "sell_above": {}, "cooldown_hours": 12, "only_items": []
        }
        history = [{"prices": {"iron": value}} for value in
                   [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 50, 60]]
        active = alerts.evaluate({"iron": 10}, history, cfg)
        self.assertIn("auto:iron:buy", active)

    def test_manual_thresholds_are_evaluated(self):
        cfg = {
            "auto": {"enabled": False, "pos_low": .15, "pos_high": .85, "min_points": 12, "min_range_pct": 3},
            "buy_below": {"iron": 4.5}, "sell_above": {"oil": 8.0},
            "cooldown_hours": 12, "only_items": []
        }
        active = alerts.evaluate({"iron": 4.0, "oil": 9.0}, [], cfg)
        self.assertIn("buy_below:iron", active)
        self.assertIn("sell_above:oil", active)

    def test_state_prevents_duplicates_and_respects_cooldown(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_file, state_file = Path(td) / "alerts.json", Path(td) / "alerts_state.json"
            cfg_file.write_text(json.dumps({
                "auto": {"enabled": False}, "buy_below": {"iron": 5},
                "sell_above": {}, "cooldown_hours": 12, "only_items": []
            }))
            state_file.write_text("{}")
            with patch.object(alerts, "CFG_FILE", cfg_file), patch.object(alerts, "STATE_FILE", state_file):
                first, _ = alerts.run({"iron": 4}, [], now=1000)
                second, _ = alerts.run({"iron": 4}, [], now=2000)
                self.assertEqual(len(first), 1)
                self.assertEqual(second, [])

                # Once the condition clears, it becomes inactive but retains its timestamp.
                alerts.run({"iron": 6}, [], now=3000)
                before_cooldown, _ = alerts.run({"iron": 4}, [], now=1000 + 11 * 3600)
                after_cooldown, _ = alerts.run({"iron": 4}, [], now=1000 + 12 * 3600)
                self.assertEqual(before_cooldown, [])
                self.assertEqual(len(after_cooldown), 1)


if __name__ == "__main__":
    unittest.main()
