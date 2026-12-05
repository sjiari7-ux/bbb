#!/usr/bin/env python3
"""Market trend metrics over the project's own SQLite price archive.

The formulas below were reverse-engineered from a capture of a community
market tool (intel.warera.wiki, 2026-12-04) and reproduce its published
values to floating-point precision on that sample (see test_market_trends.py).
They are community-observed definitions, not official game mechanics.

Definitions (daily series = one value per UTC calendar day, oldest first):
  avg7           mean of the last 7 daily values
  avg30          mean of the last 30 daily values
  volatility_pct population standard deviation / mean of the last 14 daily values * 100
  trend_pct      (spot / avg7 - 1) * 100

Unlike the community tool, a daily value here is the mean of the hourly
reference prices (itemTrading.getPrices) archived that day, not a trade VWAP,
and completed-trade volume is not collected, so no volume metric is produced.
A window with a missing calendar day or too little history stays None; gaps
are never filled with zero or interpolated.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

VERSION = "17.0.0"
SHORT_WINDOW = 7
LONG_WINDOW = 30
VOLATILITY_WINDOW = 14


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def daily_means(points: list[dict]) -> dict[str, float]:
    """Group {"t": epoch_seconds, "price": float} points into UTC-day mean prices."""
    buckets: dict[str, list[float]] = {}
    for point in points or []:
        if not isinstance(point, dict) or not _number(point.get("t")) or not _number(point.get("price")):
            continue
        day = datetime.fromtimestamp(int(point["t"]), tz=timezone.utc).strftime("%Y-%m-%d")
        buckets.setdefault(day, []).append(float(point["price"]))
    return {day: mean(values) for day, values in buckets.items()}


def _window(daily: dict[str, float], size: int) -> tuple[list[float] | None, int]:
    """Return the last `size` consecutive calendar days ending at the newest day.

    Returns (values, missing_days). values is None if any day in the window has
    no observation.
    """
    if not daily:
        return None, size
    last = datetime.strptime(max(daily), "%Y-%m-%d")
    days = [(last - timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(size - 1, -1, -1)]
    missing = sum(1 for day in days if day not in daily)
    if missing:
        return None, missing
    return [daily[day] for day in days], 0


def trend_metrics(daily: dict[str, float], spot: float | None) -> dict:
    """Compute the community-observed trend metrics from a daily price series."""
    result: dict[str, Any] = {"days_available": len(daily), "spot": float(spot) if _number(spot) else None}
    missing: dict[str, int] = {}

    def window_values(name: str, size: int) -> list[float] | None:
        values, gaps = _window(daily, size)
        if values is None:
            missing[name] = gaps
        return values

    w7 = window_values("avg7", SHORT_WINDOW)
    w30 = window_values("avg30", LONG_WINDOW)
    w14 = window_values("volatility_pct", VOLATILITY_WINDOW)
    result["avg7"] = mean(w7) if w7 else None
    result["avg30"] = mean(w30) if w30 else None
    if w14 and mean(w14) > 0:
        result["volatility_pct"] = pstdev(w14) / mean(w14) * 100
    else:
        result["volatility_pct"] = None
    if result["avg7"] and result["avg7"] > 0 and result["spot"] is not None:
        result["trend_pct"] = (result["spot"] / result["avg7"] - 1) * 100
    else:
        result["trend_pct"] = None
        if result["avg7"] is None:
            missing.setdefault("trend_pct", missing.get("avg7", SHORT_WINDOW))
    known = [result[k] for k in ("avg7", "avg30", "volatility_pct", "trend_pct")]
    result["status"] = "ok" if all(v is not None for v in known) else (
        "partial" if any(v is not None for v in known) else "insufficient_history")
    result["missing_days_in_window"] = missing
    return result


def build_market_trends(data: dict, db_path: str | Path, now: int | None = None) -> dict:
    """Build analytics.market_trends for every item in the current price snapshot."""
    from .intelligence_store import get_price_history

    prices = data.get("prices") if isinstance(data, dict) else None
    items: dict[str, dict] = {}
    for code, spot in sorted((prices or {}).items()):
        history = get_price_history(str(code), db_path)
        metrics = trend_metrics(daily_means(history), spot if _number(spot) else None)
        metrics["samples"] = len(history)
        items[str(code)] = {k: (round(v, 8) if isinstance(v, float) else v) for k, v in metrics.items()}
    statuses = [item["status"] for item in items.values()]
    days = [item["days_available"] for item in items.values()]
    return {
        "engine": "WarEra Market Trends",
        "version": VERSION,
        "generated_at": now,
        "status": ("OK" if statuses and all(s == "ok" for s in statuses) else
                   "PARTIAL" if any(s in ("ok", "partial") for s in statuses) else "INSUFFICIENT_HISTORY"),
        "windows": {"avg7_days": SHORT_WINDOW, "avg30_days": LONG_WINDOW, "volatility_days": VOLATILITY_WINDOW},
        "coverage": {
            "items": len(items),
            "items_ok": sum(1 for s in statuses if s == "ok"),
            "days_available_max": max(days) if days else 0,
            "days_required_for_all_metrics": LONG_WINDOW,
        },
        "items": items,
        "method": (
            "Formulas reproduce a community market tool's published values on a sample capture; "
            "they are observed definitions, not official game rules. Daily value = mean of archived "
            "hourly reference prices per UTC day. Windows with a missing day stay unknown."),
        "limitations": [
            "No completed-trade volume or VWAP is collected, so volume metrics are not produced.",
            "Metrics need up to 30 consecutive archived days; shorter history leaves them unknown, not zero.",
        ],
    }
