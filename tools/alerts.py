#!/usr/bin/env python3
"""تحليل فرص السوق وحفظ حالة الإشارات لمنع التكرار.
الإعدادات في alerts.json، والحالة في alerts_state.json.
الإشارات إحصائية مبنية على تاريخ الأسعار، وليست توقعاً أو نصيحة مالية.
"""
import json
import time
from pathlib import Path

from .paths import DATA_DIR

HERE = Path(__file__).resolve().parent.parent
CFG_FILE, STATE_FILE = DATA_DIR / "alerts.json", DATA_DIR / "alerts_state.json"
DEFAULT = {
    "auto": {"enabled": True, "pos_low": 0.15, "pos_high": 0.85, "min_points": 12, "min_range_pct": 3},
    "buy_below": {}, "sell_above": {}, "cooldown_hours": 12, "only_items": [],
}


def _load(path, default):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else default
    except (OSError, ValueError, TypeError):
        return default


def config():
    c = _load(CFG_FILE, {})
    out = {**DEFAULT, **{k: v for k, v in c.items() if k != "auto"}}
    out["auto"] = {**DEFAULT["auto"], **(c.get("auto") or {})}
    return out


def auto_signal(series, cur, a):
    """يرجع ('buy' أو 'sell', أدنى، أعلى، متوسط) أو None."""
    if len(series) < a["min_points"] or cur is None:
        return None
    lo, hi, mean = min(series), max(series), sum(series) / len(series)
    if mean <= 0 or hi <= lo or (hi - lo) / mean * 100 < a["min_range_pct"]:
        return None
    pos = (cur - lo) / (hi - lo)
    if pos <= a["pos_low"] and cur <= mean:
        return "buy", lo, hi, mean
    if pos >= a["pos_high"] and cur >= mean:
        return "sell", lo, hi, mean
    return None


def evaluate(prices, hist, cfg):
    """يرجع الإشارات الحالية، بما فيها الحدود اليدوية والإشارات التاريخية التلقائية."""
    active = {}
    only = set(cfg.get("only_items") or [])
    auto_cfg = cfg.get("auto") or {}
    buy_below = cfg.get("buy_below") or {}
    sell_above = cfg.get("sell_above") or {}

    for code, cur in prices.items():
        if not isinstance(cur, (int, float)):
            continue

        buy_limit = buy_below.get(code)
        if isinstance(buy_limit, (int, float)) and cur <= buy_limit:
            active[f"buy_below:{code}"] = (
                f"🟢 {code}: السعر {cur:.4f} وصل إلى حد الشراء اليدوي ({buy_limit})"
            )

        sell_limit = sell_above.get(code)
        if isinstance(sell_limit, (int, float)) and cur >= sell_limit:
            active[f"sell_above:{code}"] = (
                f"🔴 {code}: السعر {cur:.4f} وصل إلى حد البيع اليدوي ({sell_limit})"
            )

        if auto_cfg.get("enabled") and (not only or code in only):
            series = [
                h["prices"][code] for h in hist
                if isinstance(h, dict)
                and isinstance(h.get("prices"), dict)
                and isinstance(h["prices"].get(code), (int, float))
            ]
            result = auto_signal(series, cur, auto_cfg)
            if result:
                side, lo, hi, mean = result
                tag = "🟢 قريب من أدنى سعر" if side == "buy" else "🔴 قريب من أعلى سعر"
                active[f"auto:{code}:{side}"] = (
                    f"{tag} · {code}: {cur:.4f} "
                    f"(أدنى {lo:.4f} · متوسط {mean:.4f} · أعلى {hi:.4f})"
                )
    return active


def run(prices, hist, now=None):
    """يحدّث حالة الإشارات الجديدة ويمنع تكرارها؛ لا يرسل إشعارات خارج الموقع."""
    cfg = config()
    now = time.time() if now is None else now
    state = _load(STATE_FILE, {})
    active = evaluate(prices, hist, cfg)
    cooldown = max(0.0, float(cfg.get("cooldown_hours", 12))) * 3600
    fresh = []

    for key, line in active.items():
        previous = state.get(key, {})
        if not previous.get("active") and ("t" not in previous or now - previous["t"] >= cooldown):
            fresh.append((key, line))
            state[key] = {"active": True, "t": now}
        elif previous.get("active"):
            state[key] = previous

    for key in list(state):
        if key not in active and isinstance(state.get(key), dict):
            state[key]["active"] = False

    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    print(f"فرص السوق: {len(active)} إشارة حالية، {len(fresh)} إشارة جديدة")
    return fresh, active
