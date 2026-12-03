#!/usr/bin/env python3
"""يجلب بيانات اللعبة من API وارا الرسمي ويحفظها في data.json (+ config.json).
اختياري: متغير WARERA_API_KEY لرفع حدود الطلبات. كل جزء يفشل لا يوقف الباقي،
وتُسجَّل أخطاؤه في data.json تحت "errors"."""
import json, os, time, urllib.parse, urllib.request
from pathlib import Path

BASE = os.environ.get("WARERA_BASE", "https://api2.warera.io/trpc")
COUNTRY = os.environ.get("WARERA_COUNTRY", "Morocco")
HERE = Path(__file__).parent
OUT, CFG = HERE / "data.json", HERE / "config.json"
HEAD = {"Origin": "https://app.warera.io", "User-Agent": "Mozilla/5.0"}
if os.environ.get("WARERA_API_KEY"):
    HEAD["X-API-Key"] = os.environ["WARERA_API_KEY"]


def call(proc, inp=None):
    url = f"{BASE}/{proc}"
    if inp is not None:
        url += "?input=" + urllib.parse.quote(json.dumps(inp, separators=(",", ":")))
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=30) as r:
        d = json.load(r)["result"]["data"]
    return d["json"] if isinstance(d, dict) and set(d) == {"json"} else d


def items(x):
    if isinstance(x, list):
        return x
    if isinstance(x, dict):
        for k in ("items", "results", "users", "data", "countries"):
            if isinstance(x.get(k), list):
                return x[k]
        for v in x.values():
            if isinstance(v, list):
                return v
    return []


def pid(o):
    return o.get("_id") or o.get("id")


out, errors = {"updated": int(time.time())}, {}


def step(name, fn):
    try:
        out[name] = fn()
    except Exception as e:
        errors[name] = f"{type(e).__name__}: {e}"
        print("فشل", name, "-", errors[name])


# الأسعار + السابقة للمقارنة
prev = {}
if OUT.exists():
    try:
        prev = json.loads(OUT.read_text()).get("prices", {})
    except Exception:
        pass


def prices():
    d, res = call("itemTrading.getPrices"), {}
    for k, v in d.items():
        v = v.get("price", v.get("value")) if isinstance(v, dict) else v
        if isinstance(v, (int, float)):
            res[k] = float(v)
    if not res:
        raise ValueError("لا أسعار في الاستجابة")
    return res


step("prices", prices)
out["prev"] = prev

# الدول، ثم دولتنا ولاعبوها
countries = []
step("countries", lambda: countries.extend(items(call("country.getAllCountries"))) or
     [{"id": pid(c), "name": c.get("name")} for c in countries])
me = next((c for c in countries if str(c.get("name", "")).lower() == COUNTRY.lower()), None)
if me:
    cid = pid(me)
    step("country", lambda: call("country.getCountryById", {"countryId": cid}))

    def users():
        res, cursor = [], None
        while len(res) < 300:
            inp = {"countryId": cid, "limit": 100}
            if cursor:
                inp["cursor"] = cursor
            d = call("user.getUsersByCountry", inp)
            res += items(d)
            cursor = d.get("nextCursor") if isinstance(d, dict) else None
            if not cursor:
                break
        return res
    step("users", users)
else:
    errors["country"] = f"لم أجد الدولة {COUNTRY}"

# دفتر الأوامر لأغلى الموارد سعراً مع الأكثر شيوعاً (حتى 30)
def orders():
    codes = list(out.get("prices", {}))[:30]
    res = {}
    for c in codes:
        try:
            res[c] = call("tradingOrder.getTopOrders", {"itemCode": c, "limit": 10})
        except Exception as e:
            errors[f"orders.{c}"] = str(e)
    return res


step("orders", orders)
step("battles", lambda: call("battle.getBattles", {"isActive": True, "limit": 20}))
step("workOffers", lambda: call("workOffer.getWorkOffersPaginated", {"limit": 30}))


def rankings():
    res = {}
    for t in ("userDamages", "userWealth", "countryWealth"):
        try:
            res[t] = call("ranking.getRanking", {"rankingType": t})
        except Exception as e:
            errors[f"ranking.{t}"] = str(e)
    return res


step("rankings", rankings)
try:
    CFG.write_text(json.dumps(call("gameConfig.getGameConfig"), ensure_ascii=False))
except Exception as e:
    errors["gameConfig"] = str(e)

out["errors"] = errors
if "prices" not in out:
    raise SystemExit("فشل جلب الأسعار: " + errors.get("prices", "?"))
OUT.write_text(json.dumps(out, ensure_ascii=False))
print("تم:", [k for k in out if k not in ("updated", "prev", "errors")], "| أخطاء:", len(errors))
