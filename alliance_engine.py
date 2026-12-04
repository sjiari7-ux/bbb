#!/usr/bin/env python3
"""Descriptive alliance intelligence based only on collected WarEra snapshots."""
from __future__ import annotations
from typing import Any


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _ranking(alliance: dict, key: str) -> tuple[float | None, int | None, str | None]:
    rankings = alliance.get("rankings") if isinstance(alliance.get("rankings"), dict) else {}
    item = rankings.get(key) if isinstance(rankings.get(key), dict) else {}
    value = _number(item.get("value"))
    rank = item.get("rank") if isinstance(item.get("rank"), int) else None
    tier = item.get("tier") if isinstance(item.get("tier"), str) else None
    return value, rank, tier


def analyze_alliances(alliances: list, history_by_id: dict | None = None, countries: list | None = None) -> dict:
    rows = [a for a in alliances if isinstance(a, dict)] if isinstance(alliances, list) else []
    history_by_id = history_by_id if isinstance(history_by_id, dict) else {}
    country_names = {str(c.get("_id") or c.get("id")): c.get("name") for c in (countries or [])
                     if isinstance(c, dict) and (c.get("_id") or c.get("id"))}
    metrics = {
        "population": "alliancePopulation", "weekly_damages": "allianceWeeklyDamages",
        "total_damages": "allianceDamages", "development": "allianceDevelopment",
        "weekly_damages_per_citizen": "allianceWeeklyDamagesPerCitizen",
    }
    out = []
    for alliance in rows:
        aid = str(alliance.get("_id") or alliance.get("id") or "")
        members = alliance.get("memberCountries") if isinstance(alliance.get("memberCountries"), list) else []
        valid_members = [m for m in members if isinstance(m, dict)]
        active = [m for m in valid_members if not m.get("suspended", False)]
        member_names = [country_names.get(str(m.get("country")), str(m.get("country")))
                        for m in active if m.get("country") is not None]
        values, ranks, tiers = {}, {}, {}
        for name, key in metrics.items():
            values[name], ranks[name], tiers[name] = _ranking(alliance, key)
        previous_rows = history_by_id.get(aid, [])
        previous = previous_rows[-1] if previous_rows else None
        previous_values = previous.get("values", {}) if isinstance(previous, dict) else {}
        changes = {}
        comparable_metrics = 0
        for metric, ranking_key in metrics.items():
            old = _number(previous_values.get(f"rankings.{ranking_key}.value"))
            current = values[metric]
            if old is not None and current is not None:
                comparable_metrics += 1
            changes[metric] = {"previous": old, "current": current,
                               "delta": round(current-old, 4) if old is not None and current is not None else None,
                               "previous_day": previous.get("day") if isinstance(previous, dict) else None}
        has_history = previous is not None and comparable_metrics > 0
        out.append({
            "id": aid or None, "name": alliance.get("name") or "Unknown", "tag": alliance.get("tag"),
            "leader_id": alliance.get("leader"), "created_at": alliance.get("createdAt"),
            "updated_at": alliance.get("updatedAt"), "member_countries": len(valid_members),
            "active_member_countries": len(active), "suspended_member_countries": len(valid_members)-len(active),
            "member_country_names": member_names, "current_development": _number(alliance.get("currentDevelopment")),
            "core_development": _number(alliance.get("coreDevelopment")),
            "average_development": _number(alliance.get("averageDevelopment")),
            "values": values, "ranks": ranks, "tiers": tiers,
            "history": {"baseline_available": has_history,
                        "baseline_day": previous.get("day") if isinstance(previous, dict) else None,
                        "comparable_metrics": comparable_metrics, "changes": changes,
                        "note": None if has_history else "لا توجد لقطة يومية سابقة تحتوي على مؤشرات قابلة للمقارنة لهذا التحالف."},
        })
    def sort_value(row, key):
        value = row["values"].get(key)
        return value if value is not None else -1
    top_population = sorted(out, key=lambda x: sort_value(x, "population"), reverse=True)
    top_weekly = sorted(out, key=lambda x: sort_value(x, "weekly_damages"), reverse=True)
    top_development = sorted(out, key=lambda x: sort_value(x, "development"), reverse=True)
    comparable = sum(1 for row in out if row["history"]["baseline_available"])
    return {
        "alliances_observed": len(rows), "alliances_with_history": comparable,
        "top_by_reported_population": top_population[:10],
        "top_by_weekly_damages": top_weekly[:10],
        "top_by_development": top_development[:10],
        "alliance_details": out,
        "note": "القيم والترتيبات من أحدث لقطة API؛ المقارنات التاريخية تصف لقطات يومية محفوظة فقط، وليست توقعات.",
    }
