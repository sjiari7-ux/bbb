import unittest
from tools.alliance_engine import analyze_alliances
from tools.country_engine import analyze_countries
from tools.player_engine import analyze_players, build_player_snapshot
from tools.recommendation_engine import build_recommendations
from tools.scoring import percentile_scores


class IntelligenceEngineTests(unittest.TestCase):
    def test_percentile_scores_handles_ties_and_invalid_values(self):
        result = percentile_scores([
            {"id": "a", "value": 10}, {"id": "b", "value": 10},
            {"id": "c", "value": 5}, {"id": "d", "value": None},
        ], "value")
        self.assertEqual(result["a"], result["b"])
        self.assertGreater(result["a"], result["c"])
        self.assertNotIn("d", result)

    def test_player_summary_uses_cached_records(self):
        result = analyze_players({
            "p1": {"_id": "p1", "username": "A", "leveling.level": 10, "country": "ma", "isActive": True, "_ts": 800000},
            "p2": {"_id": "p2", "username": "B", "leveling.level": 2, "country": "ma", "_ts": 1},
        }, [{"_id": "p1"}, {"_id": "p2"}], now=800000)
        self.assertEqual(result["cached_players"], 2)
        self.assertEqual(result["top_level_players"][0]["name"], "A")
        self.assertEqual(result["seen_in_last_7d"], 1)
        self.assertEqual(result["median_level"], 6)

    def test_player_growth_compares_latest_valid_snapshots(self):
        snapshots = [
            {"t": 1000, "u": {"p1": {"n": "A", "xp": 100, "l": 2}, "p2": {"n": "B", "xp": None, "l": 1}}},
            {"t": 87400, "u": {"p1": {"n": "A", "xp": 180, "l": 3}, "p2": {"n": "B", "xp": None, "l": 1}}},
        ]
        result = analyze_players({}, [], now=90000, snapshots=snapshots)
        growth = result["growth"]
        self.assertTrue(growth["baseline_available"])
        self.assertEqual(growth["players_compared"], 2)
        self.assertEqual(growth["top_xp_growth"][0]["gain"], 80)
        self.assertEqual(growth["top_level_growth"][0]["gain"], 1)

    def test_player_snapshot_uses_citizen_cache_fields(self):
        snap = build_player_snapshot({"p1": {"_id": "p1", "username": "A", "leveling.level": 4,
                                                "leveling.totalXp": 250, "stats.damagesCount": 8}}, 1234)
        self.assertEqual(snap["t"], 1234)
        self.assertEqual(snap["u"]["p1"]["xp"], 250)
        self.assertEqual(snap["u"]["p1"]["l"], 4)

    def test_player_growth_waits_for_two_snapshots(self):
        result = analyze_players({}, [], now=100, snapshots=[{"t": 90, "u": {"p1": {"xp": 10}}}])
        self.assertFalse(result["growth"]["baseline_available"])
        self.assertEqual(result["growth"]["players_compared"], 0)

    def test_country_engine_builds_relative_index(self):
        countries = [
            {"_id": "a", "name": "A", "rankings": {"countryWealth": {"value": 100}, "countryActivePopulation": {"value": 10}}},
            {"_id": "b", "name": "B", "rankings": {"countryWealth": {"value": 50}, "countryActivePopulation": {"value": 5}}},
        ]
        result = analyze_countries(countries, [{"country": "a"}], countries[0])
        self.assertEqual(result["regions_observed"], 1)
        self.assertEqual(result["relative_index_top10"][0]["id"], "a")
        self.assertEqual(result["focus_country"]["regions_observed"], 1)

    def test_country_engine_compares_focus_country_to_archived_baseline(self):
        focus = {"_id": "ma", "name": "Morocco", "rankings": {
            "countryWealth": {"value": 150}, "countryActivePopulation": {"value": 20},
            "countryDevelopment": {"value": 9}, "weeklyCountryDamages": {"value": 40}}}
        history = [{"day": "2026-12-03", "values": {
            "rankings.countryWealth.value": 100, "rankings.countryActivePopulation.value": 18,
            "rankings.countryDevelopment.value": 8, "rankings.weeklyCountryDamages.value": 30}}]
        result = analyze_countries([focus], [], focus, history)
        trend = result["focus_country"]["trend"]
        self.assertTrue(trend["baseline_available"])
        self.assertEqual(trend["changes"]["wealth"]["delta"], 50)
        self.assertEqual(trend["changes"]["weekly_damages"]["delta"], 10)

    def test_alliance_engine_counts_active_member_countries(self):
        result = analyze_alliances([{"_id": "x", "name": "X", "memberCountries": [
            {"country": "a"}, {"country": "b", "suspended": True}
        ]}])
        self.assertEqual(result["top_by_reported_population"][0]["member_countries"], 2)
        self.assertEqual(result["top_by_reported_population"][0]["active_member_countries"], 1)

    def test_recommendations_link_to_quality_warning(self):
        result = build_recommendations({"warnings": ["history too short"]}, {}, {}, {})
        self.assertEqual(result[0]["basis"], "intelligence.quality")


if __name__ == "__main__":
    unittest.main()
