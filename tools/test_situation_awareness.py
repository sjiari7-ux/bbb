import sqlite3
import tempfile
import unittest
from pathlib import Path

from tools.intelligence_store import record_snapshot
from tools.situation_awareness import build_situation_awareness


class SituationAwarenessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.sqlite3"

    def tearDown(self):
        self.tmp.cleanup()

    def snapshot(self, at, prices=None, **extra):
        data = {"updated": at, "prices": prices if prices is not None else {"iron": 10},
                "countries": [], "alliances": [], "battles": [], "errors": {},
                "analytics": {"quality": {"status": "OK"}}}
        data.update(extra)
        return data

    def test_first_snapshot_has_no_fabricated_market_change(self):
        data = self.snapshot(1_800_000_000)
        record_snapshot(data, self.db)
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertEqual(result["market"]["previous_snapshot_at"], None)
        self.assertEqual(result["event_count"], 0)

    def test_market_price_increase_detected(self):
        first = self.snapshot(1_800_000_000)
        record_snapshot(first, self.db)
        second = self.snapshot(1_800_003_600, {"iron": 12})
        result = build_situation_awareness(second, self.db, now=1_800_003_600)
        event = next(x for x in result["recent_events"] if x["event_type"] == "market_price_change")
        self.assertIn("increased", event["title"])
        self.assertEqual(event["evidence"][0]["change_pct"], 20.0)

    def test_market_price_decrease_detected(self):
        record_snapshot(self.snapshot(1_800_000_000), self.db)
        result = build_situation_awareness(self.snapshot(1_800_003_600, {"iron": 8}), self.db, now=1_800_003_600)
        event = next(x for x in result["recent_events"] if x["event_type"] == "market_price_change")
        self.assertIn("decreased", event["title"])
        self.assertEqual(event["evidence"][0]["change_pct"], -20.0)

    def test_small_market_move_does_not_alert(self):
        record_snapshot(self.snapshot(1_800_000_000), self.db)
        result = build_situation_awareness(self.snapshot(1_800_003_600, {"iron": 10.1}), self.db, now=1_800_003_600)
        self.assertEqual(result["event_count"], 0)

    def test_missing_historical_snapshot_is_unknown_not_zero(self):
        result = build_situation_awareness(self.snapshot(1_800_000_000), self.db, now=1_800_000_000)
        self.assertIsNone(result["market"]["previous_snapshot_at"])
        self.assertEqual(result["market"]["status"], "AVAILABLE")

    def test_stale_snapshot_warning(self):
        data = self.snapshot(1_800_000_000)
        result = build_situation_awareness(data, self.db, now=1_800_010_000)
        self.assertTrue(any(e["event_type"] == "data_quality" for e in result["recent_events"]))
        self.assertEqual(result["status"], "WARNING")

    def test_partial_military_coverage_warning(self):
        data = self.snapshot(1_800_000_000)
        data["analytics"]["military"] = {"status": "AVAILABLE", "coverage": "PARTIAL"}
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertTrue(any(e["category"] == "military_coverage" for e in result["threats"]))

    def test_missing_country_and_alliance_data_marked_unknown(self):
        data = {"updated": 1_800_000_000, "prices": {}, "analytics": {}}
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertEqual(result["data_coverage"]["countries"], "UNKNOWN")
        self.assertEqual(result["data_coverage"]["alliances"], "UNKNOWN")

    def test_collection_errors_create_data_quality_event(self):
        data = self.snapshot(1_800_000_000, errors={"countries": "timeout"})
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertTrue(any(e["event_type"] == "collection_warning" for e in result["recent_events"]))

    def test_duplicate_event_prevention(self):
        record_snapshot(self.snapshot(1_800_000_000), self.db)
        data = self.snapshot(1_800_003_600, {"iron": 12})
        first = build_situation_awareness(data, self.db, now=1_800_003_600)
        second = build_situation_awareness(data, self.db, now=1_800_003_600)
        with sqlite3.connect(self.db) as conn:
            count = conn.execute("SELECT COUNT(*) FROM situation_events").fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(first["event_count"], second["event_count"])

    def test_database_integrity_and_existing_records_preserved(self):
        record_snapshot(self.snapshot(1_800_000_000), self.db)
        with sqlite3.connect(self.db) as conn:
            before = conn.execute("SELECT COUNT(*) FROM price_snapshots").fetchone()[0]
        build_situation_awareness(self.snapshot(1_800_003_600, {"iron": 12}), self.db, now=1_800_003_600)
        with sqlite3.connect(self.db) as conn:
            after = conn.execute("SELECT COUNT(*) FROM price_snapshots").fetchone()[0]
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        self.assertEqual(before, after)
        self.assertEqual(integrity, "ok")

    def test_opportunities_reuse_existing_strategy_engine(self):
        data = self.snapshot(1_800_000_000)
        data["analytics"]["strategy"] = {"opportunity_radar": [{"title": "Existing opportunity", "reason": "Evidence exists"}]}
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertEqual(result["opportunities"][0]["title"], "Existing opportunity")


    def test_country_change_uses_previous_archived_daily_snapshot(self):
        first = self.snapshot(1_800_000_000)
        first["countries"] = [{"_id": "c1", "name": "Example", "money": 100}]
        record_snapshot(first, self.db)
        second = self.snapshot(1_800_086_400)
        second["countries"] = [{"_id": "c1", "name": "Example", "money": 125}]
        result = build_situation_awareness(second, self.db, now=1_800_086_400)
        self.assertTrue(any(e["event_type"] == "country_change" for e in result["recent_events"]))

    def test_alliance_metric_change_uses_daily_history(self):
        first = self.snapshot(1_800_000_000)
        first["alliances"] = [{"_id": "a1", "name": "Alliance One", "membersCount": 10}]
        record_snapshot(first, self.db)
        second = self.snapshot(1_800_086_400)
        second["alliances"] = [{"_id": "a1", "name": "Alliance One", "membersCount": 12}]
        result = build_situation_awareness(second, self.db, now=1_800_086_400)
        self.assertTrue(any(e["event_type"] == "alliance_change" for e in result["recent_events"]))

    def test_battle_round_change_uses_archived_battle_summary(self):
        first = self.snapshot(1_800_000_000)
        first["battles"] = [{"_id": "b1", "type": "war", "isActive": True,
                             "currentRound": {"number": 1, "isActive": True,
                                              "attacker": {"points": 10}, "defender": {"points": 8}}}]
        record_snapshot(first, self.db)
        second = self.snapshot(1_800_086_400)
        second["battles"] = [{"_id": "b1", "type": "war", "isActive": True,
                              "currentRound": {"number": 2, "isActive": True,
                                               "attacker": {"points": 14}, "defender": {"points": 8}}}]
        result = build_situation_awareness(second, self.db, now=1_800_086_400)
        self.assertTrue(any(e["event_type"] == "battle_change" for e in result["recent_events"]))

    def test_event_confidence_is_bounded(self):
        data = self.snapshot(1_800_000_000, errors={"countries": "timeout"})
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertTrue(all(0 <= e["confidence"] <= 1 for e in result["recent_events"]))

    def test_economy_warning_is_not_mislabeled_as_proven_instability(self):
        data = self.snapshot(1_800_000_000)
        data["analytics"]["economy_intelligence"] = {"status": "WARNING", "error": "input unavailable"}
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        warning = next(e for e in result["threats"] if e["category"] == "economic_data_warning")
        self.assertIn("not proof of economic instability", warning["description"])

    def test_reuses_update15_validated_strategic_context(self):
        data = self.snapshot(1_800_000_000)
        data["analytics"]["ai_intelligence"] = {
            "version": "15.0.0", "status": "READY", "confidence": {"score": .88, "label": "high"},
            "strategic_context": {"validation": {"status": "VALID", "errors": []},
                                  "engine_status": {"military": "AVAILABLE"},
                                  "signals": {"battle_coverage": "COMPLETE"}}}
        result = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertTrue(result["update15_context"]["reused"])
        self.assertEqual(result["update15_context"]["confidence"], .88)
        self.assertEqual(result["update15_context"]["engine_version"], "15.0.0")

    def test_update15_ai_core_remains_untouched_and_compatible(self):
        from tools.ai_core import build_ai_intelligence
        data = self.snapshot(1_800_000_000)
        data["analytics"]["military"] = {"coverage": "PARTIAL"}
        legacy = build_ai_intelligence(data, now=1_800_000_000)
        current = build_situation_awareness(data, self.db, now=1_800_000_000)
        self.assertEqual(legacy["version"], "15.0.0")
        self.assertEqual(current["version"], "16.0.0")
        self.assertEqual(legacy["safety"]["mode"], "read_only_advisory")

    def test_alert_is_resolved_when_condition_disappears(self):
        stale = self.snapshot(1_800_000_000)
        build_situation_awareness(stale, self.db, now=1_800_010_000)
        fresh = self.snapshot(1_800_010_000)
        result = build_situation_awareness(fresh, self.db, now=1_800_010_000)
        with sqlite3.connect(self.db) as conn:
            statuses = [r[0] for r in conn.execute("SELECT status FROM situation_events WHERE event_type='data_quality'")]
        self.assertIn("RESOLVED", statuses)
        self.assertEqual(result["active_event_count"], 0)

    def test_read_only_advisory_safety(self):
        result = build_situation_awareness(self.snapshot(1_800_000_000), self.db, now=1_800_000_000)
        self.assertEqual(result["safety"]["mode"], "read_only_advisory")
        self.assertFalse(result["safety"]["game_actions_executed"])
        self.assertFalse(result["safety"]["dev_server_data_used"])


if __name__ == "__main__":
    unittest.main()
