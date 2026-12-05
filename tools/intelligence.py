#!/usr/bin/env python3
"""Pure, deterministic analytics for WarEra snapshots. No network calls or predictions."""
from __future__ import annotations

from math import isfinite, sqrt
from statistics import median
from typing import Any


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def _pct_change(current: float, previous: float | None) -> float | None:
    if previous is None or previous == 0:
        return None
    return round((current - previous) / abs(previous) * 100, 4)


def analyze_prices(prices: dict, history: list, updated: int | None = None) -> dict:
    """Summarize observed prices only; no buy/sell recommendations."""
    clean_history = [
        h for h in history
        if isinstance(h, dict) and _number(h.get("t")) and isinstance(h.get("prices"), dict)
    ]
    clean_history.sort(key=lambda h: h["t"])
    result = {}
    for code, current in prices.items():
        if not _number(current) or current < 0:
            continue
        points = [(h["t"], h["prices"].get(code)) for h in clean_history
                  if _number(h["prices"].get(code)) and h["prices"].get(code) >= 0]
        values = [float(v) for _, v in points]
        if not values:
            result[code] = {"current": float(current), "samples": 0}
            continue
        avg = sum(values) / len(values)
        variance = sum((v - avg) ** 2 for v in values) / len(values)
        low, high = min(values), max(values)
        latest_before_24h = next((v for t, v in reversed(points)
                                  if updated is not None and updated - t >= 86400), None)
        latest_before_7d = next((v for t, v in reversed(points)
                                 if updated is not None and updated - t >= 7 * 86400), None)
        pos = (float(current) - low) / (high - low) if high > low else None
        result[code] = {
            "current": round(float(current), 8),
            "samples": len(values),
            "low": round(low, 8),
            "high": round(high, 8),
            "mean": round(avg, 8),
            "median": round(float(median(values)), 8),
            "volatility_pct": round(sqrt(variance) / avg * 100, 4) if avg else None,
            "range_position_pct": round(pos * 100, 2) if pos is not None else None,
            "change_24h_pct": _pct_change(float(current), latest_before_24h),
            "change_7d_pct": _pct_change(float(current), latest_before_7d),
        }
    return result


def validate_snapshot(data: dict, history: list, now: int | None = None) -> dict:
    """Return transparent data-quality checks and warnings."""
    errors, warnings = [], []
    if not isinstance(data, dict):
        return {"status": "error", "errors": ["data root is not an object"], "warnings": []}
    prices = data.get("prices")
    if not isinstance(prices, dict) or not prices:
        errors.append("prices missing or empty")
    else:
        bad = [k for k, v in prices.items() if not _number(v) or v < 0]
        if bad:
            warnings.append(f"{len(bad)} price values are not valid non-negative numbers")
    if not isinstance(history, list):
        errors.append("history is not a list")
        history = []
    else:
        times = [h.get("t") for h in history if isinstance(h, dict) and _number(h.get("t"))]
        if len(times) != len(history):
            warnings.append("some history rows have invalid timestamps")
        if any(b < a for a, b in zip(times, times[1:])):
            warnings.append("history timestamps are not chronological")
        if len(history) < 12:
            warnings.append("fewer than 12 history points; long-window signals are unavailable")
    updated = data.get("updated")
    if not _number(updated):
        warnings.append("updated timestamp is missing or invalid")
    elif now is not None and updated > now + 300:
        warnings.append("updated timestamp is more than five minutes in the future")
    api_errors = data.get("errors")
    if isinstance(api_errors, dict) and api_errors:
        warnings.append(f"{len(api_errors)} API sections reported errors")
    status = "error" if errors else ("warning" if warnings else "ok")
    return {
        "status": status,
        "checked_at": int(now) if now is not None else None,
        "price_count": len(prices) if isinstance(prices, dict) else 0,
        "history_points": len(history),
        "api_error_count": len(api_errors) if isinstance(api_errors, dict) else 0,
        "errors": errors,
        "warnings": warnings,
    }


def build_intelligence(data: dict, history: list, now: int | None = None) -> dict:
    updated = data.get("updated") if isinstance(data, dict) else None
    return {
        "generated_at": int(now) if now is not None else None,
        "quality": validate_snapshot(data, history, now),
        "market": analyze_prices(data.get("prices", {}), history, updated),
        "method": "descriptive statistics from observed snapshots; not a forecast",
    }
