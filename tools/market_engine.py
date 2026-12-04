#!/usr/bin/env python3
"""Descriptive order-book analytics for the observed top-of-book API response.

Only the orders supplied by WarEra's current snapshot are analyzed. The engine
never estimates hidden liquidity, completed trades, future prices, or actions.
"""
from __future__ import annotations

from datetime import datetime
from math import isfinite
from typing import Any


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def _clean_side(rows: Any) -> list[dict]:
    if not isinstance(rows, list):
        return []
    clean = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        price, quantity = row.get("price"), row.get("quantity")
        if not _number(price) or price <= 0 or not _number(quantity) or quantity <= 0:
            continue
        clean.append({"price": float(price), "quantity": float(quantity), "notional": float(price) * float(quantity)})
    return clean


def _timestamp(value: Any) -> int | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return int(parsed.timestamp())
    except (ValueError, OverflowError):
        return None


def analyze_order_books(order_books: Any, now: int | None = None) -> dict:
    """Summarize best quotes, visible depth, spread and quote imbalance per item."""
    if not isinstance(order_books, dict):
        order_books = {}
    result: dict[str, dict] = {}
    for code, book in order_books.items():
        if not isinstance(book, dict):
            continue
        buys = _clean_side(book.get("buyOrders"))
        sells = _clean_side(book.get("sellOrders"))
        buys.sort(key=lambda x: x["price"], reverse=True)
        sells.sort(key=lambda x: x["price"])
        best_bid = buys[0]["price"] if buys else None
        best_ask = sells[0]["price"] if sells else None
        spread = (best_ask - best_bid) if best_bid is not None and best_ask is not None else None
        mid = (best_ask + best_bid) / 2 if best_bid is not None and best_ask is not None else None
        buy_qty = sum(x["quantity"] for x in buys)
        sell_qty = sum(x["quantity"] for x in sells)
        buy_value = sum(x["notional"] for x in buys)
        sell_value = sum(x["notional"] for x in sells)
        total_qty = buy_qty + sell_qty
        quote_times = [t for row in (book.get("buyOrders", []) if isinstance(book.get("buyOrders"), list) else []) + (book.get("sellOrders", []) if isinstance(book.get("sellOrders"), list) else [])
                       if isinstance(row, dict) and (t := _timestamp(row.get("offerAt"))) is not None]
        newest = max(quote_times) if quote_times else None
        result[str(code)] = {
            "buy_order_count": len(buys),
            "sell_order_count": len(sells),
            "best_bid": round(best_bid, 8) if best_bid is not None else None,
            "best_ask": round(best_ask, 8) if best_ask is not None else None,
            "spread": round(spread, 8) if spread is not None else None,
            "spread_pct": round(spread / mid * 100, 4) if spread is not None and mid else None,
            "mid_price": round(mid, 8) if mid is not None else None,
            "visible_buy_quantity": round(buy_qty, 4),
            "visible_sell_quantity": round(sell_qty, 4),
            "visible_buy_value": round(buy_value, 4),
            "visible_sell_value": round(sell_value, 4),
            "quantity_imbalance_pct": round((buy_qty - sell_qty) / total_qty * 100, 2) if total_qty else None,
            "newest_quote_at": newest,
            "quote_age_seconds": max(0, int(now) - newest) if now is not None and newest is not None else None,
            "visible_order_count": len(buys) + len(sells),
            "coverage": "both_sides" if buys and sells else ("buy_only" if buys else ("sell_only" if sells else "empty")),
        }
    return {
        "items_observed": len(result),
        "items_with_two_sided_quotes": sum(1 for x in result.values() if x["coverage"] == "both_sides"),
        "items": result,
        "scope": "visible top orders returned by the API; not full market depth or completed trades",
    }
