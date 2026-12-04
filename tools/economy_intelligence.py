"""Advanced WarEra economy analysis from observed API snapshots.

Market-priced contribution is kept distinct from realized net profit. Unknown
inputs are never replaced by assumed values.
"""
from __future__ import annotations
from typing import Any


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _rows(v: Any) -> list[dict]:
    if isinstance(v, list):
        return [x for x in v if isinstance(x, dict)]
    if isinstance(v, dict):
        for k in ("employees", "items", "results", "workers"):
            if isinstance(v.get(k), list):
                return [x for x in v[k] if isinstance(x, dict)]
    return []


def _n(obj: Any, *keys: str) -> float | None:
    if not isinstance(obj, dict):
        return None
    for k in keys:
        v = obj.get(k)
        if _num(v):
            return float(v)
    return None


def _prices(data: Any) -> dict[str, float]:
    out = {}
    if isinstance(data, dict):
        for code, row in data.items():
            v = row.get("price", row.get("value")) if isinstance(row, dict) else row
            if _num(v) and v >= 0:
                out[str(code)] = float(v)
    return out


def _happiness(emp: dict) -> float | None:
    h = emp.get("happiness")
    if _num(h):
        return float(h)
    return _n(h, "total", "value", "score")


def _employee(emp: dict, company_id: str, pp_money: float | None) -> dict:
    stats = emp.get("stats") if isinstance(emp.get("stats"), dict) else {}
    base = emp.get("baseStats") if isinstance(emp.get("baseStats"), dict) else {}
    est = emp.get("estimate") if isinstance(emp.get("estimate"), dict) else {}
    prod_stat = _n(stats, "production") if stats else _n(base, "production")
    luck = _n(stats, "luck") if stats else _n(base, "luck")
    responsibility = _n(stats, "responsibility") if stats else _n(base, "responsibility")
    pp_hour, wage = _n(est, "production"), _n(est, "wage")
    if wage is None:
        wage = _n(emp, "wage")
    gross = pp_hour * pp_money if pp_hour is not None and pp_money is not None else None
    contribution = gross - wage if gross is not None and wage is not None else None
    return {
        "employee_id": emp.get("_id") or emp.get("id"),
        "name": emp.get("name") or emp.get("username") or emp.get("displayName"),
        "company_id": company_id,
        "production_stat": prod_stat, "luck": luck, "responsibility": responsibility,
        "happiness": _happiness(emp), "age": _n(emp, "age"),
        "traits": emp.get("traits") if isinstance(emp.get("traits"), list) else None,
        "potential": emp.get("potential"),
        "training_history": emp.get("trainingHistory") if isinstance(emp.get("trainingHistory"), list) else None,
        "specialization_history": emp.get("specializationHistory") if isinstance(emp.get("specializationHistory"), list) else None,
        "tools": emp.get("tools") or emp.get("equipment"),
        "estimated_production_points_per_hour": pp_hour,
        "estimated_wage_per_hour": wage,
        "gross_output_value_per_hour": gross,
        "contribution_before_shared_costs_per_hour": contribution,
        "status": "partial_contribution_proxy" if contribution is not None else "incomplete_employee_estimate",
    }


def _storage(company: dict) -> dict:
    found = {}
    def walk(obj: Any, prefix: str = "", inside_storage: bool = False):
        if isinstance(obj, dict):
            for k, v in obj.items():
                path = f"{prefix}.{k}" if prefix else k
                is_storage = inside_storage or "stor" in k.lower()
                if is_storage and _num(v):
                    found[path] = v
                elif isinstance(v, dict):
                    walk(v, path, is_storage)
    walk(company)
    return found


def _company_detail_fields(company: dict) -> dict:
    """Keep only returned fields relevant to upgrades, automation, tools and capacity."""
    out = {}
    needles = ("level", "upgrade", "automated", "engine", "production", "worker", "tool", "storage", "item", "region")
    for key, value in company.items():
        if any(word in str(key).lower() for word in needles):
            out[key] = value
    return out


def _chain(code: str | None, items: dict, prices: dict, units_hour: float | None = None) -> dict:
    item = items.get(code) if code else None
    if not isinstance(item, dict):
        return {"status": "unknown", "reason": "Product or recipe is missing from current game config."}
    needs = item.get("productionNeeds") if isinstance(item.get("productionNeeds"), dict) else {}
    missing = [str(k) for k in needs if str(k) not in prices]
    malformed = [str(k) for k, q in needs.items() if not _num(q) or q < 0]
    input_cost = None if missing or malformed else sum(float(q) * prices[str(k)] for k, q in needs.items())
    sell = prices.get(code)
    margin = sell - input_cost if sell is not None and input_cost is not None else None
    consumption = ({str(k): float(q) * units_hour for k, q in needs.items()}
                   if units_hour is not None and not missing and not malformed else None)
    return {
        "status": "market_margin_available" if margin is not None else "incomplete_market_data",
        "item_code": code, "industry_type": item.get("type"),
        "production_points_per_unit": item.get("productionPoints") if _num(item.get("productionPoints")) else None,
        "production_needs": needs, "raw_material_consumption_per_hour": consumption,
        "input_cost_per_unit_at_current_prices": input_cost,
        "current_market_reference_price": sell,
        "market_margin_per_unit_before_labor_fees_and_tax": margin,
        "output_units_per_hour_from_observed_pp": units_hour,
        "market_margin_per_hour_before_labor_fees_and_tax": margin * units_hour if margin is not None and units_hour is not None else None,
        "missing_input_prices": missing, "malformed_recipe_inputs": malformed, "sale_absorption": "unknown",
        "note": "Market reference prices are not guaranteed executed sale prices or proof that all output sells.",
    }


def analyze_economy_snapshot(snapshot: dict | None, game_config: dict | None,
                             market_prices: dict | None, pp_money_value: float | None,
                             assumptions: dict | None = None, verified_at: str | None = None) -> dict:
    snap = snapshot if isinstance(snapshot, dict) else {}
    rows = snap.get("companies") if isinstance(snap.get("companies"), list) else []
    cfg = game_config if isinstance(game_config, dict) else {}
    items = cfg.get("items") if isinstance(cfg.get("items"), dict) else {}
    prices = _prices(market_prices)
    assumptions = assumptions if isinstance(assumptions, dict) else {}
    company_assumptions = assumptions.get("companies") if isinstance(assumptions.get("companies"), dict) else {}
    companies, employees = [], []
    for row in rows:
        if not isinstance(row, dict):
            continue
        company = row.get("company") if isinstance(row.get("company"), dict) else {}
        roster = row.get("roster") if isinstance(row.get("roster"), dict) else {}
        hourly = roster.get("hourly") if isinstance(roster.get("hourly"), dict) else {}
        cid = str(company.get("_id") or company.get("id") or row.get("company_id") or "")
        emps = _rows(roster)
        employees.extend(_employee(e, cid, pp_money_value) for e in emps)
        pp, wage, manager, cap = (_n(hourly, "production"), _n(hourly, "wageCost", "wages", "wage"),
                                  _n(hourly, "managerCost", "managerWage"), _n(hourly, "cap"))
        gross = pp * pp_money_value if pp is not None and _num(pp_money_value) else None
        payroll = wage + manager if wage is not None and manager is not None else None
        contribution = gross - payroll if gross is not None and payroll is not None else None
        code = company.get("itemCode") or company.get("item") or company.get("product")
        item = items.get(code, {}) if code else {}
        pp_unit = item.get("productionPoints") if isinstance(item, dict) and _num(item.get("productionPoints")) and item.get("productionPoints") > 0 else None
        units = pp / pp_unit if pp is not None and pp_unit else None
        chain = _chain(code, items, prices, units)
        a = company_assumptions.get(cid, {}) if isinstance(company_assumptions.get(cid), dict) else {}
        sell_through, tax, other = a.get("sell_through_pct"), a.get("tax_cost_per_hour"), a.get("other_operating_cost_per_hour")
        upgrade_cost = a.get("upgrade_cost_per_hour")
        revenue = units * prices[code] if units is not None and code in prices else None
        raw_cost = units * chain["input_cost_per_unit_at_current_prices"] if units is not None and chain.get("input_cost_per_unit_at_current_prices") is not None else None
        if _num(a.get("raw_material_cost_per_hour")) and a["raw_material_cost_per_hour"] >= 0:
            raw_cost = float(a["raw_material_cost_per_hour"])
        complete = (revenue is not None and raw_cost is not None and wage is not None and manager is not None
                    and _num(sell_through) and 0 <= sell_through <= 100
                    and _num(tax) and tax >= 0 and _num(other) and other >= 0
                    and _num(upgrade_cost) and upgrade_cost >= 0)
        net = revenue * sell_through / 100 - raw_cost - wage - manager - tax - other - upgrade_cost if complete else None
        companies.append({
            "company_id": cid, "name": company.get("name") or company.get("title") or cid or "Unknown company",
            "industry_type": item.get("type") if isinstance(item, dict) else None, "item_code": code,
            "company_level": _n(company, "level", "companyLevel", "upgradeLevel"),
            "employee_count": len(emps), "employee_capacity": cap,
            "employee_capacity_utilization_pct": len(emps) / cap * 100 if cap and cap > 0 else None,
            "production_points_per_hour": pp, "gross_output_value_per_hour": gross,
            "wage_cost_per_hour": wage, "manager_cost_per_hour": manager,
            "contribution_after_payroll_per_hour": contribution,
            "storage_fields_observed": _storage(company), "company_detail_fields_observed": _company_detail_fields(company),
            "production_bonus": row.get("production_bonus"), "production_chain": chain, "estimated_market_revenue_per_hour": revenue,
            "estimated_raw_material_cost_per_hour": raw_cost,
            "modeled_net_profit_per_hour": net,
            "modeled_net_profit_per_day": net * 24 if net is not None else None,
            "modeled_net_profit_7d": net * 24 * 7 if net is not None else None,
            "modeled_net_profit_30d": net * 24 * 30 if net is not None else None,
            "net_profit_status": "modeled_from_explicit_assumptions" if net is not None else "not_calculable_missing_accounting_inputs",
            "missing_accounting_inputs": [k for k, v in {
                "market_revenue": revenue, "raw_material_cost": raw_cost, "sell_through_pct": sell_through,
                "tax_cost_per_hour": tax, "other_operating_cost_per_hour": other,
                "upgrade_cost_per_hour": upgrade_cost,
                "employee_wages": wage, "manager_cost": manager}.items() if v is None],
        })
    companies.sort(key=lambda c: (c["contribution_after_payroll_per_hour"] is not None,
                                  c["contribution_after_payroll_per_hour"] or float("-inf")), reverse=True)
    employees.sort(key=lambda e: (e["contribution_before_shared_costs_per_hour"] is not None,
                                  e["contribution_before_shared_costs_per_hour"] or float("-inf")), reverse=True)
    chains = [_chain(code, items, prices) for code, item in items.items()
              if isinstance(item, dict) and isinstance(item.get("productionNeeds"), dict)]
    chains = [x for x in chains if x.get("market_margin_per_unit_before_labor_fees_and_tax") is not None]
    chains.sort(key=lambda x: x["market_margin_per_unit_before_labor_fees_and_tax"], reverse=True)
    tx_rows = _rows(snap.get("transactions")); tx_types = {}
    for tx in tx_rows:
        kind = str(tx.get("transactionType") or tx.get("type") or "unknown")
        tx_types[kind] = tx_types.get(kind, 0) + 1
    total = sum(c["contribution_after_payroll_per_hour"] for c in companies) if companies and all(c["contribution_after_payroll_per_hour"] is not None for c in companies) else None
    return {
        "status": "ok" if companies else "unavailable", "verified_at": verified_at,
        "player_id": snap.get("player_id"), "companies_observed": len(companies), "employees_observed": len(employees),
        "company_comparison": companies, "employee_comparison": employees,
        "best_company_by_after_payroll_contribution": companies[0] if companies and companies[0]["contribution_after_payroll_per_hour"] is not None else None,
        "best_employee_by_individual_contribution_proxy": employees[0] if employees and employees[0]["contribution_before_shared_costs_per_hour"] is not None else None,
        "total_after_payroll_contribution_per_hour": total,
        "production_chain_opportunities": chains[:20],
        "transaction_sample": {"rows_observed": len(tx_rows), "types_observed": tx_types, "is_complete_ledger": False,
                               "note": "One paginated transaction response is a sample, not a complete accounting ledger."},
        "accounting_boundary": {"net_profit_is_available": any(c["modeled_net_profit_per_hour"] is not None for c in companies),
            "note": "After-payroll contribution and market-price margin are not realized net profit. Net profit is modeled only with explicit sell-through, input, tax and other-cost assumptions."},
        "company_collection": snap.get("company_collection", {"limit_per_run": 30, "truncated": False}),
        "coverage": {"companies_with_rosters": sum(1 for r in rows if isinstance(r, dict) and isinstance(r.get("roster"), dict)),
            "employees_with_estimates": sum(1 for e in employees if e["estimated_production_points_per_hour"] is not None),
            "companies_with_market_margin": sum(1 for c in companies if c["production_chain"].get("market_margin_per_unit_before_labor_fees_and_tax") is not None),
            "companies_with_modeled_net_profit": sum(1 for c in companies if c["modeled_net_profit_per_hour"] is not None)},
        "opportunity_signals": [{"type": "review_production_chain", "item_code": c.get("item_code"),
            "market_margin_per_unit": c.get("market_margin_per_unit_before_labor_fees_and_tax"),
            "reason": "Positive market-price margin before labor, fees, taxes and sale absorption; investigate further, not a buy/invest instruction."}
            for c in chains if (c.get("market_margin_per_unit_before_labor_fees_and_tax") or 0) > 0][:10],
        "limitations": ["Market reference prices do not guarantee completed sales or sale absorption.",
            "A one-page transaction sample is not a complete ledger.",
            "At most 30 companies are enriched per scheduled run; a larger company list is explicitly marked truncated.",
            "Storage and automated production are shown only when explicit API fields exist.",
            "Company work history is not collected; the documented company-history endpoint requires Premium.",
            "No investment recommendation is made from gross revenue or contribution alone."],
    }
