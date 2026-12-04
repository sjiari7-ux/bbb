#!/usr/bin/env python3
"""Descriptive military and active-battle analytics from collected WarEra snapshots.

No network calls are made here. The engine reports only fields present in data.json;
it does not infer unobserved hits, battle outcomes, or future results.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from scoring import percentile_scores


def _items(value: Any) -> list[dict]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        for key in ("items", "results", "data"):
            if isinstance(value.get(key), list):
                return [item for item in value[key] if isinstance(item, dict)]
    return []


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _timestamp(value: Any) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return int(parsed.timestamp())
        except ValueError:
            return None
    return None


def _country_name(country_id: Any, countries_by_id: dict[str, dict]) -> str | None:
    if country_id is None:
        return None
    country = countries_by_id.get(str(country_id))
    return country.get("name") if country else None


def analyze_military(battles: Any, countries: Any = None, now: int | None = None) -> dict:
    """Summarize active battles and observed country military statistics."""
    battle_rows = _items(battles)
    country_rows = _items(countries)
    countries_by_id = {
        str(country.get("_id") or country.get("id")): country
        for country in country_rows
        if country.get("_id") or country.get("id")
    }

    active = []
    country_activity: dict[str, dict] = {}
    total_hits = 0
    known_hit_sides = 0
    total_damage = 0.0
    known_damage_battles = 0

    for battle in battle_rows:
        if battle.get("isActive") is not True:
            continue

        battle_id = battle.get("_id") or battle.get("id")
        round_data = battle.get("currentRound") if isinstance(battle.get("currentRound"), dict) else {}
        sides = {}
        last_activity = None

        for side_name in ("attacker", "defender"):
            base_side = battle.get(side_name) if isinstance(battle.get(side_name), dict) else {}
            round_side = round_data.get(side_name) if isinstance(round_data.get(side_name), dict) else {}
            country_id = round_side.get("country") or base_side.get("country")
            damages = _number(round_side.get("damages"))
            if damages is None:
                damages = _number(base_side.get("damages"))
            hits = _number(round_side.get("hitCount"))
            if hits is None:
                hits = _number(base_side.get("hitCount"))
            points = _number(round_side.get("points"))
            if points is None:
                points = _number(base_side.get("points"))
            hits_int = int(hits) if hits is not None and hits >= 0 else None
            damage_value = max(0.0, damages) if damages is not None else None

            recent_hits = round_side.get("lastHits") if isinstance(round_side.get("lastHits"), list) else []
            side_last_activity = max(
                (_timestamp(hit.get("hitAt")) for hit in recent_hits if isinstance(hit, dict)),
                default=None,
            )
            if side_last_activity is not None:
                last_activity = max(last_activity or side_last_activity, side_last_activity)

            sides[side_name] = {
                "country_id": str(country_id) if country_id is not None else None,
                "country": _country_name(country_id, countries_by_id),
                "region_id": base_side.get("region"),
                "damages": round(damage_value, 2) if damage_value is not None else None,
                "hit_count": hits_int,
                "points": round(points, 2) if points is not None else None,
                "won_rounds": base_side.get("wonRoundsCount") if isinstance(base_side.get("wonRoundsCount"), int) else None,
            }

            if country_id is not None:
                key = str(country_id)
                entry = country_activity.setdefault(key, {
                    "country_id": key,
                    "country": _country_name(country_id, countries_by_id),
                    "active_battles": 0,
                    "attacker_battles": 0,
                    "defender_battles": 0,
                    "observed_damage": 0.0,
                    "observed_hits": 0,
                    "damage_battles": 0,
                    "hit_sides": 0,
                })
                entry["active_battles"] += 1
                entry[f"{side_name}_battles"] += 1
                if damage_value is not None:
                    entry["observed_damage"] += damage_value
                    entry["damage_battles"] += 1
                if hits_int is not None:
                    entry["observed_hits"] += hits_int
                    entry["hit_sides"] += 1

        attacker = sides["attacker"]
        defender = sides["defender"]
        known_damage_sides = sum(1 for side in (attacker, defender) if side["damages"] is not None)
        battle_damage = sum(
            side["damages"] for side in (attacker, defender) if side["damages"] is not None
        )
        battle_hits = sum(
            side["hit_count"] for side in (attacker, defender) if side["hit_count"] is not None
        )
        if attacker["damages"] is not None or defender["damages"] is not None:
            known_damage_battles += 1
            total_damage += battle_damage
        total_hits += battle_hits
        known_hit_sides += sum(1 for side in (attacker, defender) if side["hit_count"] is not None)

        created_at = battle.get("createdAt")
        updated_at = battle.get("updatedAt")
        active.append({
            "id": str(battle_id) if battle_id is not None else None,
            "type": battle.get("type") or "unknown",
            "round_number": round_data.get("number") if isinstance(round_data.get("number"), int) else None,
            "round_active": round_data.get("isActive") if isinstance(round_data.get("isActive"), bool) else None,
            "rounds_to_win": battle.get("roundsToWin") if isinstance(battle.get("roundsToWin"), int) else None,
            "attacker": attacker,
            "defender": defender,
            "observed_damage": round(battle_damage, 2) if known_damage_sides else None,
            "observed_hits": battle_hits,
            "created_at": created_at,
            "updated_at": updated_at,
            "last_observed_hit_at": last_activity,
        })

    for entry in country_activity.values():
        entry["observed_damage"] = round(entry["observed_damage"], 2) if entry["damage_battles"] else None
        entry["observed_hits"] = entry["observed_hits"] if entry["hit_sides"] else None
        entry.pop("damage_battles", None)
        entry.pop("hit_sides", None)
    country_activity_rows = sorted(
        country_activity.values(),
        key=lambda row: (row["observed_damage"], row["observed_hits"]),
        reverse=True,
    )

    country_rankings = []
    for country in country_rows:
        rankings = country.get("rankings") if isinstance(country.get("rankings"), dict) else {}
        weekly = rankings.get("weeklyCountryDamages") if isinstance(rankings.get("weeklyCountryDamages"), dict) else {}
        total = rankings.get("countryDamages") if isinstance(rankings.get("countryDamages"), dict) else {}
        weekly_value = _number(weekly.get("value"))
        total_value = _number(total.get("value"))
        if weekly_value is None and total_value is None:
            continue
        country_rankings.append({
            "id": str(country.get("_id") or country.get("id") or ""),
            "name": country.get("name") or country.get("_id") or "Unknown",
            "weekly_damage": round(weekly_value, 2) if weekly_value is not None else None,
            "weekly_damage_rank": weekly.get("rank") if isinstance(weekly.get("rank"), int) else None,
            "total_damage": round(total_value, 2) if total_value is not None else None,
            "total_damage_rank": total.get("rank") if isinstance(total.get("rank"), int) else None,
        })
    country_rankings.sort(
        key=lambda row: (row["weekly_damage"] if row["weekly_damage"] is not None else -1),
        reverse=True,
    )

    cursor_available = bool(isinstance(battles, dict) and battles.get("nextCursor"))
    if not isinstance(battles, (dict, list)):
        status = "UNAVAILABLE"
    elif not battle_rows:
        status = "NO_DATA"
    elif not active:
        status = "NO_ACTIVE_BATTLES"
    else:
        status = "PARTIAL" if cursor_available else "AVAILABLE"

    active.sort(
        key=lambda row: (
            row["observed_damage"] if row["observed_damage"] is not None else -1,
            _timestamp(row.get("updated_at")) or 0,
        ),
        reverse=True,
    )
    return {
        "status": status,
        "generated_at": int(now) if now is not None else None,
        "active_battles_observed": len(active),
        "countries_in_active_battles": len(country_activity_rows),
        "observed_damage_total": round(total_damage, 2) if known_damage_battles else None,
        "observed_hit_total": total_hits if known_hit_sides else None,
        "battles_with_damage_data": known_damage_battles,
        "battle_scope": "Only active battles returned by the latest API response; this is not a complete battle archive.",
        "cursor_available": cursor_available,
        "top_active_battles": active[:10],
        "country_activity": country_activity_rows[:20],
        "country_damage_rankings": country_rankings[:10],
        "method": "Battle damage and hit totals use current-round values when supplied, otherwise battle-side values. Country rankings use the API's weekly and total damage ranking values.",
    }
