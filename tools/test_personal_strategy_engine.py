import unittest

from tools.personal_strategy_engine import (
    build_personal_strategy, compare_scenarios, normalize_profile, simulate_scenario,
)


class PersonalStrategyTests(unittest.TestCase):
    def test_default_is_economic_maximize_long_term(self):
        profile = normalize_profile({})
        self.assertEqual(profile["primary_goal"], "ECONOMIC")
        self.assertEqual(profile["priority"], "MAXIMIZE")
        self.assertEqual(profile["horizon"], "long_term")
        self.assertTrue(profile["is_default"])

    def test_all_named_profiles_are_accepted(self):
        for profile in ("economic_maximize", "economic_stability", "military_maximize", "hybrid", "custom"):
            self.assertEqual(normalize_profile({"profile": profile})["profile"], profile)

    def test_invalid_profile_falls_back_without_changing_default(self):
        profile = normalize_profile({"profile": "made_up", "primary_goal": "ALIEN"})
        self.assertEqual(profile["profile"], "economic_maximize")
        self.assertEqual(profile["primary_goal"], "ECONOMIC")

    def test_scenario_math_and_best_worst_bounds(self):
        result = simulate_scenario({
            "name": "Company A", "initial_cost": 100, "daily_net": 8,
            "one_time_benefit": 10, "days": 30,
            "best_case_daily_net": 10, "worst_case_daily_net": 4,
        })
        self.assertEqual(result["estimated_net_result"], 150)
        self.assertEqual(result["best_case_net_result"], 210)
        self.assertEqual(result["worst_case_net_result"], 30)
        self.assertEqual(result["break_even_days"], 11.25)

    def test_invalid_scenario_rejected(self):
        with self.assertRaises(ValueError):
            simulate_scenario({"initial_cost": -1, "daily_net": 2, "days": 10})

    def test_comparison_ranks_only_valid_scenarios(self):
        result = compare_scenarios([
            {"name": "A", "initial_cost": 10, "daily_net": 2, "days": 10},
            {"name": "B", "initial_cost": 0, "daily_net": 1, "days": 10},
            {"name": "bad"},
        ])
        self.assertEqual(result["scenarios"][0]["name"], "A")
        self.assertEqual(len(result["errors"]), 1)

    def test_no_account_means_no_personalized_recommendations(self):
        result = build_personal_strategy({}, {"economic_optimizer": {"account": {"player_id": None}}}, {})
        self.assertEqual(result["status"], "ACCOUNT_DATA_REQUIRED")
        self.assertFalse(result["account"]["configured"])
        self.assertIn("account", result["recommendations"][0]["category"])

    def test_complete_company_model_can_be_explained(self):
        analytics = {
            "economic_optimizer": {"account": {"player_id": "u1", "full_allocation_status": "verified"}},
            "economy_intelligence": {"company_comparison": [
                {"name": "A", "modeled_net_profit_per_hour": 3},
                {"name": "B", "modeled_net_profit_per_hour": 5},
            ]},
            "military": {"personal_profile": {"status": "AVAILABLE", "equipment_count": 4}},
        }
        result = build_personal_strategy({}, analytics, {"profile": "hybrid", "primary_goal": "HYBRID"})
        self.assertEqual(result["status"], "ACCOUNT_CONFIGURED")
        company_recommendation = next(x for x in result["recommendations"] if x["category"] == "companies")
        self.assertIn("B", company_recommendation["expected_result"])


if __name__ == "__main__":
    unittest.main()
