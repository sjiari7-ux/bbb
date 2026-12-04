#!/usr/bin/env python3
"""Descriptive player analytics from cached citizen records and daily snapshots."""
from __future__ import annotations
from collections import Counter
from datetime import datetime, timezone
from statistics import median


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _timestamp(value):
    if _number(value):
        return int(value)
    if isinstance(value, str) and value:
        try:
            return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
        except (ValueError, TypeError, OverflowError):
            return None
    return None


def _metric(row, *keys):
    for key in keys:
        value = row.get(key)
        if _number(value) and value >= 0:
            return value
    return None


def build_player_snapshot(citizens: dict, timestamp: int | None = None) -> dict:
    """Build a compact daily baseline from the citizen cache, not the lite user list."""
    stamp = int(timestamp or datetime.now(timezone.utc).timestamp())
    users = {}
    if isinstance(citizens, dict):
        for key, row in citizens.items():
            if not isinstance(row, dict):
                continue
            player_id = row.get("_id") or key
            if not player_id:
                continue
            users[str(player_id)] = {
                "n": row.get("username") or row.get("name"),
                "l": _metric(row, "leveling.level", "level"),
                "xp": _metric(row, "leveling.totalXp", "leveling.xp", "totalXp"),
                "dm": _metric(row, "stats.damagesCount", "damagesCount"),
            }
    return {"t": stamp, "u": users}


def _growth(snapshots: list, now: int) -> dict:
    valid = []
    for snap in snapshots if isinstance(snapshots, list) else []:
        if isinstance(snap, dict) and _number(snap.get("t")) and isinstance(snap.get("u"), dict):
            valid.append(snap)
    valid.sort(key=lambda x: x["t"])
    if len(valid) < 2:
        return {"baseline_available": False, "snapshots_used": len(valid), "players_compared": 0,
                "period_hours": None, "top_xp_growth": [], "top_level_growth": [],
                "note": "Historical growth needs at least two valid daily snapshots."}

    latest = valid[-1]
    previous = next((s for s in reversed(valid[:-1]) if s["t"] < latest["t"]), None)
    if previous is None:
        return {"baseline_available": False, "snapshots_used": len(valid), "players_compared": 0,
                "period_hours": None, "top_xp_growth": [], "top_level_growth": [],
                "note": "No earlier snapshot is available for comparison."}

    rows_xp, rows_level = [], []
    compared = 0
    metric_pairs = 0
    old_users, new_users = previous["u"], latest["u"]
    for player_id in old_users.keys() & new_users.keys():
        old, new = old_users[player_id], new_users[player_id]
        if not isinstance(old, dict) or not isinstance(new, dict):
            continue
        compared += 1
        name = new.get("n") or old.get("n") or "Unknown"
        for field, target in (("xp", rows_xp), ("l", rows_level)):
            before, after = old.get(field), new.get(field)
            if _number(before) and _number(after):
                metric_pairs += 1
                delta = after - before
                if delta > 0:
                    target.append({"id": player_id, "name": name, "gain": delta, "before": before, "after": after})
    rows_xp.sort(key=lambda x: (-x["gain"], str(x["name"]).lower()))
    rows_level.sort(key=lambda x: (-x["gain"], str(x["name"]).lower()))
    hours = round((latest["t"] - previous["t"]) / 3600, 1)
    baseline = metric_pairs > 0
    return {"baseline_available": baseline, "snapshots_used": len(valid), "players_compared": compared,
            "metric_pairs": metric_pairs, "period_hours": hours,
            "top_xp_growth": rows_xp[:10], "top_level_growth": rows_level[:10],
            "note": ("Growth is the observed difference between the two latest valid snapshots; it is not a live ranking."
                     if baseline else "The snapshots overlap, but no player has a comparable XP or level value in both yet. A new valid daily baseline is needed.")}


def analyze_players(citizens: dict, users: list | None = None, now: int | None = None,
                    snapshots: list | None = None) -> dict:
    rows = list(citizens.values()) if isinstance(citizens, dict) else []
    rows = [r for r in rows if isinstance(r, dict)]
    total = len(rows)
    levels = [r.get("leveling.level") for r in rows if _number(r.get("leveling.level")) and r.get("leveling.level") >= 0]
    countries = Counter(str(r.get("country")) for r in rows if r.get("country"))
    active = sum(r.get("isActive") is True for r in rows)
    current = int(now or datetime.now(timezone.utc).timestamp())
    fresh_cutoff = current - 7 * 86400
    recently_seen = 0
    for row in rows:
        ts = _timestamp(row.get("dates.lastConnectionAt")) or _timestamp(row.get("_ts"))
        if ts is not None and fresh_cutoff <= ts <= current + 300:
            recently_seen += 1
    ranked = sorted((r for r in rows if _number(r.get("leveling.level"))),
                    key=lambda r: r.get("leveling.level", 0), reverse=True)
    leaders = [{"id": r.get("_id"), "name": r.get("username") or "Unknown",
                "level": r.get("leveling.level"), "country_id": r.get("country")} for r in ranked[:10]]
    return {
        "source": "citizens.json", "cached_players": total,
        "listed_users": len(users) if isinstance(users, list) else 0,
        "active_flagged": active, "seen_in_last_7d": recently_seen,
        "average_level": round(sum(levels) / len(levels), 2) if levels else None,
        "median_level": median(levels) if levels else None,
        "level_coverage": len(levels), "countries_covered": len(countries),
        "top_level_players": leaders,
        "growth": _growth(snapshots or [], current),
        "coverage_note": "This describes cached citizen records only; it is not a complete live population count.",
    }
