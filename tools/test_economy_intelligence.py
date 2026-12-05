import unittest
from tools.economy_intelligence import analyze_economy_snapshot

CONFIG = {"items": {
    "wood": {"type": "raw", "productionPoints": 1},
    "paper": {"type": "product", "productionPoints": 1, "productionNeeds": {"wood": 1}},
    "steel": {"type": "product", "productionPoints": 10, "productionNeeds": {"iron": 10}},
}}

class EconomyIntelligenceTests(unittest.TestCase):
    def snapshot(self):
        return {"player_id": "p1", "companies": [{
            "company": {"_id": "c1", "name": "Paper Mill", "itemCode": "paper", "level": 2, "storage": 20},
            "roster": {"employees": [{"_id": "e1", "name": "A", "stats": {"production": 40, "luck": 5, "responsibility": 3}, "happiness": {"total": 55}, "traits": ["careful"], "potential": {"production": 4}, "trainingHistory": [], "estimate": {"production": 8, "wage": 2}}, {"_id": "e2", "stats": {"production": 20}, "estimate": {"production": 2, "wage": 1}}], "hourly": {"production": 10, "wageCost": 3, "managerCost": 1, "cap": 3}},
            "production_bonus": {"total": 0}}
        ], "transactions": {"items": [{"type": "sale"}]}}

    def test_company_and_employee_intelligence(self):
        out = analyze_economy_snapshot(self.snapshot(), CONFIG, {"wood": 2, "paper": 5}, 0.5)
        c = out["company_comparison"][0]
        self.assertEqual(c["contribution_after_payroll_per_hour"], 1)
        self.assertAlmostEqual(c["employee_capacity_utilization_pct"], 200/3)
        self.assertEqual(c["storage_fields_observed"], {"storage": 20})
        self.assertEqual(out["employee_comparison"][0]["contribution_before_shared_costs_per_hour"], 2)
        self.assertEqual(c["production_chain"]["market_margin_per_unit_before_labor_fees_and_tax"], 3)
        self.assertEqual(c["production_chain"]["raw_material_consumption_per_hour"], {"wood": 10.0})

    def test_does_not_claim_net_profit_without_assumptions(self):
        out = analyze_economy_snapshot(self.snapshot(), CONFIG, {"wood": 2, "paper": 5}, 0.5)
        c = out["company_comparison"][0]
        self.assertIsNone(c["modeled_net_profit_per_hour"])
        self.assertFalse(out["accounting_boundary"]["net_profit_is_available"])

    def test_net_profit_only_with_complete_explicit_assumptions(self):
        snap = self.snapshot()
        assumptions = {"companies": {"c1": {"sell_through_pct": 100, "tax_cost_per_hour": 0.5, "other_operating_cost_per_hour": 0.5, "upgrade_cost_per_hour": 0}}}
        out = analyze_economy_snapshot(snap, CONFIG, {"wood": 2, "paper": 5}, 0.5, assumptions)
        c = out["company_comparison"][0]
        # 10 PP/h / 1 PP per unit => 10 units; revenue 50, input 20, payroll 4, tax 0.5, other 0.5.
        self.assertEqual(c["modeled_net_profit_per_hour"], 25)
        self.assertEqual(c["modeled_net_profit_7d"], 4200)

    def test_missing_recipe_input_price_stays_unknown(self):
        out = analyze_economy_snapshot(self.snapshot(), CONFIG, {"paper": 5}, 0.5)
        c = out["company_comparison"][0]
        self.assertIsNone(c["production_chain"]["input_cost_per_unit_at_current_prices"])
        self.assertEqual(c["production_chain"]["missing_input_prices"], ["wood"])

    def test_transaction_sample_not_full_ledger(self):
        out = analyze_economy_snapshot(self.snapshot(), CONFIG, {}, None)
        self.assertFalse(out["transaction_sample"]["is_complete_ledger"])
        self.assertEqual(out["transaction_sample"]["rows_observed"], 1)

    def test_empty_account_is_unavailable(self):
        out = analyze_economy_snapshot(None, CONFIG, {}, None)
        self.assertEqual(out["status"], "unavailable")
        self.assertEqual(out["companies_observed"], 0)

if __name__ == "__main__":
    unittest.main()
