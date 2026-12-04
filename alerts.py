#!/usr/bin/env python3
"""تنبيهات تيليغرام لفرص السوق. تُستدعى من fetch_data.py بعد كل تحديث.
الإعدادات في alerts.json، والحالة (لمنع التكرار) في alerts_state.json.
تحتاج سرّين في GitHub: TELEGRAM_BOT_TOKEN و TELEGRAM_CHAT_ID. بدونهما لا يُرسل شيء.
إشارات إحصائية على تاريخ الأسعار فقط، وليست نصيحة مالية ولا توقعاً."""
import json, os, time, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CFG_FILE, STATE_FILE = HERE / "alerts.json", HERE / "alerts_state.json"
DEFAULT = {
    "auto": {"enabled": True, "pos_low": 0.15, "pos_high": 0.85, "min_points": 12, "min_range_pct": 3},
    "buy_below": {}, "sell_above": {}, "cooldown_hours": 12, "only_items": [],
}


def _load(path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def config():
    c = _load(CFG_FILE, {})
    out = {**DEFAULT, **{k: v for k, v in c.items() if k != "auto"}}
    out["auto"] = {**DEFAULT["auto"], **(c.get("auto") or {})}
    return out


def auto_signal(series, cur, a):
    """'buy' / 'sell' / None مع (أدنى، أعلى، متوسط)."""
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
    """يرجع {مفتاح_الحالة: سطر_الرسالة} للشروط المتحققة الآن."""
    active = {}
    only = set(cfg.get("only_items") or [])
    for code, cur in prices.items():
        if not isinstance(cur, (int, float)):
            continue
        b = (cfg.get("buy_below") or {}).get(code)
        if isinstance(b, (int, float)) and cur <= b:
            active[f"buy_below:{code}"] = f"🟢 {code}: السعر {cur:.4f} نزل إلى حدّك ({b})"
        s = (cfg.get("sell_above") or {}).get(code)
        if isinstance(s, (int, float)) and cur >= s:
            active[f"sell_above:{code}"] = f"🔴 {code}: السعر {cur:.4f} صعد إلى حدّك ({s})"
        if cfg["auto"].get("enabled") and (not only or code in only):
            series = [h["prices"][code] for h in hist if isinstance(h.get("prices", {}).get(code), (int, float))]
            r = auto_signal(series, cur, cfg["auto"])
            if r:
                side, lo, hi, mean = r
                tag = "🟢 قريب من أدنى سعر" if side == "buy" else "🔴 قريب من أعلى سعر"
                active[f"auto:{code}:{side}"] = f"{tag} · {code}: {cur:.4f} (أدنى {lo:.4f} · متوسط {mean:.4f} · أعلى {hi:.4f})"
    return active


def send(text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("تنبيهات: تيليغرام غير مُعدّ (لا إرسال)")
        return False
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=json.dumps({"chat_id": chat, "text": text}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception as e:  # لا نطبع الرابط لأنه يحوي المفتاح
        print("تنبيهات: فشل الإرسال", type(e).__name__)
        return False


def run(prices, hist, now=None, sender=send):
    cfg, now = config(), now or time.time()
    state = _load(STATE_FILE, {})
    active = evaluate(prices, hist, cfg)
    cool = float(cfg.get("cooldown_hours", 12)) * 3600
    fresh = []
    for key, line in active.items():
        st = state.get(key, {})
        if not st.get("active") and ("t" not in st or now - st["t"] >= cool):
            fresh.append((key, line))
    sent = False
    if fresh:
        lines = [l for _, l in fresh][:30]
        text = "📈 فرص السوق (WarEra)\n" + "\n".join(lines) + "\n\nإشارات إحصائية على تاريخ الأسعار، ليست نصيحة مالية."
        sent = sender(text)
        if sent:
            for key, _ in fresh:
                state[key] = {"active": True, "t": now}
    for key in list(state):
        if key not in active:
            state[key]["active"] = False
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False))
    print(f"تنبيهات: {len(active)} شرط متحقق، {len(fresh)} جديد، أُرسل={sent}")
    return fresh, sent
