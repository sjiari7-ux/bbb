import unittest
from tools.ai_core import build_ai_intelligence, build_context, validate_inputs


class AIIntelligenceCoreTests(unittest.TestCase):
    def test_fresh_snapshot_builds_context_and_confidence(self):
        now = 1_800_000_000
        data = {"updated": now, "prices": {"iron": 12}, "countries": [{"_id": "c1"}],
                "alliances": [], "users": [], "citizens": [], "battles": [], "errors": {},
                "analytics": {"quality": {"status": "OK"},
                              "economic_optimizer": {"status": "ok", "optimization": {"status": "ok", "recommendation": "Review allocation"}},
                              "military": {"status": "AVAILABLE"},
                              "strategy": {"priorities": []}}}
        result = build_ai_intelligence(data, now=now)
        self.assertEqual(result["status"], "READY")
        self.assertEqual(result["strategic_context"]["observed_counts"]["prices"], 1)
        self.assertTrue(result["recommendations"])
        self.assertIn("evidence", result["recommendations"][0])
        self.assertEqual(result["safety"]["mode"], "read_only_advisory")

    def test_stale_snapshot_is_limited_and_warns(self):
        now = 1_800_000_000
        result = build_ai_intelligence({"updated": now - 9000, "analytics": {}, "errors": {}}, now=now)
        self.assertEqual(result["status"], "LIMITED")
        self.assertIn("snapshot_stale", result["validation"]["errors"])
        self.assertEqual(result["recommendations"][0]["category"], "data_integrity")

    def test_missing_values_remain_unknown(self):
        context = build_context({"updated": 1, "analytics": {}})
        self.assertIsNone(context["observed_counts"]["prices"])
        self.assertEqual(context["engine_status"]["military"], "UNKNOWN")

    def test_no_external_model_or_game_actions(self):
        result = build_ai_intelligence({"updated": 1_800_000_000, "analytics": {}, "errors": {}}, now=1_800_000_000)
        self.assertFalse(result["safety"]["external_model_used"])
        self.assertFalse(result["safety"]["game_actions_executed"])
        self.assertFalse(result["safety"]["dev_server_data_used"])

    def test_bad_input_is_safe(self):
        result = build_ai_intelligence(None, now=1_800_000_000)
        self.assertEqual(result["status"], "LIMITED")
        self.assertIn("snapshot_missing_or_not_object", result["validation"]["errors"])


if __name__ == "__main__":
    unittest.main()
