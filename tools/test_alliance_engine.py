import unittest
from tools.alliance_engine import analyze_alliances


class AllianceIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.alliance = {
            "_id": "a1", "name": "Alpha", "tag": "A", "leader": "p1",
            "memberCountries": [
                {"country": "c1", "suspended": False},
                {"country": "c2", "suspended": True},
            ],
            "currentDevelopment": 12.5, "averageDevelopment": 10.0,
            "rankings": {
                "alliancePopulation": {"value": 200, "rank": 1, "tier": "master"},
                "allianceWeeklyDamages": {"value": 500, "rank": 2},
                "allianceDamages": {"value": 900, "rank": 3},
                "allianceDevelopment": {"value": 12, "rank": 4},
                "allianceWeeklyDamagesPerCitizen": {"value": 2.5},
            },
        }

    def test_summary_and_member_country_names(self):
        result = analyze_alliances([self.alliance], countries=[{"_id": "c1", "name": "Morocco"}])
        row = result["alliance_details"][0]
        self.assertEqual(row["active_member_countries"], 1)
        self.assertEqual(row["suspended_member_countries"], 1)
        self.assertEqual(row["member_country_names"], ["Morocco"])
        self.assertEqual(result["top_by_reported_population"][0]["values"]["population"], 200)

    def test_daily_history_delta(self):
        history = {"a1": [{"day": "2026-12-03", "values": {
            "rankings.alliancePopulation.value": 150,
            "rankings.allianceWeeklyDamages.value": 400,
            "rankings.allianceDevelopment.value": 10,
        }}]}
        result = analyze_alliances([self.alliance], history)
        row = result["alliance_details"][0]
        self.assertTrue(row["history"]["baseline_available"])
        self.assertEqual(row["history"]["changes"]["population"]["delta"], 50)
        self.assertEqual(row["history"]["changes"]["weekly_damages"]["delta"], 100)
        self.assertEqual(result["alliances_with_history"], 1)

    def test_no_history_is_explicit(self):
        result = analyze_alliances([self.alliance])
        history = result["alliance_details"][0]["history"]
        self.assertFalse(history["baseline_available"])
        self.assertIsNone(history["changes"]["population"]["delta"])

    def test_invalid_alliance_input_is_safe(self):
        result = analyze_alliances(None)
        self.assertEqual(result["alliances_observed"], 0)
        self.assertEqual(result["alliance_details"], [])


if __name__ == "__main__":
    unittest.main()
