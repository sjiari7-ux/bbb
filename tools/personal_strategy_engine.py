#!/usr/bin/env python3
"""Personal strategy summaries and assumption-driven decision scenarios.

All scenario arithmetic uses inputs explicitly supplied by the user. No game
outcome, future market price, or hidden combat mechanic is predicted.
"""
from __future__ import annotations

from math import isfinite
from typing import Any

DEFAULT_PROFILE = {
    "profile": "economic_maximize",
    "primary_goal": "ECONOMIC",
    "priority": "MAXIMIZE",
    "horizon": "long_term",
}

ALLOWED_PROFILES = {
    "economic_maximize", "economic_stability", "military_maximize", "hybrid", "custom"
}


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        return None
    return float(value)


def normalize_profile(config: Any = None) -> dict:
    config = config if isinstance(config, dict) else {}
    profile = str(config.get("profile") or DEFAULT_PROFILE["profile"])
    if profile not in ALLOWED_PROFILES:
        profile = DEFAULT_PROFILE["profile"]
    primary_goal = str(config.get("primary_goal") or DEFAULT_PROFILE["primary_goal"]).upper()
    priority = str(config.get("priority") or DEFAULT_PROFILE["priority"]).upper()
    horizon = str(config.get("horizon") or DEFAULT_PROFILE["horizon"])
    if primary_goal not in {"ECONOMIC", "MILITARY", "HYBRID", "CUSTOM"}:
        primary_goal = DEFAULT_PROFILE["primary_goal"]
    if priority not in {"MAXIMIZE", "STABILITY", "BALANCED", "CUSTOM"}:
        priority = DEFAULT_PROFILE["priority"]
    return {"profile": profile, "primary_goal": primary_goal, "priority": priority,
            "horizon": horizon, "is_default": profile == DEFAULT_PROFILE["profile"] and
            primary_goal == DEFAULT_PROFILE["primary_goal"] and priority == DEFAULT_PROFILE["priority"]}


def simulate_scenario(scenario: Any) -> dict:
    """Evaluate a user-authored scenario over a fixed number of days."""
    if not isinstance(scenario, dict):
        raise ValueError("scenario must be an object")
    initial_cost = _num(scenario.get("initial_cost"))
    daily_net = _num(scenario.get("daily_net"))
    one_time_benefit = _num(scenario.get("one_time_benefit", 0))
    days = _num(scenario.get("days"))
    if any(v is None for v in (initial_cost, daily_net, one_time_benefit, days)):
        raise ValueError("initial_cost, daily_net, one_time_benefit and days must be finite numbers")
    if initial_cost < 0 or days <= 0 or not days.is_integer():
        raise ValueError("initial_cost must be non-negative and days must be a positive whole number")
    recurring_total = daily_net * days
    net_result = one_time_benefit + recurring_total - initial_cost
    best_daily = _num(scenario.get("best_case_daily_net"))
    worst_daily = _num(scenario.get("worst_case_daily_net"))
    best_result = one_time_benefit + best_daily * days - initial_cost if best_daily is not None else None
    worst_result = one_time_benefit + worst_daily * days - initial_cost if worst_daily is not None else None
    return {
        "name": str(scenario.get("name") or "Scenario"),
        "days": int(days),
        "initial_cost": round(initial_cost, 4),
        "one_time_benefit": round(one_time_benefit, 4),
        "daily_net": round(daily_net, 4),
        "recurring_net_total": round(recurring_total, 4),
        "estimated_net_result": round(net_result, 4),
        "best_case_net_result": round(best_result, 4) if best_result is not None else None,
        "worst_case_net_result": round(worst_result, 4) if worst_result is not None else None,
        "break_even_days": round((initial_cost - one_time_benefit) / daily_net, 2)
        if daily_net > 0 and initial_cost > one_time_benefit else 0 if one_time_benefit >= initial_cost else None,
        "assumptions": ["All amounts and daily net values are user-supplied assumptions.",
                        "No price forecast, probability, tax, risk or omitted cost is inferred.",
                        "Best/worst cases are shown only when their daily values are supplied."],
    }


def compare_scenarios(scenarios: Any) -> dict:
    rows = []
    errors = []
    for index, scenario in enumerate(scenarios if isinstance(scenarios, list) else []):
        try:
            rows.append(simulate_scenario(scenario))
        except (TypeError, ValueError) as exc:
            errors.append({"index": index, "error": str(exc)})
    rows.sort(key=lambda row: row["estimated_net_result"], reverse=True)
    return {
        "scenarios": rows,
        "best_by_user_supplied_assumptions": rows[0] if rows else None,
        "errors": errors,
        "note": "This is a mathematical comparison of user-entered assumptions, not a guaranteed outcome or investment recommendation.",
    }


def build_personal_strategy(data: Any, analytics: Any, config: Any = None) -> dict:
    data = data if isinstance(data, dict) else {}
    analytics = analytics if isinstance(analytics, dict) else {}
    profile = normalize_profile(config)
    optimizer = analytics.get("economic_optimizer") if isinstance(analytics.get("economic_optimizer"), dict) else {}
    account = optimizer.get("account") if isinstance(optimizer.get("account"), dict) else {}
    military = analytics.get("military") if isinstance(analytics.get("military"), dict) else {}
    military_profile = military.get("personal_profile") if isinstance(military.get("personal_profile"), dict) else {}
    economy = analytics.get("economy_intelligence") if isinstance(analytics.get("economy_intelligence"), dict) else {}
    strategy = analytics.get("strategy") if isinstance(analytics.get("strategy"), dict) else {}

    account_configured = bool(account.get("player_id") or account.get("username") or account.get("full_allocation_status") == "verified" or (isinstance(config, dict) and config.get("player_id_configured")))
    recs = []
    optimization = optimizer.get("optimization") if isinstance(optimizer.get("optimization"), dict) else {}
    if optimization.get("status") == "ok" and optimization.get("recommendation"):
        recs.append({"category": "skills", "action": "Review the economic skill allocation optimizer output",
                     "expected_result": "A verified allocation comparison is available from the configured economic model.",
                     "cost": optimization.get("recommendation"), "risk": "Depends on the accuracy and completeness of supplied account economics.",
                     "confidence": "model_output", "evidence": "analytics.economic_optimizer.optimization"})
    elif not account_configured:
        recs.append({"category": "account", "action": "Connect the exact player ID before generating account-specific advice",
                     "expected_result": "The collector can request the user's own profile, skills, companies and equipment.",
                     "cost": None, "risk": "No player ID is configured; current account allocation and resources remain unknown.",
                     "confidence": "high", "evidence": "WARERA_PLAYER_ID / economic_optimizer.account"})

    modeled = [c for c in economy.get("company_comparison", []) if isinstance(c, dict) and _num(c.get("modeled_net_profit_per_hour")) is not None]
    if modeled:
        ranked = sorted(modeled, key=lambda c: _num(c.get("modeled_net_profit_per_hour")) or 0, reverse=True)
        recs.append({"category": "companies", "action": "Compare companies with complete modeled net-profit inputs",
                     "expected_result": f"{ranked[0].get('name', 'Top modeled company')} has the highest modeled net profit/hour in the current supplied assumptions.",
                     "cost": None, "risk": "The result is conditional on measured sell-through, costs and other assumptions.",
                     "confidence": "conditional_model", "evidence": "analytics.economy_intelligence.company_comparison"})

    if military_profile.get("status") == "AVAILABLE":
        recs.append({"category": "military", "action": "Review the observed military profile and equipment condition",
                     "expected_result": f"{military_profile.get('equipment_count', 0)} equipped items and the returned skill fields are available for review.",
                     "cost": None, "risk": "No combat outcome or equipment upgrade ROI is inferred.",
                     "confidence": "high", "evidence": "analytics.military.personal_profile"})

    profile_focus = {
        "economic_maximize": "Prioritize measured long-term net economic profit; keep missing costs unknown.",
        "economic_stability": "Prioritize supported recurring economic performance and data completeness; no volatility model is assumed.",
        "military_maximize": "Prioritize verified military profile, equipment and observed combat data; no battle outcome is predicted.",
        "hybrid": "Review evidence-backed economic and military information together; no unsupported weighting is applied.",
        "custom": "Custom profile selected; define explicit weights before automated ranking is enabled.",
    }[profile["profile"]]
    return {
        "status": "ACCOUNT_CONFIGURED" if account_configured else "ACCOUNT_DATA_REQUIRED",
        "profile": profile,
        "profile_focus": profile_focus,
        "account": {
            "configured": account_configured,
            "player_id": account.get("player_id") or military_profile.get("player_id"),
            "username": account.get("username") or military_profile.get("username"),
            "skill_allocation_status": account.get("full_allocation_status", "unknown"),
            "companies_observed": account.get("companies_observed", economy.get("companies_observed", 0)),
            "military_profile_status": military_profile.get("status", "UNAVAILABLE"),
        },
        "recommendations": recs,
        "market_watch": (strategy.get("opportunity_radar") or [])[:8],
        "risk_watch": (strategy.get("risk_radar") or [])[:8],
        "explainability": "Recommendations require supporting fields in the current snapshot. Missing account fields, costs, mechanics or historical baselines remain unknown; no expected return is guaranteed.",
    }
