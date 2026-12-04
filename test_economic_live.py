import unittest
from economic_live import summarize_company, summarize_transactions, unwrap_rows

class EconomicLiveTests(unittest.TestCase):
    def test_company_contribution_is_not_called_profit(self):
        row = summarize_company(
            {"_id": "c1", "name": "Mill", "itemCode": "wood"},
            {"employees": [{"_id": "e1"}], "hourly": {
                "production": 10, "wageCost": 2, "managerCost": 1, "cap": 3}},
            0.5, 2,
        )
        self.assertEqual(row["gross_output_value_per_hour"], 5)
        self.assertEqual(row["payroll_cost_per_hour"], 3)
        self.assertEqual(row["contribution_after_payroll_per_hour"], 2)
        self.assertEqual(row["profit_status"], "not_net_profit_missing_operating_costs")
        self.assertEqual(row["management_point_gross_value_per_hour"], 1)

    def test_missing_fields_remain_unknown(self):
        row = summarize_company({"id": "c2"}, {"employees": []}, None)
        self.assertIsNone(row["contribution_after_payroll_per_hour"])

    def test_transactions_are_sample_not_full_ledger(self):
        result = summarize_transactions({"items": [{"type": "wage"}, {"transactionType": "trading"}]})
        self.assertEqual(result["rows_observed"], 2)
        self.assertEqual(result["types_observed"], {"wage": 1, "trading": 1})
        self.assertIn("sample", result["note"])

if __name__ == "__main__":
    unittest.main()
