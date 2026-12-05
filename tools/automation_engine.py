#!/usr/bin/env python3
"""Website-first monitoring, alert summaries and daily/weekly reports."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def config_fingerprint(value: Any) -> str | None:
    if not isinstance(value, (dict, list)):
        return None
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _price_weekly_changes(history: Any, now: int) -> dict:
    rows = [x for x in history if isinstance(x, dict) and isinstance(x.get("t"), (int, float)) and isinstance(x.get("prices"), dict)] if isinstance(history, list) else []
    cutoff = now - 7 * 86400
    recent = [x for x in rows if x["t"] >= cutoff]
    if len(recent) < 2:
        return {"status": "INSUFFICIENT_HISTORY", "snapshots": len(recent), "top_risers": [], "top_fallers": [],
                "note": "At least two price snapshots within the last seven days are required."}
    first, last = recent[0], recent[-1]
    changes = []
    for code, end in last["prices"].items():
        start = first["prices"].get(code)
        if _num(start) is None or _num(end) is None or float(start) <= 0:
            continue
        delta = (float(end) - float(start)) / float(start) * 100
        changes.append({"item_code": str(code), "start_price": float(start), "end_price": float(end), "change_pct": round(delta, 3)})
    changes.sort(key=lambda x: x["change_pct"], reverse=True)
    return {"status": "AVAILABLE", "snapshots": len(recent), "period_start": int(first["t"]),
            "period_end": int(last["t"]), "items_compared": len(changes),
            "top_risers": changes[:5], "top_fallers": sorted(changes, key=lambda x: x["change_pct"])[:5],
            "note": "Change is measured between the first and last collected price snapshots in the rolling seven-day window; it is historical, not a forecast."}


def _entity_changes(data: dict, db_path: str | Path | None) -> list[dict]:
    if not db_path:
        return []
    try:
        from .intelligence_store import get_entity_history
    except Exception:
        return []
    analytics = data.get("analytics") if isinstance(data.get("analytics"), dict) else {}
    economy = analytics.get("economy_intelligence") if isinstance(analytics.get("economy_intelligence"), dict) else {}
    definitions = [
        ("company_economy", economy.get("company_comparison", []), "company_id",
         ("modeled_net_profit_per_hour", "contribution_after_payroll_per_hour", "production_points_per_hour", "employee_count")),
        ("employee_economy", economy.get("employee_comparison", []), "employee_id",
         ("production_stat", "luck", "responsibility", "happiness", "estimated_production_points_per_hour", "estimated_wage_per_hour", "contribution_before_shared_costs_per_hour")),
        ("country", data.get("countries", []), "_id",
         ("money", "currentDevelopment", "averageDevelopment", "coreDevelopment", "currentPopulation", "rankings.countryWealth.value", "rankings.weeklyCountryDamages.value")),
        ("alliance", data.get("alliances", []), "_id",
         ("currentDevelopment", "averageDevelopment", "coreDevelopment", "rankings.alliancePopulation.value", "rankings.allianceWeeklyDamages.value", "rankings.allianceDamages.value")),
        ("battle", (data.get("battles", {}).get("items", []) if isinstance(data.get("battles"), dict) else data.get("battles", [])), "_id",
         ("currentRound.number", "currentRound.attacker.damages", "currentRound.attacker.hitCount", "currentRound.defender.damages", "currentRound.defender.hitCount")),
    ]
    changes = []
    for entity_type, current_rows, id_key, metrics in definitions:
        for entity in current_rows if isinstance(current_rows, list) else []:
            if not isinstance(entity, dict) or not entity.get(id_key):
                continue
            entity_id = str(entity[id_key])
            history = get_entity_history(entity_type, entity_id, db_path=db_path, limit=2)
            if len(history) < 2:
                continue
            old = history[-2].get("values", {})
            current = history[-1].get("values", {})
            for metric in metrics:
                before, after = _num(old.get(metric)), _num(current.get(metric))
                if before is not None and after is not None and before != after:
                    changes.append({"category": entity_type, "entity_id": entity_id,
                                    "name": entity.get("name") or entity.get("username") or entity_id,
                                    "metric": metric, "previous": before, "current": after,
                                    "delta": round(after-before, 4),
                                    "delta_pct": round((after-before)/abs(before)*100, 3) if before else None,
                                    "evidence": f"SQLite daily {entity_type} snapshots"})
    rankings = data.get("rankings") if isinstance(data.get("rankings"), dict) else {}
    for ranking_type, group in rankings.items():
        ranking_rows = group.get("items", []) if isinstance(group, dict) else []
        entity_type = f"ranking_{ranking_type}"
        for item in ranking_rows if isinstance(ranking_rows, list) else []:
            if not isinstance(item, dict):
                continue
            entity_id = item.get("user") or item.get("country") or item.get("_id")
            if entity_id is None:
                continue
            history = get_entity_history(entity_type, str(entity_id), db_path=db_path, limit=2)
            if len(history) < 2:
                continue
            old, current = history[-2].get("values", {}), history[-1].get("values", {})
            for metric in ("rank", "value"):
                before, after = _num(old.get(metric)), _num(current.get(metric))
                if before is not None and after is not None and before != after:
                    changes.append({"category": "ranking", "entity_id": str(entity_id),
                                    "name": str(entity_id), "ranking_type": ranking_type,
                                    "metric": metric, "previous": before, "current": after,
                                    "delta": round(after-before, 4),
                                    "delta_pct": round((after-before)/abs(before)*100, 3) if before else None,
                                    "evidence": f"SQLite daily {entity_type} snapshots"})
    return changes[:150]


def _dedupe_change_events(events: list[dict], state_path: str | Path | None, now: int, cooldown_hours: float = 24) -> list[dict]:
    if not state_path:
        return events
    path = Path(state_path)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(state, dict):
            state = {}
    except (OSError, ValueError, TypeError):
        state = {}
    cooldown = max(0.0, float(cooldown_hours)) * 3600
    fresh = []
    for event in events:
        key = str(event.get("event_id") or "")
        if not key:
            continue
        previous = state.get(key, {})
        if not isinstance(previous, dict) or not previous or now - int(previous.get("t", 0)) >= cooldown:
            fresh.append(event)
            state[key] = {"t": now}
    cutoff = now - 90 * 86400
    state = {k: v for k, v in state.items() if isinstance(v, dict) and int(v.get("t", 0)) >= cutoff}
    path.write_text(json.dumps(state, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return fresh


def build_automation(data: Any, history: Any, active_signals: Any = None, new_signals: Any = None,
                     previous_config_hash: str | None = None, current_config_hash: str | None = None,
                     now: int | None = None, db_path: str | Path | None = None,
                     state_path: str | Path | None = None, change_threshold: float = 0,
                     change_cooldown_hours: float = 24) -> dict:
    data = data if isinstance(data, dict) else {}
    analytics = data.get("analytics") if isinstance(data.get("analytics"), dict) else {}
    now = int(now if now is not None else datetime.now(timezone.utc).timestamp())
    errors = data.get("errors") if isinstance(data.get("errors"), dict) else {}
    updated = _num(data.get("updated"))
    age = max(0, now-int(updated)) if updated is not None else None
    quality = analytics.get("quality") if isinstance(analytics.get("quality"), dict) else {}
    market = analytics.get("order_book") if isinstance(analytics.get("order_book"), dict) else {}
    economy = analytics.get("economy_intelligence") if isinstance(analytics.get("economy_intelligence"), dict) else {}
    military = analytics.get("military") if isinstance(analytics.get("military"), dict) else {}
    countries = analytics.get("countries") if isinstance(analytics.get("countries"), dict) else {}
    alliances = analytics.get("alliances") if isinstance(analytics.get("alliances"), dict) else {}
    rankings = data.get("rankings") if isinstance(data.get("rankings"), dict) else {}
    ranking_rows = sum(len(v.get("items", [])) if isinstance(v, dict) and isinstance(v.get("items"), list) else 0 for v in rankings.values())

    def status(ok: bool, partial: bool = False) -> str:
        return "AVAILABLE" if ok and not partial else "PARTIAL" if ok else "UNAVAILABLE"

    monitoring = {
        "market_prices": {"status": status(bool(data.get("prices"))), "observed": len(data.get("prices", {})) if isinstance(data.get("prices"), dict) else 0},
        "trading_orders": {"status": status(bool(data.get("orders"))), "observed": sum(len(v) if isinstance(v, list) else 1 for v in data.get("orders", {}).values()) if isinstance(data.get("orders"), dict) else 0},
        "company_performance": {"status": status(bool(economy.get("company_comparison"))), "observed": economy.get("companies_observed", 0)},
        "employee_statistics": {"status": status(bool(economy.get("employee_comparison"))), "observed": economy.get("employees_observed", 0)},
        "country_statistics": {"status": status(bool(data.get("countries"))), "observed": countries.get("countries_observed", 0)},
        "alliance_statistics": {"status": status(bool(data.get("alliances"))), "observed": alliances.get("alliances_observed", 0)},
        "battle_activity": {"status": status(bool(data.get("battles")), bool(military.get("cursor_available"))), "observed": military.get("active_battles_observed", 0)},
        "rankings": {"status": status(bool(rankings)), "observed": ranking_rows, "ranking_types": len(rankings)},
        "game_configuration": {"status": status(current_config_hash is not None), "changed": bool(previous_config_hash and current_config_hash and previous_config_hash != current_config_hash),
                               "fingerprint": current_config_hash},
    }
    active = []
    for key, message in (active_signals.items() if isinstance(active_signals, dict) else []):
        category = str(key).split(":", 1)[0]
        active.append({"id": str(key), "category": category, "message": str(message), "priority": "high" if category in ("buy_below", "sell_above") else "normal"})
    fresh = [{"id": str(pair[0]), "message": str(pair[1])}
             for pair in (new_signals if isinstance(new_signals, (list, tuple)) else [])
             if isinstance(pair, (list, tuple)) and len(pair) == 2]
    weekly = _price_weekly_changes(history, now)
    company_changes = _entity_changes(data, db_path)
    change_events = []
    for change in company_changes:
        if abs(change.get("delta", 0)) < max(0.0, float(change_threshold)):
            continue
        event = dict(change)
        event["event_id"] = f"{change['category']}:{change['entity_id']}:{change['metric']}:{datetime.fromtimestamp(now, timezone.utc).date()}:{change['delta']}"
        event["priority"] = "normal"
        change_events.append(event)
    if previous_config_hash and current_config_hash and previous_config_hash != current_config_hash:
        change_events.append({"event_id": f"game_config:{current_config_hash}", "category": "game_configuration",
                              "metric": "fingerprint", "previous": previous_config_hash, "current": current_config_hash,
                              "priority": "high", "evidence": "gameConfig.getGameConfig response changed"})
    fresh_change_events = _dedupe_change_events(change_events, state_path, now, change_cooldown_hours)
    daily = {
        "date_utc": datetime.fromtimestamp(now, timezone.utc).date().isoformat(),
        "data_updated": int(updated) if updated is not None else None,
        "data_age_seconds": age,
        "data_quality_status": quality.get("status", "UNAVAILABLE"),
        "api_errors": len(errors),
        "market_items": len(data.get("prices", {})) if isinstance(data.get("prices"), dict) else 0,
        "active_market_alerts": len(active),
        "new_market_alerts": len(fresh),
        "observed_change_events": len(change_events),
        "new_change_events": len(fresh_change_events),
        "companies_observed": economy.get("companies_observed", 0),
        "employees_observed": economy.get("employees_observed", 0),
        "active_battles_observed": military.get("active_battles_observed", 0),
        "countries_observed": countries.get("countries_observed", 0),
        "alliances_observed": alliances.get("alliances_observed", 0),
        "ranking_rows_observed": ranking_rows,
        "recommendations": (analytics.get("personal_strategy", {}).get("recommendations", [])
                            if isinstance(analytics.get("personal_strategy"), dict) else [])[:8],
    }
    weekly_report = {
        "generated_at": now, "market_price_trends": weekly,
        "company_changes_observed": company_changes,
        "note": "Weekly summary is based only on available rolling price history and archived company snapshots. Other sections are reported as unavailable when no comparable history exists.",
    }
    return {
        "generated_at": now,
        "status": "WARNING" if errors or quality.get("status") in ("warning", "error") or age is None or age > 6*3600 else "HEALTHY",
        "data_freshness": {"last_update": int(updated) if updated is not None else None, "age_seconds": age,
                           "stale": age is None or age > 6*3600},
        "monitoring": monitoring,
        "active_alerts": active[:100],
        "new_alerts": fresh[:100],
        "observed_change_events": change_events[:100],
        "new_change_events": fresh_change_events[:100],
        "daily_report": daily,
        "weekly_report": weekly_report,
        "report_history_days": 90,
        "automation_errors": errors,
        "configuration_change": monitoring["game_configuration"],
        "delivery": "website_dashboard_only",
        "limitations": ["Only API-supported fields are monitored.",
                        "Historical company changes require at least two saved daily snapshots.",
                        "No actual user decisions are assumed; strategy effectiveness requires manually recorded decisions and later observed outcomes."],
    }


def append_report_history(automation: dict, path: str | Path, now: int | None = None, keep_days: int = 90) -> dict:
    path = Path(path)
    try:
        history = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(history, dict):
            history = {"daily": [], "weekly": []}
    except (OSError, ValueError, TypeError):
        history = {"daily": [], "weekly": []}
    daily = history.get("daily") if isinstance(history.get("daily"), list) else []
    weekly = history.get("weekly") if isinstance(history.get("weekly"), list) else []
    report = automation.get("daily_report", {})
    date_key = report.get("date_utc")
    if date_key:
        daily = [x for x in daily if not isinstance(x, dict) or x.get("date_utc") != date_key]
        daily.append(report)
    week_key = datetime.fromtimestamp(int(now or automation.get("generated_at") or 0), timezone.utc).strftime("%G-W%V")
    weekly = [x for x in weekly if not isinstance(x, dict) or x.get("week_key") != week_key]
    weekly.append({"week_key": week_key, **(automation.get("weekly_report") or {})})
    cutoff = int(now or automation.get("generated_at") or 0) - keep_days * 86400
    daily = [x for x in daily if isinstance(x, dict) and _num(x.get("data_updated")) is not None and x["data_updated"] >= cutoff]
    weekly = weekly[-14:]
    result = {"daily": daily, "weekly": weekly, "retention_days": keep_days}
    path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return {"daily_reports": len(daily), "weekly_reports": len(weekly), "retention_days": keep_days}
