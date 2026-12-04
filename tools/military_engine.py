#!/usr/bin/env python3
"""Descriptive military and active-battle analytics from collected WarEra snapshots.

No network calls are made here. The engine reports only fields present in data.json;
it does not infer unobserved hits, battle outcomes, or future results.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .scoring import percentile_scores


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



def _analyze_recent_combat_samples(battle_rows: list[dict]) -> dict:
    """Aggregate the bounded lastHits samples embedded in active battle rounds.

    These are recent samples, not a complete battle log or a player's lifetime stats.
    """
    players: dict[str, dict] = {}
    weapons: dict[str, dict] = {}
    gear: dict[str, dict] = {}
    total = 0
    known_miss_flags = 0
    misses = 0
    known_crit_flags = 0
    criticals = 0
    recorded_damage = 0.0
    known_damage = 0

    for battle in battle_rows:
        if battle.get("isActive") is not True:
            continue
        round_data = battle.get("currentRound") if isinstance(battle.get("currentRound"), dict) else {}
        for side_name in ("attacker", "defender"):
            side = round_data.get(side_name) if isinstance(round_data.get(side_name), dict) else {}
            hits = side.get("lastHits") if isinstance(side.get("lastHits"), list) else []
            for hit in hits:
                if not isinstance(hit, dict):
                    continue
                total += 1
                user_id = hit.get("user")
                if user_id is not None:
                    key = str(user_id)
                    row = players.setdefault(key, {
                        "user_id": key, "sampled_attempts": 0, "known_miss_flags": 0,
                        "missed_attempts": 0, "known_critical_flags": 0,
                        "critical_hits": 0, "recorded_damage_sum": 0.0,
                        "recorded_damage_rows": 0, "weapons": {},
                    })
                    row["sampled_attempts"] += 1
                else:
                    row = None

                missed = hit.get("isMissed")
                critical = hit.get("isCriticalHit")
                if isinstance(missed, bool):
                    known_miss_flags += 1
                    misses += int(missed)
                    if row is not None:
                        row["known_miss_flags"] += 1
                        row["missed_attempts"] += int(missed)
                if isinstance(critical, bool):
                    known_crit_flags += 1
                    criticals += int(critical)
                    if row is not None:
                        row["known_critical_flags"] += 1
                        row["critical_hits"] += int(critical)
                damage = _number(hit.get("damages"))
                if damage is not None:
                    known_damage += 1
                    recorded_damage += damage
                    if row is not None:
                        row["recorded_damage_sum"] += damage
                        row["recorded_damage_rows"] += 1

                weapon = hit.get("weapon") if isinstance(hit.get("weapon"), dict) else {}
                weapon_code = weapon.get("code")
                if weapon_code:
                    w = weapons.setdefault(str(weapon_code), {
                        "code": str(weapon_code), "sampled_attempts": 0,
                        "recorded_damage_sum": 0.0, "recorded_damage_rows": 0,
                    })
                    w["sampled_attempts"] += 1
                    if damage is not None:
                        w["recorded_damage_sum"] += damage
                        w["recorded_damage_rows"] += 1
                    if row is not None:
                        row["weapons"][str(weapon_code)] = row["weapons"].get(str(weapon_code), 0) + 1

                equipment = hit.get("equipments") if isinstance(hit.get("equipments"), list) else []
                if isinstance(weapon, dict) and weapon:
                    equipment = [weapon] + equipment
                for item in equipment:
                    if not isinstance(item, dict) or not item.get("code"):
                        continue
                    code = str(item["code"])
                    g = gear.setdefault(code, {
                        "code": code, "observed_samples": 0, "skill_values": {},
                        "state_values": [], "max_state_values": [],
                    })
                    g["observed_samples"] += 1
                    skills = item.get("skills") if isinstance(item.get("skills"), dict) else {}
                    for skill, value in skills.items():
                        numeric = _number(value)
                        if numeric is not None:
                            g["skill_values"].setdefault(skill, []).append(numeric)
                    state = _number(item.get("state"))
                    max_state = _number(item.get("maxState"))
                    if state is not None:
                        g["state_values"].append(state)
                    if max_state is not None:
                        g["max_state_values"].append(max_state)

    player_rows = []
    for row in players.values():
        row["recorded_damage_sum"] = round(row["recorded_damage_sum"], 2) if row["recorded_damage_rows"] else None
        row["recorded_damage_rows"] = row.pop("recorded_damage_rows")
        row["miss_rate_pct"] = round(100 * row["missed_attempts"] / row["known_miss_flags"], 2) if row["known_miss_flags"] else None
        row["critical_rate_pct"] = round(100 * row["critical_hits"] / row["known_critical_flags"], 2) if row["known_critical_flags"] else None
        row["weapons"] = [{"code": k, "sampled_attempts": v} for k, v in sorted(row["weapons"].items(), key=lambda kv: kv[1], reverse=True)]
        player_rows.append(row)
    player_rows.sort(key=lambda r: (r["recorded_damage_sum"] if r["recorded_damage_sum"] is not None else -1, r["sampled_attempts"]), reverse=True)

    weapon_rows = []
    for row in weapons.values():
        row["recorded_damage_sum"] = round(row["recorded_damage_sum"], 2) if row["recorded_damage_rows"] else None
        row["recorded_damage_rows"] = row.pop("recorded_damage_rows")
        row["recorded_damage_per_sample"] = round(row["recorded_damage_sum"] / row["recorded_damage_rows"], 2) if row["recorded_damage_rows"] and row["recorded_damage_sum"] is not None else None
        weapon_rows.append(row)
    weapon_rows.sort(key=lambda r: r["sampled_attempts"], reverse=True)

    gear_rows = []
    for row in gear.values():
        row["observed_skill_values"] = {k: {"min": min(v), "max": max(v)} for k, v in row.pop("skill_values").items() if v}
        row["average_state"] = round(sum(row["state_values"]) / len(row["state_values"]), 2) if row["state_values"] else None
        row["average_max_state"] = round(sum(row["max_state_values"]) / len(row["max_state_values"]), 2) if row["max_state_values"] else None
        row.pop("state_values")
        row.pop("max_state_values")
        gear_rows.append(row)
    gear_rows.sort(key=lambda r: r["observed_samples"], reverse=True)

    return {
        "status": "AVAILABLE" if total else "NO_SAMPLES",
        "sampled_hit_rows": total,
        "players_observed": len(player_rows),
        "miss_rate_pct": round(100 * misses / known_miss_flags, 2) if known_miss_flags else None,
        "critical_rate_pct": round(100 * criticals / known_crit_flags, 2) if known_crit_flags else None,
        "recorded_damage_sum": round(recorded_damage, 2) if known_damage else None,
        "known_miss_flags": known_miss_flags,
        "known_critical_flags": known_crit_flags,
        "known_damage_rows": known_damage,
        "top_players_by_sampled_damage": player_rows[:20],
        "weapon_comparison": weapon_rows[:20],
        "observed_equipment": gear_rows[:30],
        "scope_note": "Only lastHits embedded in the active battles returned by this API response are analyzed. This bounded recent sample is not a complete battle log, lifetime player profile, or controlled equipment test. Recorded damage is reported as supplied and is not reinterpreted for missed attempts.",
    }


def analyze_personal_military_profile(profile: Any, skills: Any = None, equipment: Any = None, player_id: str | None = None) -> dict:
    """Expose verified personal combat profile fields without calculating hidden effects."""
    profile = profile if isinstance(profile, dict) else None
    skills = skills if isinstance(skills, dict) else None
    equipment = equipment if isinstance(equipment, (dict, list)) else None
    if profile is None and skills is None and equipment is None:
        return {
            "status": "NOT_CONFIGURED" if not player_id else "UNAVAILABLE",
            "player_id": player_id,
            "note": "Set WARERA_PLAYER_ID to collect the personal profile, skills and equipped items. No player ID or usable response was available.",
        }

    gear_rows = []
    if isinstance(equipment, dict):
        for slot, item in equipment.items():
            if isinstance(item, dict):
                gear_rows.append({"slot": str(slot), **item})
    elif isinstance(equipment, list):
        gear_rows = [item for item in equipment if isinstance(item, dict)]

    profile = profile or {}
    return {
        "status": "AVAILABLE" if profile or skills or gear_rows else "PARTIAL",
        "player_id": player_id or profile.get("_id") or profile.get("id"),
        "username": profile.get("username"),
        "level": (profile.get("leveling") or {}).get("level") if isinstance(profile.get("leveling"), dict) else profile.get("level"),
        "military_rank": profile.get("militaryRank"),
        "skills": skills if skills is not None else profile.get("skills"),
        "current_values": profile.get("currentValues") if isinstance(profile.get("currentValues"), dict) else None,
        "stats": profile.get("stats") if isinstance(profile.get("stats"), dict) else None,
        "equipment": gear_rows,
        "equipment_count": len(gear_rows),
        "scope_note": "Profile, skills and equipped items are direct API fields. No combat formula, effective stat, armor reduction, dodge probability, energy cost or expected damage is calculated unless a verified live rule and all required inputs are available.",
    }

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
                (stamp for hit in recent_hits if isinstance(hit, dict)
                 for stamp in [_timestamp(hit.get("hitAt"))] if stamp is not None),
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
        "combat_samples": _analyze_recent_combat_samples(battle_rows),
        "method": "Battle damage and hit totals use current-round values when supplied, otherwise battle-side values. Country rankings use the API's weekly and total damage ranking values. Combat sample analysis uses only lastHits embedded in returned active rounds.",
    }
