"""Helpers for presenting live WarEra company economics without overstating profit.

The employee API reports production in raw Production Points/hour and payroll in
money/hour. Multiplying PP by the live PP-money value yields a gross contribution
proxy; it is NOT net profit until materials, unsold output, taxes and other costs
are included.
"""
from __future__ import annotations
from typing import Any


def unwrap_rows(value: Any) -> list[dict]:
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    if isinstance(value, dict):
        for key in ("employees", "items", "results", "workers"):
            rows = value.get(key)
            if isinstance(rows, list):
                return [x for x in rows if isinstance(x, dict)]
    return []


def number_at(obj: Any, *keys: str) -> float | None:
    if not isinstance(obj, dict):
        return None
    for key in keys:
        value = obj.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def summarize_company(company: dict, roster: Any, pp_money_value: float | None,
                      manager_point_value: float | None = None) -> dict:
    hourly = roster.get("hourly", {}) if isinstance(roster, dict) else {}
    employees = unwrap_rows(roster)
    production = number_at(hourly, "production")
    wage = number_at(hourly, "wageCost", "wages", "wage")
    manager = number_at(hourly, "managerCost", "managerWage")
    if production is None:
        estimates = [number_at(e.get("estimate", {}), "production") for e in employees]
        if estimates and all(x is not None for x in estimates):
            production = sum(estimates)
    if wage is None:
        estimates = [number_at(e.get("estimate", {}), "wage") for e in employees]
        if estimates and all(x is not None for x in estimates):
            wage = sum(estimates)
    if manager is None:
        manager = 0.0 if isinstance(hourly, dict) and "managerCost" not in hourly else None
    gross_value = production * pp_money_value if production is not None and pp_money_value is not None else None
    payroll_total = wage + manager if wage is not None and manager is not None else None
    contribution = gross_value - payroll_total if gross_value is not None and payroll_total is not None else None
    cid = company.get("_id") or company.get("id")
    return {
        "company_id": cid,
        "company_name": company.get("name") or company.get("title"),
        "item_code": company.get("itemCode") or company.get("item") or company.get("product"),
        "employee_count": len(employees),
        "production_points_per_hour": production,
        "pp_money_value": pp_money_value,
        "gross_output_value_per_hour": gross_value,
        "wage_cost_per_hour": wage,
        "manager_cost_per_hour": manager,
        "payroll_cost_per_hour": payroll_total,
        "contribution_after_payroll_per_hour": contribution,
        "management_point_extra_production_per_hour": manager_point_value,
        "management_point_gross_value_per_hour": (
            manager_point_value * pp_money_value
            if manager_point_value is not None and pp_money_value is not None else None
        ),
        "profit_status": "not_net_profit_missing_operating_costs",
        "missing_cost_categories": ["raw_materials", "sales_absorption_or_unsold_output", "taxes", "other_operating_costs"],
        "source_fields": "employee.getCompanyRoster.hourly + gameStat.getPpMoneyValue",
    }


def summarize_transactions(value: Any) -> dict:
    rows = unwrap_rows(value)
    counts: dict[str, int] = {}
    for row in rows:
        kind = row.get("transactionType") or row.get("type") or "unknown"
        counts[str(kind)] = counts.get(str(kind), 0) + 1
    return {"rows_observed": len(rows), "types_observed": counts,
            "raw_rows": rows[:100],
            "note": "Recent transaction sample only; do not treat one page as complete accounting."}
