#!/usr/bin/env python3
"""Evidence-based strategy summaries and transparent scenario calculations.

This module is deliberately deterministic and network-free. It reports watch
signals from the supplied snapshot; it does not predict outcomes or issue
personalized financial instructions.
"""
from __future__ import annotations

from math import isfinite
from typing import Any


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        return None
    return float(value)


def _rows(value: Any) -> list[dict]:
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    if isinstance(value, dict):
        for key in ("items", "results", "data"):
            if isinstance(value.get(key), list):
                return [x for x in value[key] if isinstance(x, dict)]
    return []


def simulate_trade(quantity: Any, buy_price: Any, sell_price: Any, fee_pct: Any = 0) -> dict:
    """Calculate a hypothetical round-trip trade; fees apply to sale proceeds."""
    q, buy, sell, fee = map(_num, (quantity, buy_price, sell_price, fee_pct))
    if any(v is None for v in (q, buy, sell, fee)):
        raise ValueError("quantity, prices and fee must be finite numbers")
    if q <= 0 or buy < 0 or sell < 0 or fee < 0 or fee >= 100:
        raise ValueError("quantity must be positive; prices non-negative; fee in [0, 100)")
    cost = q * buy
    gross_revenue = q * sell
    fee_amount = gross_revenue * fee / 100
    net_revenue = gross_revenue - fee_amount
    profit = net_revenue - cost
    return {
        "quantity": q, "buy_cost": round(cost, 8), "gross_revenue": round(gross_revenue, 8),
        "fee_amount": round(fee_amount, 8), "net_revenue": round(net_revenue, 8),
        "net_profit": round(profit, 8),
        "return_pct": round(profit / cost * 100, 4) if cost else None,
        "break_even_sell_price": round(buy / (1 - fee / 100), 8),
        "assumptions": ["No production, transport, listing or other costs included.",
                        "Fee is applied only to sale proceeds.",
                        "This is a hypothetical calculation, not a price forecast."],
    }


def compare_decisions(options: list[dict]) -> dict:
    """Compare user-supplied scenarios with known numeric net_profit values."""
    clean = []
    for option in options if isinstance(options, list) else []:
        if not isinstance(option, dict):
            continue
        value = _num(option.get("net_profit"))
        if value is not None:
            clean.append({"name": str(option.get("name") or f"Option {len(clean)+1}"),
                          "net_profit": round(value, 8)})
    clean.sort(key=lambda x: x["net_profit"], reverse=True)
    return {"options": clean, "best_by_supplied_net_profit": clean[0] if clean else None,
            "note": "Ranking uses only the net_profit values supplied by the user; omitted costs or risks are not inferred."}


def build_strategy(data: dict, analytics: dict | None = None, now: int | None = None) -> dict:
    """Build daily priorities, opportunity/risk radar and a compact daily report."""
    data = data if isinstance(data, dict) else {}
    analytics = analytics if isinstance(analytics, dict) else {}
    priorities: list[dict] = []
    opportunities: list[dict] = []
    risks: list[dict] = []

    quality = analytics.get("quality") if isinstance(analytics.get("quality"), dict) else {}
    for warning in (quality.get("warnings") or [])[:5]:
        risks.append({"category": "data", "title": "Review data quality", "detail": str(warning),
                      "evidence": "analytics.quality.warnings", "confidence": "high"})
    for error in (quality.get("errors") or [])[:5]:
        risks.append({"category": "data", "title": "Data validation error", "detail": str(error),
                      "evidence": "analytics.quality.errors", "confidence": "high"})

    market = analytics.get("order_book") if isinstance(analytics.get("order_book"), dict) else {}
    market_items = market.get("items") if isinstance(market.get("items"), dict) else {}
    for code, item in market_items.items():
        if not isinstance(item, dict):
            continue
        bid, ask = _num(item.get("best_bid")), _num(item.get("best_ask"))
        spread_pct = _num(item.get("spread_pct"))
        visible_count = _num(item.get("visible_order_count")) or 0
        age = _num(item.get("quote_age_seconds"))
        if bid is not None and ask is not None and ask >= bid and spread_pct is not None:
            if spread_pct <= 1.0 and visible_count >= 4 and age is not None and age <= 6 * 3600:
                opportunities.append({"category": "market_watch", "target": str(code),
                    "title": f"Tight visible spread: {code}",
                    "detail": f"Best visible bid/ask spread is {spread_pct:.3f}% with {int(visible_count)} visible orders.",
                    "evidence": {"best_bid": bid, "best_ask": ask, "spread_pct": spread_pct,
                                 "visible_order_count": int(visible_count), "quote_age_seconds": age},
                    "caveat": "Visible orders only; fees, queue priority, fills and full market depth are unknown."})
            if spread_pct >= 8.0:
                risks.append({"category": "market", "target": str(code), "title": f"Wide visible spread: {code}",
                    "detail": f"The visible bid/ask spread is {spread_pct:.2f}%.",
                    "evidence": {"best_bid": bid, "best_ask": ask, "spread_pct": spread_pct},
                    "confidence": "high"})
        if age is not None and age > 24 * 3600:
            risks.append({"category": "market", "target": str(code), "title": f"Old market quotes: {code}",
                          "detail": f"Newest visible quote is approximately {age/3600:.1f} hours old.",
                          "evidence": {"quote_age_seconds": age}, "confidence": "high"})
        if item.get("coverage") in ("buy_only", "sell_only"):
            risks.append({"category": "market", "target": str(code), "title": f"One-sided order book: {code}",
                          "detail": "Only one side of the order book is present in this snapshot.",
                          "evidence": {"coverage": item.get("coverage")}, "confidence": "high"})

    military = analytics.get("military") if isinstance(analytics.get("military"), dict) else {}
    if military.get("status") == "PARTIAL" or military.get("cursor_available"):
        risks.append({"category": "military", "title": "Battle list is partial",
                      "detail": "The API response contains a next-page cursor; the observed battle list is not complete.",
                      "evidence": "analytics.military.cursor_available", "confidence": "high"})
    if (military.get("active_battles_observed") or 0) > 0:
        priorities.append({"category": "military", "title": "Review active battle activity",
                           "detail": f"{military.get('active_battles_observed')} active battles were observed across "
                                     f"{military.get('countries_in_active_battles', 0)} countries.",
                           "evidence": "analytics.military", "confidence": "high"})

    countries = analytics.get("countries") if isinstance(analytics.get("countries"), dict) else {}
    if countries.get("countries_observed"):
        priorities.append({"category": "country", "title": "Check country rankings and changes",
                           "detail": f"{countries.get('countries_observed')} countries and "
                                     f"{countries.get('regions_observed', 0)} regions are present in the snapshot.",
                           "evidence": "analytics.countries", "confidence": "high"})
    alliances = analytics.get("alliances") if isinstance(analytics.get("alliances"), dict) else {}
    if alliances.get("alliances_observed"):
        priorities.append({"category": "alliance", "title": "Review alliance standings",
                           "detail": f"{alliances.get('alliances_observed')} alliances are observed; "
                                     f"{alliances.get('alliances_with_history', 0)} have a comparable saved baseline.",
                           "evidence": "analytics.alliances", "confidence": "high"})

    if quality.get("status") in ("warning", "error") or quality.get("errors") or quality.get("warnings"):
        priorities.insert(0, {"category": "data", "title": "Validate the latest data before acting",
                              "detail": "Resolve data warnings or confirm their impact before relying on market or strategic signals.",
                              "evidence": "analytics.quality", "confidence": "high"})
    if not priorities:
        priorities.append({"category": "coverage", "title": "Collect another verified snapshot",
                           "detail": "There is not enough current intelligence to rank a useful strategic action.",
                           "evidence": "available analytics sections", "confidence": "low"})

    if not opportunities:
        opportunities.append({"category": "coverage", "title": "No market watch signal met the current filters",
                              "detail": "No two-sided order book met the spread, visible-order and quote-age checks.",
                              "evidence": "analytics.order_book.items", "caveat": "This does not mean no opportunity exists."})

    updated = _num(data.get("updated"))
    age_seconds = max(0, int(now - updated)) if now is not None and updated is not None else None
    if age_seconds is not None and age_seconds > 6 * 3600:
        risks.append({"category": "data", "title": "Snapshot may be stale",
                      "detail": f"The main data snapshot is approximately {age_seconds/3600:.1f} hours old.",
                      "evidence": {"updated": int(updated), "age_seconds": age_seconds}, "confidence": "high"})

    return {
        "generated_at": int(now) if now is not None else None,
        "snapshot_updated": int(updated) if updated is not None else None,
        "snapshot_age_seconds": age_seconds,
        "what_to_do_today": priorities[:8],
        "opportunity_radar": opportunities[:12],
        "risk_radar": risks[:12],
        "daily_report": {
            "active_battles_observed": military.get("active_battles_observed"),
            "battle_data_status": military.get("status", "UNAVAILABLE"),
            "countries_observed": countries.get("countries_observed"),
            "alliances_observed": alliances.get("alliances_observed"),
            "market_items_observed": market.get("items_observed"),
            "data_quality_status": quality.get("status", "UNAVAILABLE"),
        },
        "method": "Evidence-linked descriptive rules over the current collected snapshot; no prediction, guaranteed return or personalized action is produced.",
    }
