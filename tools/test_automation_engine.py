import json
import tempfile
import unittest
from pathlib import Path

from tools.automation_engine import append_report_history, build_automation, config_fingerprint
from tools.intelligence_store import record_snapshot


class AutomationEngineTests(unittest.TestCase):
    def test_config_fingerprint_is_stable_and_detects_change(self):
        self.assertEqual(config_fingerprint({"a": 1, "b": 2}), config_fingerprint({"b": 2, "a": 1}))
        self.assertNotEqual(config_fingerprint({"a": 1}), config_fingerprint({"a": 2}))

    def test_monitoring_dashboard_reports_available_and_partial_sources(self):
        data = {"updated": 1000, "prices": {"iron": 3}, "orders": {"iron": [{"price": 3}]},
                "countries": [{"_id": "c1"}], "alliances": [], "battles": {"items": [], "nextCursor": "next"},
                "rankings": {"countryWealth": []}, "analytics": {"military": {"status": "PARTIAL", "cursor_available": True}}}
        result = build_automation(data, [], now=1100, previous_config_hash="old", current_config_hash="new")
        self.assertEqual(result["monitoring"]["market_prices"]["status"], "AVAILABLE")
        self.assertEqual(result["monitoring"]["battle_activity"]["status"], "PARTIAL")
        self.assertTrue(result["configuration_change"]["changed"])
        self.assertEqual(result["delivery"], "website_dashboard_only")

    def test_active_and_new_alerts_are_exposed_without_external_delivery(self):
        result = build_automation({"updated": 1000, "prices": {"iron": 2}}, [],
                                  {"buy_below:iron": "Buy threshold reached"},
                                  [("buy_below:iron", "New threshold event")], now=1000)
        self.assertEqual(len(result["active_alerts"]), 1)
        self.assertEqual(len(result["new_alerts"]), 1)
        self.assertEqual(result["active_alerts"][0]["priority"], "high")

    def test_weekly_price_report_uses_first_and_last_snapshot(self):
        history = [
            {"t": 1000, "prices": {"iron": 10, "wood": 10}},
            {"t": 2000, "prices": {"iron": 12, "wood": 8}},
        ]
        result = build_automation({"updated": 2000, "prices": {"iron": 12}}, history, now=2000)
        weekly = result["weekly_report"]["market_price_trends"]
        self.assertEqual(weekly["status"], "AVAILABLE")
        self.assertEqual(weekly["top_risers"][0]["item_code"], "iron")
        self.assertEqual(weekly["top_fallers"][0]["item_code"], "wood")

    def test_insufficient_history_is_reported_not_guessed(self):
        result = build_automation({"updated": 2000, "prices": {"iron": 12}}, [], now=2000)
        self.assertEqual(result["weekly_report"]["market_price_trends"]["status"], "INSUFFICIENT_HISTORY")

    def test_config_change_event_is_deduplicated(self):
        data = {"updated": 1000, "prices": {"iron": 1}}
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "automation_state.json"
            first = build_automation(data, [], previous_config_hash="old", current_config_hash="new",
                                     now=1000, state_path=state)
            second = build_automation(data, [], previous_config_hash="old", current_config_hash="new",
                                      now=1100, state_path=state)
            self.assertEqual(len(first["new_change_events"]), 1)
            self.assertEqual(len(second["new_change_events"]), 0)

    def test_company_and_employee_changes_use_archived_daily_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "intel.sqlite3"
            base = {"prices": {"iron": 1}, "errors": {}, "countries": [], "alliances": [],
                    "analytics": {"economy_intelligence": {
                        "company_comparison": [{"company_id": "co1", "name": "Mill",
                            "contribution_after_payroll_per_hour": 10, "production_points_per_hour": 20}],
                        "employee_comparison": [{"employee_id": "e1", "name": "Worker",
                            "production_stat": 5, "estimated_wage_per_hour": 2}]}}}
            record_snapshot({**base, "updated": 1_800_000_000}, db)
            later = {"updated": 1_800_100_000, **base}
            later["analytics"]["economy_intelligence"]["company_comparison"][0]["contribution_after_payroll_per_hour"] = 15
            later["analytics"]["economy_intelligence"]["employee_comparison"][0]["production_stat"] = 7
            record_snapshot(later, db)
            result = build_automation(later, [], now=1_800_100_000, db_path=db)
            categories = {x["category"] for x in result["observed_change_events"]}
            self.assertIn("company_economy", categories)
            self.assertIn("employee_economy", categories)

    def test_player_ranking_changes_are_detected_from_daily_snapshots(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "intel.sqlite3"
            base = {"prices": {"iron": 1}, "errors": {}, "rankings": {"userDamages": {"items": [
                {"user": "u1", "rank": 10, "value": 100}]}}}
            record_snapshot({**base, "updated": 1_800_000_000}, db)
            later = {**base, "updated": 1_800_100_000, "rankings": {"userDamages": {"items": [
                {"user": "u1", "rank": 7, "value": 150}]}}}
            record_snapshot(later, db)
            result = build_automation(later, [], now=1_800_100_000, db_path=db)
            ranking_changes = [x for x in result["observed_change_events"] if x["category"] == "ranking"]
            self.assertEqual(len(ranking_changes), 2)
            self.assertEqual({x["metric"] for x in ranking_changes}, {"rank", "value"})

    def test_report_history_is_idempotent_per_day_and_week(self):
        automation = {"generated_at": 1000, "daily_report": {"date_utc": "2026-12-04", "data_updated": 1000},
                      "weekly_report": {"generated_at": 1000}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.json"
            first = append_report_history(automation, path, now=1000)
            second = append_report_history(automation, path, now=1001)
            stored = json.loads(path.read_text())
            self.assertEqual(first["daily_reports"], 1)
            self.assertEqual(second["daily_reports"], 1)
            self.assertEqual(len(stored["weekly"]), 1)


if __name__ == "__main__":
    unittest.main()
