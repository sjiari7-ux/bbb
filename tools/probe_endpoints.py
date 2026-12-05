#!/usr/bin/env python3
"""Probe the Update 18 endpoints against the live API and report response SHAPES only.

Usage (optional WARERA_API_KEY raises rate limits):
    python -m tools.probe_endpoints [MU_ID]

It tries a few candidate input names for each unverified procedure, stops at the first
success, and writes data/probe_report.json containing key names, value types and numeric
counter samples. No identifiers of players are written. At most ~14 requests are made.
Nothing here changes data.json or any collector; use the report to confirm or fix the
input names in tools/fetch_data.py.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DATA_DIR = HERE / "data"
BASE = os.environ.get("WARERA_BASE", "https://api2.warera.io/trpc")
HEAD = {"Origin": "https://app.warera.io", "User-Agent": "Mozilla/5.0"}
if os.environ.get("WARERA_API_KEY"):
    HEAD["X-API-Key"] = os.environ["WARERA_API_KEY"]


def call(proc: str, inp=None):
    url = f"{BASE}/{proc}"
    if inp is not None:
        url += "?input=" + urllib.parse.quote(json.dumps(inp, separators=(",", ":")))
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=30) as r:
        d = json.load(r)["result"]["data"]
    return d["json"] if isinstance(d, dict) and set(d) == {"json"} else d


def describe_shape(value, depth: int = 0, max_depth: int = 3):
    """Return key names and value types only (no values), for dicts, lists and scalars."""
    if isinstance(value, dict):
        if depth >= max_depth:
            return {"type": "dict", "keys": sorted(value)[:40]}
        return {k: describe_shape(v, depth + 1, max_depth) for k, v in sorted(value.items())[:60]}
    if isinstance(value, list):
        return {"type": "list", "length": len(value),
                "item": describe_shape(value[0], depth + 1, max_depth) if value else None}
    return type(value).__name__


def counter_summary(rows, field: str) -> dict | None:
    """Magnitude summary of one numeric counter across rows (helps tell amounts from hit counts)."""
    values = sorted(float(r[field]) for r in rows
                    if isinstance(r, dict) and isinstance(r.get(field), (int, float))
                    and not isinstance(r.get(field), bool))
    if not values:
        return None
    return {"rows": len(values), "min": values[0], "median": values[len(values) // 2], "max": values[-1],
            "sum": sum(values), "positive": sum(1 for v in values if v > 0)}


def first_working(proc: str, candidates: list):
    attempts = []
    for inp in candidates:
        try:
            data = call(proc, inp)
            attempts.append({"input": inp, "ok": True})
            return data, inp, attempts
        except Exception as e:  # report and try the next candidate
            attempts.append({"input": inp, "ok": False, "error": f"{type(e).__name__}: {str(e)[:120]}"})
    return None, None, attempts


def _rows(data):
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("items", "results", "members", "data"):
            if isinstance(data.get(key), list):
                return [x for x in data[key] if isinstance(x, dict)]
    return []


def pick_mu_id() -> str | None:
    if len(sys.argv) > 1:
        return sys.argv[1]
    path = DATA_DIR / "data.json"
    if not path.exists():
        return None
    mus = json.loads(path.read_text(encoding="utf-8")).get("mus") or []
    ranked = sorted((m for m in mus if isinstance(m, dict) and isinstance(m.get("mercenaryReputation"), (int, float))),
                    key=lambda m: -m["mercenaryReputation"])
    return (ranked[0].get("_id") or ranked[0].get("id")) if ranked else None


def main() -> int:
    mu_id = pick_mu_id()
    report: dict = {"mu_probed": bool(mu_id)}
    if mu_id:
        data, used, attempts = first_working("muMember.getByMu", [{"muId": mu_id}, {"id": mu_id}, {"mu": mu_id}])
        report["muMember.getByMu"] = {"attempts": attempts, "working_input_names": list(used) if used else None,
                                      "shape": describe_shape(data) if data is not None else None}
        if data is not None:
            rows = _rows(data)
            report["muMember.getByMu"]["rows"] = len(rows)
            report["muMember.getByMu"]["has_nextCursor"] = isinstance(data, dict) and bool(data.get("nextCursor"))
            report["muMember.getByMu"]["counters"] = {
                f: counter_summary(rows, f)
                for f in ("weeklyDamagesCount", "monthlyDamagesCount", "totalDamagesCount", "weeklyHelpCount")}
        data, used, attempts = first_working("mu.getById", [{"muId": mu_id}, {"id": mu_id}])
        report["mu.getById"] = {"attempts": attempts, "working_input_names": list(used) if used else None,
                                "shape": describe_shape(data, max_depth=1) if data is not None else None}
    data, used, attempts = first_working("mercenaryContractAuction.getPaginatedAuctions", [{"limit": 10}, {}, {"limit": 10, "cursor": None}])
    report["mercenaryContractAuction.getPaginatedAuctions"] = {
        "attempts": attempts, "working_input_names": list(used) if used else None,
        "shape": describe_shape(data) if data is not None else None, "rows": len(_rows(data)) if data is not None else None}
    out = DATA_DIR / "probe_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1)[:6000])
    print(f"\nwritten: {out}")
    ok = all(v.get("working_input_names") for k, v in report.items() if isinstance(v, dict) and "attempts" in v)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
