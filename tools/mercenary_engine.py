#!/usr/bin/env python3
"""Mercenary market PROXY ranking from collected MU reputation and member counters.

A community mercenary tool ranks MUs with
    score = 0.6 * damageLeft / max(damageLeft) + 0.4 * log1p(reputation) / log1p(max(reputation))
(reproduced exactly on a capture of intel.warera.wiki, 2026-12-04). This project does not
collect `damageLeft`, so this engine substitutes the summed weekly member damage counter
from `muMember.getByMu`. The result is therefore a PROXY, not the community score:
  * the weights 0.6 / 0.4 and the log1p reputation term are the observed ones;
  * the damage term uses a different quantity, and whether `weeklyDamagesCount` is a damage
    amount or a hit count has not been verified against a live response;
  * buffs, debuffs, remaining damage and contract/bounty terms are not modelled.
Missing data stays unknown; nothing is estimated or zero-filled.
"""
from __future__ import annotations

from math import isfinite, log1p
from typing import Any

VERSION = "18.0.0"
WEIGHTS = {"damage": 0.6, "reputation": 0.4}
TOP_N = 50


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
        return None
    return float(value)


def build_mercenary_proxy(data: dict, now: int | None = None, member_limit: int | None = None) -> dict:
    """Rank MUs that have both a reputation value and collected member counters."""
    mus = data.get("mus") if isinstance(data, dict) else None
    members = data.get("mu_members") if isinstance(data, dict) else None
    auctions = data.get("merc_auctions") if isinstance(data, dict) else None
    mus = [m for m in mus if isinstance(m, dict)] if isinstance(mus, list) else []
    members = members if isinstance(members, dict) else {}

    with_rep = [m for m in mus if (_num(m.get("mercenaryReputation")) or 0) > 0]
    candidates = []
    for mu in mus:
        mu_id = mu.get("_id") or mu.get("id")
        agg = members.get(mu_id)
        reputation = _num(mu.get("mercenaryReputation"))
        weekly = _num(agg.get("weekly_damages_count")) if isinstance(agg, dict) else None
        if mu_id is None or reputation is None or weekly is None:
            continue
        candidates.append({
            "id": mu_id, "name": mu.get("name"), "country": mu.get("country"),
            "reputation": reputation, "weekly_damages_count": weekly,
            "members_observed": agg.get("members_observed"),
            "active_members_week": agg.get("active_members_week"),
            "member_list_partial": bool(agg.get("partial")),
        })

    max_damage = max((c["weekly_damages_count"] for c in candidates), default=0.0)
    max_rep_log = max((log1p(c["reputation"]) for c in candidates), default=0.0)
    for c in candidates:
        damage_term = c["weekly_damages_count"] / max_damage if max_damage > 0 else 0.0
        rep_term = log1p(c["reputation"]) / max_rep_log if max_rep_log > 0 else 0.0
        c["components"] = {"damage": round(damage_term, 6), "reputation": round(rep_term, 6)}
        c["score"] = round(WEIGHTS["damage"] * damage_term + WEIGHTS["reputation"] * rep_term, 6)
    candidates.sort(key=lambda c: (-c["score"], -c["reputation"], str(c["id"])))

    auction_items = auctions if isinstance(auctions, list) else None
    return {
        "engine": "WarEra Mercenary Market (proxy)",
        "version": VERSION,
        "generated_at": now,
        "status": "OK" if candidates else "NO_DATA",
        "is_community_score": False,
        "weights": dict(WEIGHTS),
        "items": candidates[:TOP_N],
        "coverage": {
            "mus_total": len(mus),
            "mus_with_reputation": len(with_rep),
            "mus_analyzed": len(candidates),
            "member_fetch_limit": member_limit,
            "truncated_by_limit": bool(member_limit is not None and len(with_rep) > member_limit),
            "auction_rows_observed": len(auction_items) if auction_items is not None else None,
        },
        "method": (
            "Proxy: 0.6 * weekly member damage counter / max + 0.4 * log1p(reputation) / log1p(max). "
            "Weights and the reputation term are community-observed; the damage term substitutes the "
            "weekly counter for the community tool's damageLeft."),
        "limitations": [
            "Not the community tool's score: damageLeft, damage3h, buff hours and contract terms are not collected.",
            "Whether weeklyDamagesCount is a damage amount or a hit count is unverified against a live response.",
            "muMember.getByMu and mercenaryContractAuction.getPaginatedAuctions input names come from a community client and are unverified live.",
            "Only the highest-reputation MUs are fetched per run to respect request limits; others are not ranked.",
        ],
    }
