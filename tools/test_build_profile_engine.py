import unittest
from tools.build_profile_engine import analyze_build_profiles


class BuildProfileTests(unittest.TestCase):
    def test_keeps_war_hybrid_and_economic_builds(self):
        result = analyze_build_profiles({"profiles": [
            {"label": "Eco", "specialization": "eco_build", "skill_levels": {"management": 8}, "verified": True},
            {"label": "War", "specialization": "war", "skill_levels": {"attack": 10}},
            {"label": "Hybrid", "specialization": "hybrid", "skill_levels": {"energy": 4}},
        ]}, {"skill_levels": {"management": 5, "attack": 3}})
        self.assertEqual(result["profiles_count"], 3)
        self.assertEqual(result["by_specialization"]["war"], 1)
        self.assertEqual(result["comparisons_to_personal"][0]["skill_differences"]["management"]["difference"], -3)

    def test_rejects_displayed_float_values_as_levels(self):
        result = analyze_build_profiles({"profiles": [
            {"label": "bad", "specialization": "war", "skill_levels": {"attack": 125.0}}
        ]})
        self.assertEqual(result["profiles"][0]["skill_levels"], {})


if __name__ == "__main__":
    unittest.main()
