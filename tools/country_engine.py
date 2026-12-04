#!/usr/bin/env python3
"""Descriptive country comparisons based only on fields in data.json."""
from __future__ import annotations
from .scoring import percentile_scores


def _metric(country: dict, key: str):
    value = country.get("rankings", {}).get(key, {}) if isinstance(country.get("rankings"), dict) else {}
    return value.get("value") if isinstance(value, dict) else None


def _rank(country: dict, key: str):
    value = country.get("rankings", {}).get(key, {}) if isinstance(country.get("rankings"), dict) else {}
    return value.get("rank") if isinstance(value, dict) else None


def analyze_countries(countries: list, regions: list | None = None, focus_country: dict | None = None, focus_history: list | None = None) -> dict:
    rows = [c for c in countries if isinstance(c, dict)] if isinstance(countries, list) else []
    region_rows = [r for r in (regions or []) if isinstance(r, dict)]
    region_counts = {}
    for r in region_rows:
        cid = r.get("country")
        if cid:
            region_counts[str(cid)] = region_counts.get(str(cid), 0) + 1
    metrics = ("countryWealth", "countryActivePopulation", "countryDevelopment", "weeklyCountryDamages", "countryDamages")
    leaders = {}
    for metric in metrics:
        valid = [(c.get("name") or c.get("_id"), _metric(c, metric)) for c in rows]
        valid = [(n, v) for n, v in valid if isinstance(v, (int, float)) and not isinstance(v, bool)]
        leaders[metric] = [{"name": n, "value": round(v, 2)} for n, v in sorted(valid, key=lambda x: x[1], reverse=True)[:5]]
    # Relative index combines only ranking values present in this snapshot.
    components = []
    for metric in ("countryWealth", "countryActivePopulation", "countryDevelopment", "weeklyCountryDamages"):
        score_map = percentile_scores([{"id": c.get("_id"), "value": _metric(c, metric)} for c in rows], "value")
        components.append(score_map)
    composite = {}
    for c in rows:
        cid = str(c.get("_id", ""))
        values = [m[cid] for m in components if cid in m]
        if values:
            composite[cid] = round(sum(values) / len(values), 2)
    composite_names = {str(c.get("_id")): c.get("name") for c in rows}
    composite_top = [{"id": cid, "name": composite_names.get(cid), "score": score}
                     for cid, score in sorted(composite.items(), key=lambda x: x[1], reverse=True)[:10]]
    focus = None
    if isinstance(focus_country, dict):
        cid = str(focus_country.get("_id", ""))
        focus = {
            "name": focus_country.get("name"),
            "allies_count": len(focus_country.get("allies", [])) if isinstance(focus_country.get("allies"), list) else None,
            "wars_with_count": len(focus_country.get("warsWith", [])) if isinstance(focus_country.get("warsWith"), list) else None,
            "regions_observed": region_counts.get(cid, 0),
            "wealth_rank": _rank(focus_country, "countryWealth"),
            "active_population_rank": _rank(focus_country, "countryActivePopulation"),
        }
        metric_paths = {
            "wealth": "rankings.countryWealth.value",
            "active_population": "rankings.countryActivePopulation.value",
            "development": "rankings.countryDevelopment.value",
            "weekly_damages": "rankings.weeklyCountryDamages.value",
        }
        def nested(obj, path):
            value = obj
            for part in path.split("."):
                value = value.get(part) if isinstance(value, dict) else None
            return value
        prior = (focus_history or [])[-1] if focus_history else None
        previous_values = prior.get("values", {}) if isinstance(prior, dict) else {}
        changes = {}
        for label, path in metric_paths.items():
            current_value = nested(focus_country, path)
            previous_value = previous_values.get(path)
            if (isinstance(current_value, (int, float)) and not isinstance(current_value, bool)
                    and isinstance(previous_value, (int, float)) and not isinstance(previous_value, bool)):
                changes[label] = {"current": round(current_value, 2), "previous": round(previous_value, 2),
                                  "delta": round(current_value - previous_value, 2),
                                  "previous_day": prior.get("day")}
        focus["trend"] = {"baseline_available": bool(changes), "changes": changes,
                          "note": None if changes else "لا توجد لقطة يومية سابقة صالحة لهذه الدولة بعد."}
        focus["history_points"] = len(focus_history or [])
    return {"countries_observed": len(rows), "regions_observed": len(region_rows), "leaders": leaders, "relative_index_top10": composite_top, "focus_country": focus,
            "method": "Relative index averages available percentile ranks for wealth, active population, development and weekly damages; it is descriptive, not an official game rank."}
