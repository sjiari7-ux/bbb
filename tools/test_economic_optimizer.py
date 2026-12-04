import unittest
from tools.economic_optimizer import skill_registry, extract_account_snapshot, optimize_allocation


def make_config():
    levels = lambda values: {"levels": {
        str(i): {"value": v, "totalCost": i, **({"cost": 1} if i else {}),
                 "unlockAtLevel": 1} for i, v in enumerate(values)
    }}
    return {"skills": {
        "energy": levels([100, 110, 120]),
        "production": levels([30, 33, 36]),
        "companies": levels([2, 3, 4]),
        "management": levels([1, 2, 3]),
        "leadership": {"levels": {"0": {"value": 0, "totalCost": 0, "unlockAtLevel": 10},
                                   "1": {"value": 1, "totalCost": 1, "cost": 1, "unlockAtLevel": 10}}},
        "entrepreneurship": levels([0, 1]),
        "attack": levels([100, 125, 150])
    }}


class EconomicOptimizerTests(unittest.TestCase):
    def test_registry_uses_live_tracks_and_removes_entrepreneurship(self):
        reg = skill_registry(make_config(), "2026-12-04T00:00:00Z")
        self.assertIn("leadership", reg["active"])
        self.assertNotIn("entrepreneurship", reg["active"])
        self.assertIn("entrepreneurship", reg["historical"])
        self.assertEqual(reg["active"]["energy"]["levels"][2]["total_cost"], 2)

    def test_displayed_value_is_not_converted_to_skill_level(self):
        reg = skill_registry(make_config())
        account = extract_account_snapshot({"skills": {"energy": 999},
                                            "currentValues": {"energy": 999}}, reg)
        self.assertIsNone(account["skill_levels"]["energy"])
        self.assertEqual(account["displayed_values"]["energy"], 999)

    def test_unique_exact_live_config_value_mapping(self):
        reg = skill_registry(make_config())
        account = extract_account_snapshot({"currentValues": {"energy": 110}}, reg)
        self.assertEqual(account["skill_levels"]["energy"], 1)

    def test_non_economic_skills_are_preserved_and_mapped(self):
        reg = skill_registry(make_config())
        account = extract_account_snapshot({"currentValues": {"attack": 125}}, reg)
        self.assertEqual(account["skill_levels"]["attack"], 1)
        self.assertIn("attack", reg["all"])
        self.assertNotIn("entrepreneurship", reg["all"])

    def test_screenshot_override_has_priority_and_is_preserved(self):
        reg = skill_registry(make_config())
        account = extract_account_snapshot(
            {"currentValues": {"energy": 100}},
            reg,
            {"screenshot_filename": "account.png", "skill_levels": {"energy": 1},
             "skill_points_spent": 4}
        )
        self.assertEqual(account["skill_levels"]["energy"], 1)
        self.assertEqual(account["skill_level_sources"]["energy"], "account_screenshot_override")
        self.assertEqual(account["screenshot_reference"], "account.png")
        self.assertEqual(account["skill_points_spent"], 4)

    def test_incomplete_account_withholds_recommendation(self):
        reg = skill_registry(make_config())
        account = extract_account_snapshot({"skills": {}}, reg)
        result = optimize_allocation(reg, account, 5, {})
        self.assertEqual(result["status"], "insufficient_data")
        self.assertIsNone(result["recommendation"])

    def test_exact_config_value_drives_production_optimizer(self):
        reg = skill_registry(make_config())
        account = {"player_level": 10, "skill_levels": {
            "energy": 0, "production": 0, "companies": 0, "management": 0, "leadership": 0
        }}
        economics = {"employees": [], "self_work": {"actions_per_day": 10, "energy_budget_per_day": 100,
                     "net_value_per_production_point": 1, "energy_per_action": 10,
                     "other_costs_per_day": 0, "sellable_output_pct": 100,
                     "input_availability_pct": 100, "energy_opportunity_cost_per_action": 0},
                     "training": {"training_cost_per_day": 0},
                     "energy_capacity_model": {"recovered_energy_per_capacity_unit_per_day": 0, "net_value_per_energy": 0},
                     "leadership_model": {"net_value_per_level_per_day": 0},
                     "planned_additional_companies": 0, "marginal_company_profit_per_day": 0}
        result = optimize_allocation(reg, account, 1, economics)
        self.assertEqual(result["status"], "modeled_optimum")
        self.assertEqual(result["recommendation"]["type"], "upgrade")
        self.assertEqual(result["recommendation"]["allocation"]["production"], 1)
        self.assertEqual(result["recommendation"]["invest_points"], 1)

    def test_soft_cap_rules_block_unverified_optimum(self):
        cfg = make_config()
        cfg["skills"]["management"]["softCap"] = 5
        reg = skill_registry(cfg)
        account = {"player_level": 10, "skill_levels": {
            "energy": 0, "production": 0, "companies": 0, "management": 0, "leadership": 0
        }}
        result = optimize_allocation(reg, account, 1, {})
        self.assertEqual(result["status"], "insufficient_data")
        self.assertIn("management", result["unsupported_soft_cap_or_overflow"])

    def test_save_points_when_no_incremental_return(self):
        reg = skill_registry(make_config())
        account = {"player_level": 10, "skill_levels": {
            "energy": 0, "production": 0, "companies": 0, "management": 0, "leadership": 0
        }}
        economics = {"employees": [], "self_work": {"actions_per_day": 0, "energy_budget_per_day": 0,
                     "net_value_per_production_point": 0, "energy_per_action": 10,
                     "other_costs_per_day": 0, "sellable_output_pct": 100,
                     "input_availability_pct": 100, "energy_opportunity_cost_per_action": 0},
                     "training": {"training_cost_per_day": 0},
                     "energy_capacity_model": {"recovered_energy_per_capacity_unit_per_day": 0, "net_value_per_energy": 0},
                     "leadership_model": {"net_value_per_level_per_day": 0},
                     "planned_additional_companies": 0, "marginal_company_profit_per_day": 0}
        result = optimize_allocation(reg, account, 1, economics)
        self.assertEqual(result["recommendation"]["type"], "save")


if __name__ == "__main__":
    unittest.main()
