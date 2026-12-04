#!/usr/bin/env python3
"""Evidence-linked notices; intentionally avoids unsupported predictions."""
from __future__ import annotations


def build_recommendations(quality: dict, players: dict, countries: dict, alliances: dict) -> list[dict]:
    items = []
    for warning in (quality or {}).get("warnings", [])[:8]:
        items.append({"type": "data_quality", "priority": "high", "title": "Check data quality", "detail": warning,
                      "basis": "intelligence.quality"})
    if players.get("cached_players", 0) and players.get("seen_in_last_7d", 0) < players.get("cached_players", 0) * 0.25:
        items.append({"type": "coverage", "priority": "medium", "title": "Citizen cache may be stale",
                      "detail": "Less than a quarter of cached profiles have a recent observation timestamp.",
                      "basis": "citizens.json _ts timestamps"})
    if countries.get("countries_observed", 0) and not countries.get("leaders"):
        items.append({"type": "coverage", "priority": "low", "title": "Country rankings unavailable",
                      "detail": "No comparable ranking values were found in this snapshot.", "basis": "countries[].rankings"})
    if alliances.get("alliances_observed", 0) == 0:
        items.append({"type": "coverage", "priority": "low", "title": "No alliance data", "detail": "The current snapshot contains no alliance records.", "basis": "alliances"})
    if not items:
        items.append({"type": "status", "priority": "low", "title": "No data-quality alerts",
                      "detail": "No additional warnings were generated from the available snapshot.", "basis": "current snapshot"})
    return items
