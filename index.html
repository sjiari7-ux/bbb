#!/usr/bin/env python3
"""يجلب بيانات اللعبة من API وارا الرسمي ويحفظها في data.json (+ config.json).
اختياري: متغير WARERA_API_KEY لرفع حدود الطلبات. كل جزء يفشل لا يوقف الباقي،
وتُسجَّل أخطاؤه في data.json تحت "errors"."""
import json, os, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BASE = os.environ.get("WARERA_BASE", "https://api2.warera.io/trpc")
COUNTRY = os.environ.get("WARERA_COUNTRY", "Morocco")
HERE = Path(__file__).parent
OUT, CFG = HERE / "data.json", HERE / "config.json"
HIST, MAP = HERE / "history.json", HERE / "map.json"
CIT = HERE / "citizens.json"  # تفاصيل لاعبي الدولة (تتراكم عبر التشغيلات)
ENRICH_SECONDS = int(os.environ.get("WARERA_ENRICH_SECONDS", "420"))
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
step("countries", lambda: countries.extend(items(call("country.getAllCountries"))) or countries)
me = next((c for c in countries if str(c.get("name", "")).lower() == COUNTRY.lower()), None)
if me:
    cid = pid(me)
    step("country", lambda: call("country.getCountryById", {"countryId": cid}))

    def users():
        res, cursor = [], None
        while len(res) < 3000:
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


def flat1(o, depth=2):
    """Keep scalar fields, plus scalar fields of nested objects as 'a.b' (same as the page's flat())."""
    res = {}
    for k, v in (o or {}).items():
        if k == "__v":
            continue
        if v is None or isinstance(v, (int, float, str, bool)):
            res[k] = v
        elif isinstance(v, dict) and depth > 1:
            for k2, v2 in flat1(v, depth - 1).items():
                res[f"{k}.{k2}"] = v2
    return res


def call_retry(proc, inp):
    for attempt in range(2):
        try:
            return call(proc, inp)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 0:
                time.sleep(min(int(e.headers.get("Retry-After") or 5), 30))
                continue
            raise


def enrich():
    """Per-citizen details (level, wealth, companies...). Time-boxed; oldest records refreshed first,
    so the whole country fills in gradually over several hourly runs."""
    try:
        cache = json.loads(CIT.read_text())
    except Exception:
        cache = {}
    ids = [pid(u) for u in items(out.get("users", [])) if isinstance(u, dict) and pid(u)]
    cache = {i: cache[i] for i in ids if i in cache}
    ids.sort(key=lambda i: cache.get(i, {}).get("_ts", 0))
    delay = 60 / (400 if os.environ.get("WARERA_API_KEY") else 80)  # stay under the rate limit
    calls = {"user.getUserLite": ("lite", lambda i: {"userId": i}), "company.getCompanies": ("comp", lambda i: {"userId": i})}
    st = {n: {"ok": 0, "bad": 0, "on": True} for n, _ in calls.values()}
    start = time.time()
    for i in ids:
        if time.time() - start > ENRICH_SECONDS or not any(v["on"] for v in st.values()):
            break
        rec = dict(cache.get(i, {}))
        for proc, (n, mk) in calls.items():
            if not st[n]["on"]:
                continue
            try:
                d = call_retry(proc, mk(i))
                if n == "lite":
                    rec.update(flat1(d))
                else:
                    rec["companiesCount"] = len(items(d))
                st[n]["ok"] += 1
            except Exception as e:
                st[n]["bad"] += 1
                errors[f"citizens.{proc}"] = f"{type(e).__name__}: {e}"
                if st[n]["bad"] >= 5 and st[n]["ok"] == 0:
                    st[n]["on"] = False  # input name is probably wrong; stop wasting time
            time.sleep(delay)
        rec["_ts"] = int(time.time())
        cache[i] = rec
    CIT.write_text(json.dumps(cache, ensure_ascii=False))
    return {"users": len(cache), "ok": {n: v["ok"] for n, v in st.items()}}


if "users" in out and os.environ.get("WARERA_ENRICH", "1") != "0":
    step("citizens", enrich)
if not CIT.exists():
    CIT.write_text("{}")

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
def alliances():
    res, cursor = [], None
    for _ in range(10):
        inp = {"limit": 50}
        if cursor:
            inp["cursor"] = cursor
        d = call("alliance.getManyPaginated", inp)
        res += items(d)
        cursor = d.get("nextCursor") if isinstance(d, dict) else None
        if not cursor or not (d.get("hasMore", True) if isinstance(d, dict) else False):
            break
    return res


step("alliances", alliances)


def paged(proc, cap=60):
    """Cursor-paginated list (same shape as alliance.getManyPaginated), flattened to keep data.json small."""
    res, cursor = [], None
    for _ in range(cap):
        inp = {"limit": 50}
        if cursor:
            inp["cursor"] = cursor
        d = call(proc, inp)
        res += [flat1(x) for x in items(d) if isinstance(x, dict)]
        cursor = d.get("nextCursor") if isinstance(d, dict) else None
        if not cursor:
            break
    if not res:
        raise ValueError("no items returned")
    return res


def regions():
    d = call("region.getRegionsObject")
    if isinstance(d, dict) and d and all(isinstance(v, dict) for v in d.values()):
        lst = [dict(v, _id=v.get("_id", k)) for k, v in d.items()]
    else:
        lst = items(d)
    return [flat1(x) for x in lst if isinstance(x, dict)]


# NOTE: mu./party. procedure names are guessed by analogy with alliance.getManyPaginated (unverified)
step("mus", lambda: paged("mu.getManyPaginated"))
step("parties", lambda: paged("party.getManyPaginated"))
step("regions", regions)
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

# الخريطة (ملف منفصل لأنها كبيرة)
try:
    MAP.write_text(json.dumps(call("map.getMapData"), ensure_ascii=False))
except Exception as e:
    errors["map"] = str(e)

# تاريخ الأسعار: لقطة في كل تشغيل، آخر 14 يوماً (336 ساعة)
if "prices" in out:
    try:
        hist = json.loads(HIST.read_text()) if HIST.exists() else []
    except Exception:
        hist = []
    hist.append({"t": out["updated"], "prices": out["prices"]})
    HIST.write_text(json.dumps(hist[-336:], ensure_ascii=False))

def _ids_under(o, keys, acc):
    """يجمع المعرّفات الموجودة تحت مفاتيح معيّنة (leader, owner...) في أي عمق."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in keys and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{24}", v):
                acc.append(v)
            else:
                _ids_under(v, keys, acc)
    elif isinstance(o, list):
        for x in o:
            _ids_under(x, keys, acc)


def idmap():
    """Resolve user ids that appear in battles/rankings/offers/parties (but are not in the loaded lists) to username + avatar.
    قادة الأحزاب (المغرب أولاً) ثم باقي المالكين/القادة يُحلّون قبل غيرهم، والفاشل يُعاد بعد 6 ساعات (حتى 3 محاولات)."""
    try:
        old = json.loads(OUT.read_text()).get("idmap", {}) if OUT.exists() else {}
    except Exception:
        old = {}
    known = set()
    for k in ("users", "countries", "alliances", "mus", "parties", "regions"):
        for x in items(out.get(k, [])):
            if isinstance(x, dict) and pid(x):
                known.add(pid(x))
    blob = json.dumps({k: out.get(k) for k in ("battles", "rankings", "workOffers", "orders", "mus", "parties", "alliances")}, ensure_ascii=False)
    prio = []
    cid = pid(out.get("country") or {}) if isinstance(out.get("country"), dict) else None
    parties = [x for x in items(out.get("parties", [])) if isinstance(x, dict)]
    for x in sorted(parties, key=lambda x: 0 if cid and x.get("country") == cid else 1):
        _ids_under(x, {"leader"}, prio)
    for k in ("mus", "alliances"):
        _ids_under(out.get(k), {"leader", "owner", "president", "user", "userId"}, prio)
    rest = re.findall(r"[0-9a-f]{24}", blob)
    found = [i for i in dict.fromkeys(prio + rest) if i not in known]
    now = time.time()
    res = {}
    for i in found:
        o = old.get(i)
        if o and (o.get("n") or o.get("f", 0) >= 3 or now - o.get("t", 0) < 6 * 3600):
            res[i] = o  # ناجح، أو فشل 3 مرات، أو فشل حديثاً: لا نعيد المحاولة الآن
    delay = 60 / (400 if os.environ.get("WARERA_API_KEY") else 80)
    start = time.time()
    for i in [i for i in found if i not in res][:800]:
        if time.time() - start > 240:
            break
        try:
            f = flat1(call_retry("user.getUserLite", {"userId": i}))
            n = f.get("username") or f.get("name")
            a = next((v for k, v in f.items() if re.search("avatar", k, re.I) and isinstance(v, str)), None)
            fails = old.get(i, {}).get("f", 0) + 1
            res[i] = {"n": n, "a": a} if n else {"n": None, "f": fails, "t": now}
        except Exception:
            res[i] = {"n": None, "f": old.get(i, {}).get("f", 0) + 1, "t": now}
        time.sleep(delay)
    return res


step("idmap", idmap)

out["errors"] = errors
if "prices" not in out:
    raise SystemExit("فشل جلب الأسعار: " + errors.get("prices", "?"))
OUT.write_text(json.dumps(out, ensure_ascii=False))
try:
    import alerts
    alerts.run(out["prices"], hist)
except Exception as e:  # التنبيهات لا يجب أن تُفشل تحديث البيانات
    print("تنبيهات: تعذّر", type(e).__name__)
print("تم:", [k for k in out if k not in ("updated", "prev", "errors")], "| أخطاء:", len(errors))

# لقطة يومية للاعبين (للنمو والمقارنات): snapshots.json، آخر 60 يوماً
SNAP = HERE / "snapshots.json"
try:
    snaps = json.loads(SNAP.read_text()) if SNAP.exists() else []
    if not snaps or out["updated"] - snaps[-1]["t"] >= 20 * 3600:
        def g(o, path):
            for p in path.split("."):
                o = o.get(p) if isinstance(o, dict) else None
            return o
        us = {}
        for u in items(out.get("users")):
            i = pid(u)
            if i:
                us[i] = {"n": u.get("username") or u.get("name"), "l": g(u, "leveling.level"), "xp": g(u, "leveling.totalXp"), "dm": g(u, "stats.damagesCount")}
        if us:
            snaps.append({"t": out["updated"], "u": us})
            SNAP.write_text(json.dumps(snaps[-60:], ensure_ascii=False))
except Exception as e:
    print("snapshots:", e)
