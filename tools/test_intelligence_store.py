import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.intelligence_store import get_entity_history, get_price_history, record_snapshot


class IntelligenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.sqlite3"

    def tearDown(self):
        self.tmp.cleanup()

    def test_records_prices_and_entity_summaries(self):
        data = {
            "updated": 1_800_000_000,
            "prices": {"iron": 2.5, "bad": -1, "invalid": "x"},
            "users": [{"_id": "p1", "username": "Player", "leveling": {"level": 4, "totalXp": 99}}],
            "countries": [{"_id": "c1", "name": "Morocco", "money": 100,
                           "rankings": {"countryWealth": {"value": 120}, "countryDevelopment": {"value": 12}}}],
            "alliances": [{"_id": "a1", "name": "Alliance", "currentDevelopment": 5,
                           "rankings": {"alliancePopulation": {"value": 40, "rank": 2},
                                        "allianceWeeklyDamages": {"value": 12, "rank": 3}}}],
            "battles": {"items": [{"_id": "b1", "isActive": True}]},
            "errors": {},
        }
        result = record_snapshot(data, self.db)
        self.assertEqual(result["status"], "HEALTHY")
        self.assertEqual(result["stored_prices"], 1)
        self.assertEqual(result["stored_entities"], 4)
        self.assertEqual(get_price_history("iron", self.db), [{"t": 1_800_000_000, "price": 2.5}])
        history = get_entity_history("country", "c1", self.db)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["values"]["rankings.countryWealth.value"], 120)
        alliance_history = get_entity_history("alliance", "a1", self.db)
        self.assertEqual(alliance_history[0]["values"]["rankings.alliancePopulation.value"], 40)
        self.assertEqual(alliance_history[0]["values"]["rankings.allianceWeeklyDamages.rank"], 3)

    def test_company_economy_is_archived_daily(self):
        data = {
            "updated": 1_800_000_000, "prices": {"iron": 2}, "errors": {},
            "analytics": {"economy_intelligence": {"company_comparison": [{
                "company_id": "co1", "name": "Steel Mill", "item_code": "steel",
                "contribution_after_payroll_per_hour": 12.5, "production_points_per_hour": 20,
                "employee_count": 2, "employee_capacity": 3,
                "net_profit_status": "not_calculable_missing_accounting_inputs"
            }]}}
        }
        record_snapshot(data, self.db)
        history = get_entity_history("company_economy", "co1", self.db)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["values"]["contribution_after_payroll_per_hour"], 12.5)
        self.assertEqual(history[0]["values"]["net_profit_status"], "not_calculable_missing_accounting_inputs")

    def test_employee_economy_is_archived_daily(self):
        data = {"updated": 1_800_000_000, "prices": {"iron": 2}, "errors": {},
                "analytics": {"economy_intelligence": {"employee_comparison": [{
                    "employee_id": "emp1", "name": "Worker", "company_id": "co1",
                    "production_stat": 8, "luck": 2, "responsibility": 3, "happiness": 90,
                    "estimated_production_points_per_hour": 10, "estimated_wage_per_hour": 2,
                    "contribution_before_shared_costs_per_hour": 5, "status": "partial_contribution_proxy"
                }]}}}
        record_snapshot(data, self.db)
        history = get_entity_history("employee_economy", "emp1", self.db)
        self.assertEqual(history[0]["values"]["production_stat"], 8)
        self.assertEqual(history[0]["values"]["contribution_before_shared_costs_per_hour"], 5)

    def test_ranking_rows_are_archived_for_historical_comparison(self):
        data = {"updated": 1_800_000_000, "prices": {"iron": 2}, "errors": {},
                "rankings": {"userDamages": {"items": [{"user": "u1", "rank": 4, "value": 1000, "tier": "gold"}]}}}
        record_snapshot(data, self.db)
        history = get_entity_history("ranking_userDamages", "u1", self.db)
        self.assertEqual(history[0]["values"]["rank"], 4)
        self.assertEqual(history[0]["values"]["value"], 1000)

    def test_same_timestamp_is_idempotent(self):
        data = {"updated": 100, "prices": {"iron": 2}, "errors": {}}
        record_snapshot(data, self.db)
        record_snapshot({**data, "prices": {"iron": 3}}, self.db)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM price_snapshots").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT price FROM price_snapshots").fetchone()[0], 3)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM collection_runs").fetchone()[0], 1)

    def test_entity_rows_update_once_per_day(self):
        data = {"updated": 1_800_000_000, "prices": {"iron": 2}, "users": [{"_id": "p1", "username": "A"}], "errors": {}}
        record_snapshot(data, self.db)
        later = {**data, "updated": 1_800_000_100, "users": [{"_id": "p1", "username": "B"}]}
        record_snapshot(later, self.db)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM entity_snapshots").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT name FROM entity_snapshots").fetchone()[0], "B")

    def test_battle_archive_stores_compact_current_round_summary(self):
        data = {
            "updated": 1_800_000_000,
            "prices": {"iron": 2},
            "battles": {"items": [{
                "_id": "b1", "type": "war", "isActive": True,
                "attacker": {"country": "c1", "region": "r1", "damages": 0},
                "defender": {"country": "c2", "region": "r2"},
                "currentRound": {"number": 2, "attacker": {"country": "c1", "damages": 120, "hitCount": 4},
                                 "defender": {"country": "c2", "damages": 80, "hitCount": 3}},
            }]},
            "errors": {},
        }
        record_snapshot(data, self.db)
        history = get_entity_history("battle", "b1", self.db)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["values"]["currentRound"]["attacker"]["damages"], 120)
        self.assertNotIn("lastHits", history[0]["values"]["currentRound"]["attacker"])

    def test_api_errors_mark_run_warning(self):
        result = record_snapshot({"updated": 100, "prices": {"iron": 1}, "errors": {"sampleEndpoint": "404"}}, self.db)
        self.assertEqual(result["status"], "WARNING")

    def test_missing_prices_mark_run_failed(self):
        result = record_snapshot({"updated": 100, "prices": {}, "errors": {}}, self.db)
        self.assertEqual(result["status"], "FAILED")


if __name__ == "__main__":
    unittest.main()
