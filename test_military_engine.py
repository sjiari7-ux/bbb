import unittest

from military_engine import analyze_military


class MilitaryEngineTests(unittest.TestCase):
    def test_active_battles_use_current_round_stats_and_resolve_countries(self):
        battles = {"items": [{
            "_id": "b1",
            "type": "war",
            "isActive": True,
            "createdAt": "2026-12-04T10:00:00Z",
            "updatedAt": "2026-12-04T10:05:00Z",
            "currentRound": {
                "number": 2,
                "isActive": True,
                "attacker": {"country": "c1", "damages": 1200, "hitCount": 30, "points": 4,
                             "lastHits": [{"hitAt": "2026-12-04T10:04:00Z"}]},
                "defender": {"country": "c2", "damages": 800, "hitCount": 20, "points": 2,
                             "lastHits": [{"hitAt": "2026-12-04T10:03:00Z"}]},
            },
            "attacker": {"country": "c1", "region": "r1", "damages": 0, "hitCount": 99},
            "defender": {"country": "c2", "region": "r2", "damages": 0, "hitCount": 88},
        }]}
        countries = [{"_id": "c1", "name": "Alpha"}, {"_id": "c2", "name": "Beta"}]
        result = analyze_military(battles, countries, now=100)
        self.assertEqual(result["active_battles_observed"], 1)
        self.assertEqual(result["observed_damage_total"], 2000)
        self.assertEqual(result["observed_hit_total"], 50)
        battle = result["top_active_battles"][0]
        self.assertEqual(battle["attacker"]["country"], "Alpha")
        self.assertEqual(battle["round_number"], 2)
        self.assertEqual(battle["last_observed_hit_at"], 1796378640)
        self.assertEqual(result["status"], "AVAILABLE")

    def test_cursor_marks_results_as_partial(self):
        result = analyze_military({"items": [{"_id": "b", "isActive": True}], "nextCursor": "next"})
        self.assertEqual(result["status"], "PARTIAL")
        self.assertTrue(result["cursor_available"])

    def test_inactive_battles_are_not_counted(self):
        result = analyze_military({"items": [{"_id": "b", "isActive": False}]})
        self.assertEqual(result["active_battles_observed"], 0)
        self.assertEqual(result["status"], "NO_ACTIVE_BATTLES")

    def test_invalid_or_missing_stats_remain_unknown(self):
        result = analyze_military({"items": [{
            "_id": "b", "isActive": True,
            "attacker": {"country": "c1", "damages": "unknown"},
            "defender": {"country": "c2"},
        }]})
        self.assertIsNone(result["observed_damage_total"])
        self.assertIsNone(result["observed_hit_total"])
        self.assertIsNone(result["top_active_battles"][0]["observed_damage"])

    def test_country_damage_rankings_use_api_values(self):
        result = analyze_military({"items": []}, [
            {"_id": "a", "name": "A", "rankings": {"weeklyCountryDamages": {"value": 100, "rank": 1}}},
            {"_id": "b", "name": "B", "rankings": {"countryDamages": {"value": 500, "rank": 2}}},
        ])
        self.assertEqual(result["country_damage_rankings"][0]["weekly_damage"], 100)
        self.assertEqual(result["country_damage_rankings"][1]["total_damage"], 500)


if __name__ == "__main__":
    unittest.main()
