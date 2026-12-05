#!/usr/bin/env python3
"""يجلب بيانات اللعبة من API وارا الرسمي ويحفظها في data.json (+ config.json).
اختياري: متغير WARERA_API_KEY لرفع حدود الطلبات. كل جزء يفشل لا يوقف الباقي،
وتُسجَّل أخطاؤه في data.json تحت "errors"."""
import json, os, re, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = os.environ.get("WARERA_BASE", "https://api2.warera.io/trpc")
COUNTRY = os.environ.get("WARERA_COUNTRY", "Morocco")
HERE = Path(__file__).resolve().parent.parent
from .paths import DATA_DIR, migrate_legacy_json
migrate_legacy_json(HERE, DATA_DIR)  # one-time move of legacy root JSON files into data/
OUT, CFG = DATA_DIR / "data.json", DATA_DIR / "config.json"
HIST, MAP = DATA_DIR / "history.json", DATA_DIR / "map.json"
CIT = DATA_DIR / "citizens.json"  # تفاصيل لاعبي الدولة (تتراكم عبر التشغيلات)
SNAP = DATA_DIR / "snapshots.json"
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


def rankings():
    res = {}
    for t in ("userDamages", "userWealth", "countryWealth"):
        try:
            res[t] = call("ranking.getRanking", {"rankingType": t})
        except Exception as e:
            errors[f"ranking.{t}"] = str(e)
    return res


step("rankings", rankings)

# Update 18: mercenary market inputs. Bounded request budget; the input names below come from a
# community client and are unverified live, so each failure is isolated and 3 consecutive
# failures stop the loop instead of burning the rate limit.
MERC_MU_LIMIT = int(os.environ.get("WARERA_MERC_MU_LIMIT", "30"))


def merc_members():
    def numeric(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    ranked = sorted((m for m in out.get("mus", []) if numeric(m.get("mercenaryReputation")) and m["mercenaryReputation"] > 0),
                    key=lambda m: -m["mercenaryReputation"])[:MERC_MU_LIMIT]
    res, failures = {}, 0
    for mu in ranked:
        try:
            d = call("muMember.getByMu", {"muId": pid(mu)})
            rows = [r for r in items(d) if isinstance(r, dict)]
            weekly = [r["weeklyDamagesCount"] for r in rows if numeric(r.get("weeklyDamagesCount"))]
            if weekly:
                res[pid(mu)] = {"members_observed": len(rows), "active_members_week": sum(1 for v in weekly if v > 0),
                                "weekly_damages_count": sum(weekly),
                                "partial": isinstance(d, dict) and bool(d.get("nextCursor"))}
            failures = 0
        except Exception as e:
            failures += 1
            errors.setdefault("mu_members_first_error", f"{type(e).__name__}: {e}")
            if failures >= 3:
                break
    if not res:
        raise ValueError("no muMember data")
    return res


step("mu_members", merc_members)
step("merc_auctions", lambda: [flat1(x) for x in items(call("mercenaryContractAuction.getPaginatedAuctions", {"limit": 50})) if isinstance(x, dict)][:100])
PREVIOUS_CONFIG_HASH = None
try:
    from .automation_engine import config_fingerprint
    if CFG.exists():
        PREVIOUS_CONFIG_HASH = config_fingerprint(json.loads(CFG.read_text()))
except Exception:
    PREVIOUS_CONFIG_HASH = None
LIVE_GAME_CONFIG = {}
CURRENT_CONFIG_HASH = None
try:
    LIVE_GAME_CONFIG = call("gameConfig.getGameConfig")
    from .automation_engine import config_fingerprint
    CURRENT_CONFIG_HASH = config_fingerprint(LIVE_GAME_CONFIG)
    CFG.write_text(json.dumps(LIVE_GAME_CONFIG, ensure_ascii=False))
except Exception as e:
    errors["gameConfig"] = str(e)

# Optional personal account collection. Set WARERA_PLAYER_ID in the workflow
# variables; never guess a player ID from a displayed name.
PLAYER_PROFILE = {}
PLAYER_COMPANIES = []
PLAYER_ECONOMY_SNAPSHOT = {"player_id": None, "companies": [], "transactions": None}
PLAYER_PP_MONEY_VALUE = None
PLAYER_MILITARY_SNAPSHOT = {"player_id": None, "profile": None, "skills": None, "equipment": None}
PLAYER_ID = os.environ.get("WARERA_PLAYER_ID", "").strip()
if PLAYER_ID:
    PLAYER_ECONOMY_SNAPSHOT["player_id"] = PLAYER_ID
    PLAYER_MILITARY_SNAPSHOT["player_id"] = PLAYER_ID
    try:
        PLAYER_PROFILE = call_retry("user.getUserLite", {"userId": PLAYER_ID})
        if not isinstance(PLAYER_PROFILE, dict):
            PLAYER_PROFILE = {}
        PLAYER_PROFILE.setdefault("_id", PLAYER_ID)
    except Exception as e:
        errors["economic_account.user"] = f"{type(e).__name__}: {e}"
    # Update 12: personal military profile, skills and currently equipped items.
    # Endpoint names and response fields are sourced from the live API explorer;
    # missing fields/errors are retained as unknown rather than inferred.
    for field, proc in (("profile", "user.getUserById"), ("skills", "user.getUserSkills"), ("equipment", "inventory.fetchCurrentEquipment")):
        try:
            PLAYER_MILITARY_SNAPSHOT[field] = call_retry(proc, {"userId": PLAYER_ID})
        except Exception as e:
            errors[f"military_account.{proc}"] = f"{type(e).__name__}: {e}"
    try:
        company_page = call_retry("company.getCompanies", {"userId": PLAYER_ID, "perPage": 100})
        PLAYER_COMPANIES = items(company_page)
    except Exception as e:
        errors["economic_account.companies"] = f"{type(e).__name__}: {e}"
    # Update 11: collect only supported per-company economic records. Employee roster
    # is public according to the community explorer; failures remain explicit.
    company_rows = []
    PLAYER_ECONOMY_SNAPSHOT["company_collection"] = {
        "limit_per_run": 30, "company_ids_returned": len(PLAYER_COMPANIES),
        "truncated": len(PLAYER_COMPANIES) > 30,
    }
    for company_ref in PLAYER_COMPANIES[:30]:
        company_id = company_ref if isinstance(company_ref, str) else (company_ref.get("_id") or company_ref.get("id")) if isinstance(company_ref, dict) else None
        if not company_id:
            continue
        row = {"company_id": str(company_id), "company": {}, "roster": None, "production_bonus": None}
        for field, proc, inp in (
            ("company", "company.getById", {"companyId": str(company_id)}),
            ("roster", "employee.getCompanyRoster", {"companyId": str(company_id)}),
            ("production_bonus", "company.getProductionBonus", {"companyId": str(company_id)}),
        ):
            try:
                row[field] = call_retry(proc, inp)
            except Exception as e:
                errors[f"economic_account.{proc}.{company_id}"] = f"{type(e).__name__}: {e}"
        company_rows.append(row)
        # Stay comfortably below the unauthenticated request budget when a player
        # owns many companies; this is a scheduled hourly collector.
        time.sleep(0.8)
    PLAYER_ECONOMY_SNAPSHOT["companies"] = company_rows
    try:
        # This is a void-input procedure: deliberately call without {}.
        PLAYER_PP_MONEY_VALUE = call_retry("gameStat.getPpMoneyValue", None)
    except Exception as e:
        errors["economic_account.pp_money_value"] = f"{type(e).__name__}: {e}"
    try:
        PLAYER_ECONOMY_SNAPSHOT["transactions"] = call_retry(
            "transaction.getPaginatedTransactions", {"userId": PLAYER_ID, "limit": 100})
    except Exception as e:
        errors["economic_account.transactions"] = f"{type(e).__name__}: {e}"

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
    """Resolve user ids that appear in battles/rankings/orders/parties (but are not in the loaded lists) to username + avatar.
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
    blob = json.dumps({k: out.get(k) for k in ("battles", "rankings", "orders", "mus", "parties", "alliances")}, ensure_ascii=False)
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
try:
    from .intelligence import build_intelligence
    out["analytics"] = build_intelligence(out, hist[-336:], out["updated"])
except Exception as e:
    errors["analytics"] = f"{type(e).__name__}: {e}"
    out["errors"] = errors

# Phase 1 intelligence engines: all outputs are descriptive and based on collected fields.
try:
    from .player_engine import analyze_players
    from .country_engine import analyze_countries
    from .alliance_engine import analyze_alliances
    from .military_engine import analyze_military
    from .recommendation_engine import build_recommendations
    from .strategy_engine import build_strategy
    try:
        citizen_cache = json.loads(CIT.read_text()) if CIT.exists() else {}
    except Exception:
        citizen_cache = {}
    analytics = out.setdefault("analytics", {})
    try:
        player_snaps = json.loads(SNAP.read_text()) if SNAP.exists() else []
    except Exception:
        player_snaps = []
    analytics["players"] = analyze_players(citizen_cache, out.get("users", []), out["updated"], player_snaps)
    try:
        from .intelligence_store import get_entity_history
        focus = out.get("country") if isinstance(out.get("country"), dict) else {}
        country_history = get_entity_history("country", focus.get("_id", "")) if focus.get("_id") else []
    except Exception:
        country_history = []
    analytics["countries"] = analyze_countries(out.get("countries", []), out.get("regions", []), out.get("country"), country_history)
    try:
        alliance_history = {
            str(a.get("_id")): get_entity_history("alliance", str(a.get("_id")), limit=2)
            for a in out.get("alliances", []) if isinstance(a, dict) and a.get("_id")
        }
    except Exception:
        alliance_history = {}
    analytics["alliances"] = analyze_alliances(out.get("alliances", []), alliance_history, out.get("countries", []))
    analytics["military"] = analyze_military(out.get("battles"), out.get("countries", []), out["updated"])
    try:
        from .military_engine import analyze_personal_military_profile
        analytics["military"]["personal_profile"] = analyze_personal_military_profile(
            PLAYER_MILITARY_SNAPSHOT.get("profile"),
            PLAYER_MILITARY_SNAPSHOT.get("skills"),
            PLAYER_MILITARY_SNAPSHOT.get("equipment"),
            PLAYER_MILITARY_SNAPSHOT.get("player_id"),
        )
    except Exception as military_profile_error:
        analytics["military"]["personal_profile"] = {
            "status": "ERROR", "error": type(military_profile_error).__name__,
            "note": "Personal military profile analysis failed safely; battle intelligence remains available.",
        }
    from .market_engine import analyze_order_books
    analytics["order_book"] = analyze_order_books(out.get("orders", {}), out["updated"])
    analytics["recommendations"] = build_recommendations(analytics.get("quality", {}), analytics["players"], analytics["countries"], analytics["alliances"])
    analytics["strategy"] = build_strategy(out, analytics, int(time.time()))
    try:
        from .economic_optimizer import build_update10
        if PLAYER_PROFILE:
            PLAYER_PROFILE["companies"] = PLAYER_COMPANIES
        try:
            economic_profile = json.loads((DATA_DIR / "economic_profile.json").read_text())
        except Exception:
            economic_profile = {}
        try:
            account_override = json.loads((DATA_DIR / "account_override.json").read_text())
        except Exception:
            account_override = {}
        screenshot_name = account_override.get("screenshot_filename")
        if isinstance(screenshot_name, str) and screenshot_name and os.path.basename(screenshot_name) == screenshot_name:
            account_override["screenshot_file_verified"] = (HERE / "account_reference" / screenshot_name).is_file()
        analytics["economic_optimizer"] = build_update10(
            LIVE_GAME_CONFIG, PLAYER_PROFILE or None,
            economic_profile.get("economics", {}),
            economic_profile.get("available_skill_points"),
            datetime.fromtimestamp(out["updated"], timezone.utc).isoformat(timespec="seconds"),
            account_override
        )
        analytics["economic_optimizer"]["account"]["companies_observed"] = len(PLAYER_COMPANIES)
        analytics["economic_optimizer"]["account"]["companies"] = PLAYER_COMPANIES
        analytics["economic_optimizer"]["verification"]["player_id_configured"] = bool(PLAYER_ID)
        from .build_profile_engine import analyze_build_profiles
        try:
            imported_builds = json.loads((DATA_DIR / "build_profiles.json").read_text())
        except Exception:
            imported_builds = {"profiles": []}
        analytics["build_profiles"] = analyze_build_profiles(
            imported_builds, analytics["economic_optimizer"].get("account", {})
        )
        from .economy_intelligence import analyze_economy_snapshot
        try:
            economic_assumptions = economic_profile.get("company_assumptions", {})
            analytics["economy_intelligence"] = analyze_economy_snapshot(
                PLAYER_ECONOMY_SNAPSHOT if PLAYER_ID else None,
                LIVE_GAME_CONFIG, out.get("prices", {}),
                PLAYER_PP_MONEY_VALUE if isinstance(PLAYER_PP_MONEY_VALUE, (int, float)) else None,
                economic_assumptions,
                datetime.fromtimestamp(out["updated"], timezone.utc).isoformat(timespec="seconds"),
            )
        except Exception as eco_error:
            analytics["economy_intelligence"] = {
                "status": "error", "error": f"{type(eco_error).__name__}: {eco_error}",
                "note": "Advanced economy analysis failed safely; existing intelligence remains available.",
            }
        try:
            personal_strategy_config = json.loads((DATA_DIR / "personal_strategy.json").read_text())
        except Exception:
            personal_strategy_config = {}
        personal_strategy_config["player_id_configured"] = bool(PLAYER_ID)
        from .personal_strategy_engine import build_personal_strategy
        analytics["personal_strategy"] = build_personal_strategy(out, analytics, personal_strategy_config)
    except Exception as e:
        analytics["economic_optimizer"] = {"status": "error", "error": f"{type(e).__name__}: {e}"}
except Exception as e:
    errors["intelligence_engines"] = f"{type(e).__name__}: {e}"
    out.setdefault("analytics", {})["engine_error"] = type(e).__name__
    out["errors"] = errors
if "prices" not in out:
    raise SystemExit("فشل جلب الأسعار: " + errors.get("prices", "?"))

# أرشيف SQLite: الأسعار كل ساعة، وملخصات الكيانات مرة يومياً.
try:
    from .intelligence_store import record_snapshot
    out.setdefault("analytics", {})["storage"] = record_snapshot(out)
except Exception as e:
    errors["intelligence_store"] = f"{type(e).__name__}: {e}"
    out["errors"] = errors
    out.setdefault("analytics", {})["storage"] = {"status": "FAILED", "error": type(e).__name__}

# Update 17: community-observed market trend metrics (avg7/avg30/volatility/trend) computed
# read-only from the SQLite price archive just written above; short history stays unknown.
try:
    from .market_trends import build_market_trends
    out.setdefault("analytics", {})["market_trends"] = build_market_trends(
        out, HERE / "intelligence.sqlite3", out.get("updated"))
except Exception as e:
    errors["market_trends"] = f"{type(e).__name__}: {e}"
    out["errors"] = errors
    out.setdefault("analytics", {})["market_trends"] = {"status": "ERROR", "error": type(e).__name__}

# Update 18: mercenary market PROXY ranking from the inputs collected above (read-only).
try:
    from .mercenary_engine import build_mercenary_proxy
    out.setdefault("analytics", {})["mercenary_proxy"] = build_mercenary_proxy(out, out.get("updated"), MERC_MU_LIMIT)
except Exception as e:
    errors["mercenary_proxy"] = f"{type(e).__name__}: {e}"
    out["errors"] = errors
    out.setdefault("analytics", {})["mercenary_proxy"] = {"status": "ERROR", "error": type(e).__name__}

OUT.write_text(json.dumps(out, ensure_ascii=False))
fresh_market_alerts, active_market_alerts = [], {}
try:
    from . import alerts
    fresh_market_alerts, active_market_alerts = alerts.run(out["prices"], hist)
except Exception as e:  # تحليل الإشارات لا يجب أن يُفشل تحديث البيانات
    print("تحليل فرص السوق: تعذّر", type(e).__name__)
try:
    from .automation_engine import build_automation, append_report_history
    try:
        automation_config = json.loads((DATA_DIR / "automation_config.json").read_text())
    except Exception:
        automation_config = {}
    automation = build_automation(
        out, hist, active_market_alerts, fresh_market_alerts,
        PREVIOUS_CONFIG_HASH, CURRENT_CONFIG_HASH, out["updated"],
        HERE / "intelligence.sqlite3", DATA_DIR / "automation_state.json",
        automation_config.get("min_change_alert_delta", 0),
        automation_config.get("change_alert_cooldown_hours", 24),
    )
    automation["report_history"] = append_report_history(
        automation, DATA_DIR / "automation_history.json", out["updated"],
        int(automation_config.get("retention_days", 90)),
    )
    out.setdefault("analytics", {})["automation"] = automation
    (DATA_DIR / "automation.json").write_text(json.dumps(automation, ensure_ascii=False))
    OUT.write_text(json.dumps(out, ensure_ascii=False))
    # Update 15: deterministic, read-only AI analysis over the existing engines.
    try:
        from .ai_core import build_ai_intelligence
        try:
            ai_config = json.loads((DATA_DIR / "ai_config.json").read_text(encoding="utf-8"))
        except Exception:
            ai_config = {}
        if ai_config.get("enabled", True):
            ai_result = build_ai_intelligence(out, ai_config, out.get("updated"))
            out.setdefault("analytics", {})["ai_intelligence"] = ai_result
            (DATA_DIR / "ai_state.json").write_text(json.dumps({
                "engine_version": ai_result["version"],
                "status": ai_result["status"],
                "last_analysis_at": ai_result["generated_at"],
                "last_analysis_fingerprint": ai_result["analysis_fingerprint"],
                "recommendation_count": ai_result["summary"]["recommendations"],
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            OUT.write_text(json.dumps(out, ensure_ascii=False))
    except Exception as ai_error:
        out.setdefault("analytics", {})["ai_intelligence"] = {
            "engine": "WarEra AI Intelligence Core", "version": "15.0.0",
            "status": "ERROR", "error": type(ai_error).__name__,
            "safety": {"mode": "read_only_advisory", "game_actions_executed": False},
        }
        errors["ai_intelligence"] = type(ai_error).__name__
        out["errors"] = errors
        OUT.write_text(json.dumps(out, ensure_ascii=False))
    # Update 16: deterministic situation awareness over the validated Live snapshot
    # and the existing SQLite history. This is additive and read-only with respect to game data.
    try:
        from .situation_awareness import build_situation_awareness
        situation = build_situation_awareness(out, HERE / "intelligence.sqlite3", out.get("updated"))
        out.setdefault("analytics", {})["situation_awareness"] = situation
        OUT.write_text(json.dumps(out, ensure_ascii=False))
    except Exception as situation_error:
        out.setdefault("analytics", {})["situation_awareness"] = {
            "engine": "WarEra AI Situation Awareness", "version": "16.0.0", "status": "ERROR",
            "error": type(situation_error).__name__,
            "safety": {"mode": "read_only_advisory", "game_actions_executed": False}}
        errors["situation_awareness"] = type(situation_error).__name__
        out["errors"] = errors
        OUT.write_text(json.dumps(out, ensure_ascii=False))
except Exception as e:
    errors["automation"] = f"{type(e).__name__}: {e}"
    out.setdefault("analytics", {})["automation"] = {"status": "ERROR", "error": type(e).__name__}
    out["errors"] = errors
    OUT.write_text(json.dumps(out, ensure_ascii=False))
print("تم:", [k for k in out if k not in ("updated", "prev", "errors")], "| أخطاء:", len(errors))

# لقطة يومية للاعبين (للنمو والمقارنات): تعتمد على citizens.json حتى لا تبقى حقول users الفارغة.
SNAP = DATA_DIR / "snapshots.json"
try:
    from .player_engine import build_player_snapshot
    snaps = json.loads(SNAP.read_text()) if SNAP.exists() else []
    if not isinstance(snaps, list):
        snaps = []
    if not snaps or out["updated"] - int(snaps[-1].get("t", 0)) >= 20 * 3600:
        try:
            citizen_cache = json.loads(CIT.read_text()) if CIT.exists() else {}
        except Exception:
            citizen_cache = {}
        snapshot = build_player_snapshot(citizen_cache, out["updated"])
        if snapshot["u"]:
            snaps.append(snapshot)
            SNAP.write_text(json.dumps(snaps[-60:], ensure_ascii=False))
except Exception as e:
    print("snapshots:", e)
