#!/usr/bin/env python3
"""Preserve and compare imported War, Hybrid, Eco and custom skill builds.

This module compares verified Skill Levels only. It does not convert displayed
values into levels or pretend to calculate combat/economic ROI without a model.
"""
from __future__ import annotations


def analyze_build_profiles(payload: dict | None, personal_account: dict | None = None) -> dict:
    rows = payload.get("profiles", []) if isinstance(payload, dict) else []
    clean = []
    for i, row in enumerate(rows if isinstance(rows, list) else []):
        if not isinstance(row, dict):
            continue
        levels = row.get("skill_levels")
        if not isinstance(levels, dict):
            levels = {}
        normalized = {
            "id": str(row.get("id") or f"build-{i+1}"),
            "label": row.get("label") or row.get("username") or f"Build {i+1}",
            "player_id": row.get("player_id"),
            "specialization": row.get("specialization") if row.get("specialization") in ("eco_build", "war", "hybrid", "custom") else "custom",
            "skill_levels": {str(k): int(v) for k, v in levels.items()
                             if isinstance(v, int) and not isinstance(v, bool) and v >= 0},
            "source": row.get("source") or "user_import",
            "verified": row.get("verified") is True,
            "verified_at": row.get("verified_at"),
            "notes": row.get("notes"),
        }
        clean.append(normalized)
    counts = {}
    for row in clean:
        counts[row["specialization"]] = counts.get(row["specialization"], 0) + 1
    personal = (personal_account or {}).get("skill_levels", {})
    comparisons = []
    if isinstance(personal, dict):
        for row in clean:
            diffs = {}
            for skill in set(personal) | set(row["skill_levels"]):
                a, b = personal.get(skill), row["skill_levels"].get(skill)
                diffs[skill] = {"personal": a, "other": b,
                                "difference": (a - b) if isinstance(a, int) and isinstance(b, int) else None}
            comparisons.append({"build_id": row["id"], "label": row["label"],
                                "specialization": row["specialization"], "skill_differences": diffs})
    return {
        "profiles_count": len(clean),
        "by_specialization": counts,
        "profiles": clean,
        "comparisons_to_personal": comparisons,
        "scope": "Allocation comparison only. Combat/economic strength is not ranked without verified mechanics and complete build inputs.",
    }
