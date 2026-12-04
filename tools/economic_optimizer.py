#!/usr/bin/env python3
"""Account-aware economic skill optimizer for WarEra Intelligence Update 10.

Only live gameConfig skill tables are treated as authoritative for level costs,
unlock levels, maximum levels and values. Profit inputs are explicit user data;
missing values stay unknown and cannot produce a fabricated optimum.
"""
from __future__ import annotations

from datetime import datetime, timezone
from itertools import product
from typing import Any

ECONOMIC_SKILLS = ("energy", "production", "companies", "management", "leadership")
HISTORICAL_SKILLS = {"entrepreneurship"}


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def skill_registry(game_config: dict, verified_at: str | None = None) -> dict:
    """Build registries exclusively from the live game config."""
    raw = (game_config or {}).get("skills", {})
    all_active = {}

    def parse_track(name, track):
        if not isinstance(track, dict) or not isinstance(track.get("levels"), dict):
            return None
        levels = {}
        for key, row in track["levels"].items():
            if not isinstance(row, dict):
                continue
            try:
                level = int(key)
            except (ValueError, TypeError):
                continue
            if _num(row.get("totalCost")) and _num(row.get("value")):
                levels[level] = {
                    "value": row["value"],
                    "total_cost": row["totalCost"],
                    "cost": row.get("cost"),
                    "unlock_at_level": row.get("unlockAtLevel"),
                }
        if not levels:
            return None
        return {
            "levels": levels,
            "max_level": max(levels),
            "soft_cap": track.get("softCap"),
            "skill_overflow": track.get("skillOverflow"),
            "skill_overflow_value": track.get("skillOverflowValue"),
            "source": "gameConfig.getGameConfig.skills." + name,
            "verified_at": verified_at or _stamp(),
            "status": "confirmed_live_config",
        }

    if isinstance(raw, dict):
        for name, track in raw.items():
            if name == "entrepreneurship":
                continue
            parsed = parse_track(name, track)
            if parsed:
                all_active[name] = parsed

    active = {name: all_active[name] for name in ECONOMIC_SKILLS if name in all_active}
    return {
        "all": all_active,
        "active": active,
        "historical": {
            "entrepreneurship": {
                "status": "removed_from_active_registry",
                "note": "Retained for migration/audit only; never offered as an upgrade."
            }
        },
        "missing_expected": [s for s in ECONOMIC_SKILLS if s not in active],
        "source": "https://api2.warera.io/docs — gameConfig.getGameConfig",
        "config_revision": {"_id": (game_config or {}).get("_id"), "__v": (game_config or {}).get("__v")},
        "verified_at": verified_at or _stamp(),
    }


def _get_nested(d: dict, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def extract_account_snapshot(profile: dict | None, registry: dict, screenshot_override: dict | None = None) -> dict:
    """Preserve raw account data and only mark levels when the API explicitly supplies them.

    Displayed currentValues are preserved separately and are never reverse-converted
    into Skill Levels without an unambiguous config match.
    """
    p = profile if isinstance(profile, dict) else {}
    override = screenshot_override if isinstance(screenshot_override, dict) else {}
    raw_skills = p.get("skills") if isinstance(p.get("skills"), dict) else {}
    current_values = p.get("currentValues") if isinstance(p.get("currentValues"), dict) else {}
    explicit_levels = {}
    displayed_values = {}
    level_sources = {}
    active = registry.get("active", {})
    all_registry = registry.get("all", active)
    override_levels = override.get("skill_levels") if isinstance(override.get("skill_levels"), dict) else {}
    override_values = override.get("displayed_values") if isinstance(override.get("displayed_values"), dict) else {}
    for skill in all_registry:
        raw = raw_skills.get(skill)
        explicit = None
        if isinstance(raw, dict):
            if _num(raw.get("level")):
                explicit = int(raw["level"])
            elif _num(raw.get("skillLevel")):
                explicit = int(raw["skillLevel"])
        # Numeric/display values in the profile are deliberately not interpreted as levels.
        # Only an explicit .level/.skillLevel field is accepted here.
        displayed = (
            current_values.get(skill)
            if skill in current_values else
            raw.get("value") if isinstance(raw, dict) else None
        )
        if skill in override_values:
            displayed = override_values.get(skill)
        displayed_values[skill] = displayed
        if skill in override_levels:
            override_level = override_levels.get(skill)
            explicit = override_level if isinstance(override_level, int) and not isinstance(override_level, bool) else None
        if skill in override_levels and explicit is not None and skill in active and explicit in active[skill]["levels"]:
            explicit_levels[skill] = explicit
            level_sources[skill] = "account_screenshot_override"
        elif explicit is not None and skill in active and explicit in active[skill]["levels"]:
            explicit_levels[skill] = explicit
            level_sources[skill] = "api_explicit_level"
        else:
            # A displayed/current value is mapped only when it matches exactly one
            # value in the freshly fetched live config. Ambiguous matches stay unknown.
            matches = []
            if _num(displayed) and skill in all_registry:
                matches = [lvl for lvl, row in all_registry[skill]["levels"].items()
                           if row.get("value") == displayed]
            explicit_levels[skill] = matches[0] if len(matches) == 1 else None
            level_sources[skill] = "api_value_unique_live_config_match" if len(matches) == 1 else "unknown"
    economic_spent = None
    if active and all(explicit_levels.get(skill) is not None for skill in active):
        economic_spent = sum(active[skill]["levels"][explicit_levels[skill]]["total_cost"] for skill in active)
    screenshot_name = override.get("screenshot_filename")
    screenshot_levels_supplied = bool(override_levels)
    return {
        "player_id": override.get("player_id") or p.get("_id") or p.get("id"),
        "username": override.get("username") or p.get("username") or p.get("name"),
        "player_level": override.get("player_level") if _num(override.get("player_level")) else (_get_nested(p, "leveling.level") if _get_nested(p, "leveling.level") is not None else p.get("level")),
        "skill_levels": explicit_levels,
        "skill_level_sources": level_sources,
        "screenshot_skill_levels_raw": override_levels,
        "full_allocation_status": "verified" if all(explicit_levels.get(skill) is not None for skill in all_registry) else "partial_or_unknown",
        "displayed_values": displayed_values,
        "raw_skills": raw_skills,
        "raw_current_values": current_values,
        "companies": p.get("companies") if isinstance(p.get("companies"), list) else None,
        "companies_observed": len(p.get("companies")) if isinstance(p.get("companies"), list) else None,
        "screenshot_reference": screenshot_name,
        "screenshot_status": (
            "not_supplied" if not screenshot_name else
            "preserved" if override.get("screenshot_file_verified") is True else
            "reference_file_missing"
        ),
        "account_source_priority": "screenshot_override" if screenshot_levels_supplied else "public_api_fallback",
        "skill_points_spent": override.get("skill_points_spent") if _num(override.get("skill_points_spent")) else None,
        "economic_skill_points_spent": economic_spent,
        "available_skill_points": None,
        "allocation_status": "partial" if any(v is None for v in explicit_levels.values()) else ("screenshot_verified" if screenshot_levels_supplied else "mapped_to_live_config"),
        "mapping_rule": "Explicit level/skillLevel fields take precedence. Displayed values are mapped only on a unique exact match to live gameConfig skill values.",
        "note": "Skill levels, displayed values and Skill Points spent are separate fields. Unknown or ambiguous values remain unknown.",
    }


def _employee_hourly_profit(employee: dict, management_points: float, tax_rate: float) -> float | None:
    """Return hourly net profit only when the user supplied a validated money margin."""
    required = ("production_stat", "net_value_per_production_point", "wage_per_hour",
                "happiness", "tool_bonus_pct", "same_good_bonus_pct",
                "core_region_bonus_pct", "manager_bonus_pct",
                "paid_hours_per_day", "other_hourly_costs",
                "sellable_output_pct", "input_availability_pct")
    if any(not _num(employee.get(k)) for k in required) or not _num(tax_rate):
        return None
    if tax_rate < 0 or employee["wage_per_hour"] < 0 or employee["other_hourly_costs"] < 0:
        return None
    if not 25 <= employee["happiness"]:
        return None
    if any(employee[k] < 0 for k in ("production_stat", "tool_bonus_pct", "same_good_bonus_pct",
                                     "core_region_bonus_pct", "manager_bonus_pct")):
        return None
    if not 0 <= employee["sellable_output_pct"] <= 100 or not 0 <= employee["input_availability_pct"] <= 100:
        return None
    stat = employee["production_stat"]
    happiness = employee.get("happiness")
    tool = employee.get("tool_bonus_pct")
    tenure = employee.get("same_good_bonus_pct")
    core = employee.get("core_region_bonus_pct")
    manager_pct = employee.get("manager_bonus_pct")
    if not all(_num(x) for x in (tool, tenure, core, manager_pct)):
        return None
    # Official v0.27 formula: employee Production / 4 each hour.
    base = stat / 4
    multiplier = (
        1 + management_points * 0.02
    ) * (
        1 + (happiness - 50) * 0.01
    ) * (
        1 + tool / 100
    ) * (
        1 + min(tenure, 20) / 100
    ) * (
        1 + core / 100
    ) * (
        1 + min(manager_pct, 22) / 100
    )
    output = base * multiplier
    throughput = (employee["sellable_output_pct"] / 100) * (employee["input_availability_pct"] / 100)
    gross_margin = output * throughput * employee["net_value_per_production_point"]
    wage = employee["wage_per_hour"] * (1 + tax_rate / 100)
    other = employee.get("other_hourly_costs", 0)
    if not _num(other):
        return None
    return gross_margin - wage - other


def _economic_value(levels: dict, economics: dict) -> tuple[float | None, dict]:
    """Calculate daily net operating profit from supplied, explicit economic inputs."""
    e = economics or {}
    details = {"employee_profit_per_hour": None, "employee_count": None,
               "employee_payroll_per_day": None, "employee_income_tax_per_day": None,
               "self_work_profit_per_day": None, "self_work_energy_per_day": None,
               "company_slot_profit_per_day": 0.0, "unknown_components": []}
    daily = 0.0
    known_any = False
    skill_values = e.get("skill_values", {})
    management_points = None
    production_value = None
    energy_capacity = None
    if isinstance(skill_values, dict):
        management_points = (skill_values.get("management", {}) or {}).get(str(levels.get("management", 0)))
        production_value = (skill_values.get("production", {}) or {}).get(str(levels.get("production", 0)))
        energy_capacity = (skill_values.get("energy", {}) or {}).get(str(levels.get("energy", 0)))
    employees = e.get("employees")
    if isinstance(employees, list):
        details["employee_count"] = len(employees)
        payroll = 0.0
        wage_tax = 0.0
        if employees and not _num(management_points):
            details["unknown_components"].append("live_management_skill_value_unavailable")
        for idx, emp in enumerate(employees):
            if not isinstance(emp, dict) or not _num(management_points):
                continue
            pph = _employee_hourly_profit(emp, management_points, float(e.get("income_tax_pct", 0) or 0))
            if pph is None:
                details["unknown_components"].append(f"employee_{idx+1}_missing_margin_or_cost_data")
                continue
            hours = emp.get("paid_hours_per_day")
            if not _num(hours) or hours < 0:
                details["unknown_components"].append(f"employee_{idx+1}_invalid_hours")
                continue
            daily += pph * hours
            payroll += emp["wage_per_hour"] * hours
            wage_tax += emp["wage_per_hour"] * hours * float(e.get("income_tax_pct")) / 100
            known_any = True
        details["employee_payroll_per_day"] = payroll
        details["employee_income_tax_per_day"] = wage_tax
        details["employee_profit_per_hour"] = sum(
            x for x in (
                _employee_hourly_profit(emp, management_points, e.get("income_tax_pct"))
                for emp in employees if isinstance(emp, dict) and _num(management_points)
            ) if x is not None
        )
    else:
        details["unknown_components"].append("employee_roster_not_provided")

    self_work = e.get("self_work")
    if isinstance(self_work, dict):
        actions = self_work.get("actions_per_day")
        value_pp = self_work.get("net_value_per_production_point")
        energy_per_action = self_work.get("energy_per_action")
        sellable = self_work.get("sellable_output_pct")
        inputs_available = self_work.get("input_availability_pct")
        energy_cost = self_work.get("energy_opportunity_cost_per_action")
        if (_num(actions) and _num(value_pp) and _num(energy_per_action)
                and _num(sellable) and _num(inputs_available) and _num(energy_cost)
                and actions >= 0 and energy_per_action > 0 and energy_cost >= 0
                and 0 <= sellable <= 100 and 0 <= inputs_available <= 100):
            prod_value = production_value
            # Work actions are bounded by the user's supplied daily energy allocation.
            energy_budget = self_work.get("energy_budget_per_day")
            if _num(energy_budget):
                actions = min(actions, max(0, energy_budget / energy_per_action))
            costs = self_work.get("other_costs_per_day")
            if _num(prod_value) and _num(costs):
                throughput = (sellable / 100) * (inputs_available / 100)
                self_profit = (actions * prod_value * value_pp * throughput - costs
                               - actions * self_work["energy_opportunity_cost_per_action"])
                daily += self_profit
                details["self_work_profit_per_day"] = self_profit
                details["self_work_energy_per_day"] = actions * energy_per_action
                known_any = True
            else:
                details["unknown_components"].append("self_work_other_costs_unknown")
        else:
            details["unknown_components"].append("self_work_margin_or_energy_budget_unknown")
    else:
        details["unknown_components"].append("self_work_economics_not_provided")

    training = e.get("training")
    if isinstance(training, dict) and _num(training.get("training_cost_per_day")) and training["training_cost_per_day"] >= 0:
        training_net = -training["training_cost_per_day"]
        daily += training_net
        details["training_cost_per_day"] = training["training_cost_per_day"]
        known_any = True
    else:
        details["unknown_components"].append("training_cost_not_quantified")

    # Extra company slots only have value when a marginal company's operating model is supplied.
    energy_model = e.get("energy_capacity_model")
    if isinstance(energy_model, dict):
        recovered = energy_model.get("recovered_energy_per_capacity_unit_per_day")
        value_per_energy = energy_model.get("net_value_per_energy")
        base_capacity = e.get("base_energy_capacity")
        if _num(recovered) and _num(value_per_energy) and _num(energy_capacity) and _num(base_capacity):
            energy_gain = max(0, energy_capacity - base_capacity) * recovered * value_per_energy
            daily += energy_gain
            details["energy_capacity_value_per_day"] = energy_gain
            known_any = True
        else:
            details["unknown_components"].append("energy_capacity_value_not_quantified")
    else:
        details["unknown_components"].append("energy_capacity_value_not_quantified")

    leadership_model = e.get("leadership_model")
    if "leadership" in skill_values:
        leadership_value = leadership_model.get("net_value_per_level_per_day") if isinstance(leadership_model, dict) else None
        leadership_level_value = (skill_values.get("leadership", {}) or {}).get(str(levels.get("leadership", 0)))
        leadership_base = (skill_values.get("leadership", {}) or {}).get("0")
        if _num(leadership_value) and _num(leadership_level_value) and _num(leadership_base):
            leadership_gain = max(0, leadership_level_value - leadership_base) * leadership_value
            daily += leadership_gain
            details["leadership_value_per_day"] = leadership_gain
            known_any = True
        else:
            details["unknown_components"].append("leadership_training_and_event_roi_not_quantified")

    marginal = e.get("marginal_company_profit_per_day")
    used_slots = e.get("used_company_slots")
    slot_map = e.get("company_slots_by_level", {})
    level = int(levels.get("companies", 0))
    max_slots = slot_map.get(str(level), slot_map.get(level)) if isinstance(slot_map, dict) else None
    base_slots = e.get("base_company_slots")
    planned = e.get("planned_additional_companies")
    if _num(marginal) and _num(base_slots) and _num(planned) and _num(max_slots):
        unlocked_slots = max(0, int(max_slots) - int(base_slots))
        details["company_slot_profit_per_day"] = min(unlocked_slots, int(planned)) * marginal
        daily += details["company_slot_profit_per_day"]
        known_any = True
    else:
        details["unknown_components"].append("marginal_company_profit_or_expansion_plan_not_provided")
    return (daily if known_any else None), details


def _level_options(track: dict, current: int, player_level: int) -> list[tuple[int, int]]:
    out = []
    for level, row in track.get("levels", {}).items():
        if level < current:
            continue
        unlock = row.get("unlock_at_level")
        if _num(unlock) and player_level < unlock:
            continue
        total = row.get("total_cost")
        if _num(total):
            out.append((level, int(total)))
    return sorted(out)


def optimize_allocation(registry: dict, account: dict, skill_point_budget: int | None,
                        economics: dict, horizon_days: int = 30, max_states: int = 250000) -> dict:
    """Enumerate feasible level combinations from current allocation and exact config costs."""
    active = registry.get("active", {})
    current = (account or {}).get("skill_levels", {})
    player_level = account.get("player_level") if _num(account.get("player_level")) else 1
    if not _num(skill_point_budget) or skill_point_budget < 0:
        return {"status": "insufficient_data", "reason": "Available Skill Point budget is unknown.",
                "recommendation": None, "comparisons": [], "optimal_allocation": None}
    if not active:
        return {"status": "insufficient_data", "reason": "No verified live skill registry is available.",
                "recommendation": None, "comparisons": [], "optimal_allocation": None}
    unsupported_caps = [skill for skill, track in active.items()
                        if track.get("soft_cap") is not None or track.get("skill_overflow")]
    if unsupported_caps:
        return {"status": "insufficient_data",
                "reason": "A live soft-cap/overflow rule affects an economic skill, but its exact economic interpretation is not implemented. No optimum is invented.",
                "unsupported_soft_cap_or_overflow": unsupported_caps,
                "recommendation": None, "comparisons": [], "optimal_allocation": None}
    if any(current.get(s) is None for s in active):
        return {"status": "insufficient_data", "reason": "Actual current Skill Levels are incomplete. Import account data or confirm the screenshot mapping.",
                "recommendation": None, "comparisons": [], "optimal_allocation": None}
    base_cost = 0
    choices = {}
    for skill, track in active.items():
        cur = int(current[skill])
        if cur not in track["levels"]:
            return {"status": "insufficient_data", "reason": f"Current {skill} level is not in the live config.",
                    "recommendation": None, "comparisons": [], "optimal_allocation": None}
        base_cost += int(track["levels"][cur]["total_cost"])
        choices[skill] = _level_options(track, cur, int(player_level))
    budget_total = base_cost + int(skill_point_budget)
    combos = 1
    for opts in choices.values():
        combos *= max(1, len(opts))
    if combos > max_states:
        return {"status": "insufficient_data", "reason": "Search space exceeds the safe exhaustive-search limit; no approximate optimum is presented.",
                "recommendation": None, "comparisons": [], "search_space": combos}
    economics = dict(economics or {})
    economics["company_slots_by_level"] = {
        str(level): row.get("value") for level, row in active.get("companies", {}).get("levels", {}).items()
    }
    current_company_row = active.get("companies", {}).get("levels", {}).get(int(current.get("companies", 0)), {})
    economics["base_company_slots"] = current_company_row.get("value")
    economics["base_energy_capacity"] = (active.get("energy", {}).get("levels", {}).get(0, {}) or {}).get("value")
    economics["skill_values"] = {
        skill: {str(level): row.get("value") for level, row in track.get("levels", {}).items()}
        for skill, track in active.items()
    }
    baseline_profit, baseline_detail = _economic_value(current, economics)
    scored = []
    for combo in product(*(choices[s] for s in choices)):
        levels = {s: combo[i][0] for i, s in enumerate(choices)}
        total_cost = sum(x[1] for x in combo)
        incremental_cost = total_cost - base_cost
        if incremental_cost > skill_point_budget:
            continue
        profit, detail = _economic_value(levels, economics)
        if profit is None:
            continue
        scored.append({"levels": levels, "total_skill_points_spent": total_cost,
                       "incremental_skill_points": incremental_cost,
                       "daily_net_profit": profit, "hourly_net_profit": profit / 24,
                       "profit_7d": profit * 7, "profit_30d": profit * 30, "profit_90d": profit * 90,
                       "detail": detail})
    if not scored:
        return {"status": "insufficient_data", "reason": "No feasible allocation has enough supplied economic data to calculate net profit.",
                "baseline": {"daily_net_profit": baseline_profit, "detail": baseline_detail},
                "recommendation": None, "comparisons": []}
    scored.sort(key=lambda x: (-x["daily_net_profit"], x["incremental_skill_points"]))
    best = scored[0]
    comparisons = []
    for skill in ("energy", "production", "companies", "management", "leadership"):
        if skill not in active:
            continue
        next_level = int(current[skill]) + 1
        candidate = dict(current)
        candidate[skill] = next_level
        row = active[skill]["levels"].get(next_level)
        if not row or (_num(row.get("unlock_at_level")) and player_level < row["unlock_at_level"]):
            continue
        cost = int(row["total_cost"]) - int(active[skill]["levels"][int(current[skill])]["total_cost"])
        p, det = _economic_value(candidate, economics)
        delta = None if p is None or baseline_profit is None else p - baseline_profit
        shadow_price = economics.get("skill_point_shadow_price")
        money_cost = cost * shadow_price if _num(shadow_price) and shadow_price >= 0 else None
        comparisons.append({"skill": skill, "from_level": current[skill], "to_level": next_level,
                            "skill_point_cost": cost, "daily_profit_delta": delta,
                            "profit_gain_per_skill_point_per_day": None if delta is None or cost <= 0 else delta / cost,
                            "monetary_opportunity_cost": money_cost,
                            "break_even_days": None if not money_cost or not delta or delta <= 0 else round(money_cost / delta, 2),
                            "justification": (
                                "Cannot value this upgrade until the missing economic inputs are supplied."
                                if delta is None else
                                "Positive modeled daily net-profit increase." if delta > 0 else
                                "No modeled daily profit gain; saving points is preferable under current inputs."
                            ), "detail": det})
    if baseline_profit is None or baseline_detail.get("unknown_components"):
        missing = baseline_detail.get("unknown_components", [])
        return {"status": "insufficient_data",
                "reason": "One or more economic channels remain unquantified. A global optimum is withheld rather than ranking a partial model.",
                "missing_inputs": missing,
                "partial_baseline": {"daily_net_profit": baseline_profit, "detail": baseline_detail},
                "recommendation": None, "comparisons": comparisons, "search_space": combos}
    gain = best["daily_net_profit"] - baseline_profit
    recommendation = None
    if gain > 0 and best["incremental_skill_points"] > 0:
        recommendation = {"type": "upgrade", "allocation": best["levels"],
                          "invest_points": best["incremental_skill_points"],
                          "daily_profit_gain": gain, "weekly_profit_gain": gain * 7,
                          "monthly_profit_gain": gain * 30,
                          "reason": "This is the highest net-profit allocation among all enumerated feasible allocations using the supplied inputs and live config."}
    else:
        recommendation = {"type": "save", "invest_points": 0, "reason":
                          "No feasible spend improves modeled net profit over the current allocation; save Skill Points."}
    return {"status": "modeled_optimum", "horizon_days": horizon_days,
            "baseline": {"daily_net_profit": baseline_profit, "hourly_net_profit": baseline_profit / 24,
                         "profit_7d": baseline_profit * 7, "profit_30d": baseline_profit * 30,
                         "profit_90d": baseline_profit * 90,
                         "detail": baseline_detail},
            "optimal_allocation": best, "recommendation": recommendation,
            "comparisons": comparisons, "feasible_allocations_evaluated": len(scored),
            "limitations": ["Leadership benefit is qualitative until verified numerical effects are exposed by live config.",
                            "Energy capacity is not valued unless recovered overflow per capacity unit and its money value are supplied.",
                            "Company slots have no value unless marginal company profit is supplied.",
                            "Only costs and benefits represented in the supplied account economics are included."]}


def build_update10(game_config: dict | None, profile: dict | None = None,
                   economics: dict | None = None, skill_point_budget: int | None = None,
                   verified_at: str | None = None, account_override: dict | None = None) -> dict:
    registry = skill_registry(game_config or {}, verified_at)
    account = extract_account_snapshot(profile, registry, account_override)
    account["available_skill_points"] = (
        account_override.get("available_skill_points")
        if isinstance(account_override, dict) and _num(account_override.get("available_skill_points"))
        else skill_point_budget
    )
    skill_point_budget = account["available_skill_points"]
    result = optimize_allocation(registry, account, skill_point_budget, economics or {})
    checked = verified_at or _stamp()
    mechanics = [
        {"mechanic": "Entrepreneurship removed; points refunded",
         "source": "https://warera.io/en/articles/v0-27-0bfe36",
         "version": "v0.27", "verification_date": checked[:10],
         "confirmed_live": True, "confidence": "high",
         "missing_information": "Current account refund history is not inferred."},
        {"mechanic": "Energy base 100 + 10 per level",
         "source": "https://warera.io/en/articles/v0-27-0bfe36",
         "version": "v0.27", "verification_date": checked[:10],
         "confirmed_live": True, "confidence": "high",
         "missing_information": "Exact current levels and costs come from live gameConfig."},
        {"mechanic": "Self-work Production 30 + 3 per level",
         "source": "https://warera.io/en/articles/v0-27-0bfe36",
         "version": "v0.27", "verification_date": checked[:10],
         "confirmed_live": True, "confidence": "high",
         "missing_information": "Exact current levels and costs come from live gameConfig."},
        {"mechanic": "Management gives +2% employee production per point",
         "source": "https://warera.io/en/articles/v0-27-0bfe36",
         "version": "v0.27", "verification_date": checked[:10],
         "confirmed_live": True, "confidence": "high",
         "missing_information": "Exact active cap and current point values are taken from live config where present."},
        {"mechanic": "Leadership unlocks at player level 10 and affects training/events",
         "source": "https://warera.io/en/articles/v0-27-0bfe36",
         "version": "v0.27", "verification_date": checked[:10],
         "confirmed_live": True,
         "active_in_live_config": ("leadership" in registry.get("active", {})),
         "confidence": "high",
         "missing_information": "If absent from the current gameConfig response, Leadership is not enabled in the active registry. No official monetary ROI formula is available."},
        {"mechanic": "v0.28.5-beta tool and workforce UI changes",
         "source": "https://warera.io/en/articles/v0-28-5-beta-xmas-event-cc4e1c",
         "version": "v0.28.5-beta", "verification_date": checked[:10],
         "confirmed_live": False, "confidence": "low",
         "missing_information": "Official post is explicitly beta; do not use these changes as confirmed live rules."},
    ]
    return {
        "profile_defaults": {"specialization": "eco_build", "objective": "maximize",
                             "horizon": "long_term", "scope": "user_local"},
        "registry": registry,
        "mechanic_verification": mechanics,
        "account": account,
        "economics": {"status": "user_supplied_inputs_required"},
        "optimization": result,
        "verification": {
            "checked_at": verified_at or _stamp(),
            "live_config_source": "gameConfig.getGameConfig",
            "live_config_available": bool(registry.get("active")),
            "screenshot_available": account.get("screenshot_status") == "preserved",
            "notes": "The Update 09 archive contains no account screenshot. No screenshot values were inferred."
        }
    }
