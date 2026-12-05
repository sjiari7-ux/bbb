#!/usr/bin/env python3
"""Small SQLite archive for verified WarEra snapshots.

Prices are retained hourly; player/country/alliance/battle summaries are retained
once per UTC day. This module performs no network requests and stores only fields
already present in data.json.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(__file__).resolve().parent.parent / "intelligence.sqlite3"
RETENTION_DAYS = 90


def _items(value: Any) -> list[dict]:
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    if isinstance(value, dict):
        for key in ("items", "results", "users", "data"):
            if isinstance(value.get(key), list):
                return [x for x in value[key] if isinstance(x, dict)]
    return []


def _id(obj: dict) -> str | None:
    value = obj.get("_id") or obj.get("id")
    return str(value) if value is not None else None


def _path(obj: dict, path: str) -> Any:
    value: Any = obj
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def _entity_rows(data: dict) -> list[tuple[str, str, str | None, dict]]:
    rows: list[tuple[str, str, str | None, dict]] = []
    definitions = {
        "player": ("users", ("username", "name", "leveling.level", "leveling.totalXp", "stats.damagesCount", "money", "wealth")),
        "country": ("countries", ("name", "code", "money", "population", "power", "rankings.countryWealth.value", "rankings.countryActivePopulation.value", "rankings.countryDevelopment.value", "rankings.weeklyCountryDamages.value", "rankings.countryDamages.value", "currentDevelopment", "averageDevelopment", "coreDevelopment", "currentPopulation")),
        "alliance": ("alliances", ("name", "tag", "membersCount", "memberCount", "level", "currentDevelopment", "coreDevelopment", "averageDevelopment", "rankings.alliancePopulation.value", "rankings.alliancePopulation.rank", "rankings.allianceWeeklyDamages.value", "rankings.allianceWeeklyDamages.rank", "rankings.allianceDamages.value", "rankings.allianceDamages.rank", "rankings.allianceDevelopment.value", "rankings.allianceDevelopment.rank", "rankings.allianceWeeklyDamagesPerCitizen.value")),
    }
    for kind, (source, fields) in definitions.items():
        for obj in _items(data.get(source)):
            entity_id = _id(obj)
            if not entity_id:
                continue
            payload = {field: _path(obj, field) for field in fields if _path(obj, field) is not None}
            name = obj.get("username") or obj.get("name")
            rows.append((kind, entity_id, str(name) if name is not None else None, payload))

    economy = data.get("analytics", {}).get("economy_intelligence", {}) if isinstance(data.get("analytics"), dict) else {}
    for company in economy.get("company_comparison", []) if isinstance(economy, dict) else []:
        if not isinstance(company, dict) or not company.get("company_id"):
            continue
        fields = ("contribution_after_payroll_per_hour", "production_points_per_hour",
                  "employee_count", "employee_capacity", "modeled_net_profit_per_hour",
                  "estimated_market_revenue_per_hour", "estimated_raw_material_cost_per_hour")
        payload = {k: company.get(k) for k in fields if company.get(k) is not None}
        payload["item_code"] = company.get("item_code")
        payload["net_profit_status"] = company.get("net_profit_status")
        rows.append(("company_economy", str(company["company_id"]),
                     str(company.get("name") or company["company_id"]), payload))

    for employee in economy.get("employee_comparison", []) if isinstance(economy, dict) else []:
        if not isinstance(employee, dict) or not employee.get("employee_id"):
            continue
        fields = ("production_stat", "luck", "responsibility", "happiness", "age",
                  "estimated_production_points_per_hour", "estimated_wage_per_hour",
                  "contribution_before_shared_costs_per_hour")
        payload = {k: employee.get(k) for k in fields if employee.get(k) is not None}
        payload["company_id"] = employee.get("company_id")
        payload["status"] = employee.get("status")
        rows.append(("employee_economy", str(employee["employee_id"]),
                     str(employee.get("name") or employee["employee_id"]), payload))

    rankings = data.get("rankings") if isinstance(data.get("rankings"), dict) else {}
    for ranking_type, group in rankings.items():
        ranking_items = group.get("items", []) if isinstance(group, dict) else []
        for item in ranking_items if isinstance(ranking_items, list) else []:
            if not isinstance(item, dict):
                continue
            entity_id = item.get("user") or item.get("country") or item.get("_id")
            if entity_id is None:
                continue
            payload = {k: item.get(k) for k in ("rank", "value", "tier", "country", "mu") if item.get(k) is not None}
            rows.append((f"ranking_{ranking_type}", str(entity_id), str(entity_id), payload))

    battles = data.get("battles")
    for obj in _items(battles):
        entity_id = _id(obj)
        if not entity_id:
            continue
        current_round = obj.get("currentRound") if isinstance(obj.get("currentRound"), dict) else {}
        payload = {
            "type": obj.get("type"),
            "isActive": obj.get("isActive"),
            "createdAt": obj.get("createdAt"),
            "updatedAt": obj.get("updatedAt"),
            "roundsToWin": obj.get("roundsToWin"),
            "currentRound": {
                "number": current_round.get("number"),
                "isActive": current_round.get("isActive"),
                "attacker": {
                    key: current_round.get("attacker", {}).get(key)
                    for key in ("country", "damages", "hitCount", "points")
                    if isinstance(current_round.get("attacker"), dict)
                    and current_round["attacker"].get(key) is not None
                },
                "defender": {
                    key: current_round.get("defender", {}).get(key)
                    for key in ("country", "damages", "hitCount", "points")
                    if isinstance(current_round.get("defender"), dict)
                    and current_round["defender"].get(key) is not None
                },
            },
            "attacker": {
                key: obj.get("attacker", {}).get(key)
                for key in ("country", "region", "damages", "hitCount", "wonRoundsCount")
                if isinstance(obj.get("attacker"), dict) and obj["attacker"].get(key) is not None
            },
            "defender": {
                key: obj.get("defender", {}).get(key)
                for key in ("country", "region", "damages", "hitCount", "wonRoundsCount")
                if isinstance(obj.get("defender"), dict) and obj["defender"].get(key) is not None
            },
        }
        rows.append(("battle", entity_id, str(obj.get("type") or entity_id), payload))
    return rows


def initialize(db_path: str | Path = DEFAULT_DB) -> None:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS collection_runs (
            observed_at INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            api_error_count INTEGER NOT NULL DEFAULT 0,
            entity_count INTEGER NOT NULL DEFAULT 0,
            price_count INTEGER NOT NULL DEFAULT 0,
            source TEXT NOT NULL DEFAULT 'warera_api'
        );
        CREATE TABLE IF NOT EXISTS price_snapshots (
            observed_at INTEGER NOT NULL,
            item_code TEXT NOT NULL,
            price REAL NOT NULL CHECK(price >= 0),
            PRIMARY KEY (observed_at, item_code)
        );
        CREATE INDEX IF NOT EXISTS idx_price_code_time ON price_snapshots(item_code, observed_at);
        CREATE TABLE IF NOT EXISTS entity_snapshots (
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            observed_day TEXT NOT NULL,
            observed_at INTEGER NOT NULL,
            name TEXT,
            payload_json TEXT NOT NULL,
            PRIMARY KEY (entity_type, entity_id, observed_day)
        );
        CREATE INDEX IF NOT EXISTS idx_entity_type_day ON entity_snapshots(entity_type, observed_day);
        """)
        conn.commit()


def record_snapshot(data: dict, db_path: str | Path = DEFAULT_DB, retention_days: int = RETENTION_DAYS) -> dict:
    """Persist one collection. Re-running the same timestamp is idempotent."""
    initialize(db_path)
    observed_at = int(data.get("updated") or datetime.now(timezone.utc).timestamp())
    observed_day = datetime.fromtimestamp(observed_at, timezone.utc).date().isoformat()
    prices = data.get("prices") if isinstance(data.get("prices"), dict) else {}
    valid_prices = {
        str(code): float(value) for code, value in prices.items()
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
    }
    entities = _entity_rows(data)
    errors = data.get("errors") if isinstance(data.get("errors"), dict) else {}
    status = "FAILED" if not valid_prices else ("WARNING" if errors else "HEALTHY")

    with closing(sqlite3.connect(db_path)) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO price_snapshots(observed_at,item_code,price) VALUES(?,?,?)",
            [(observed_at, code, price) for code, price in valid_prices.items()],
        )
        conn.executemany(
            """INSERT INTO entity_snapshots(entity_type,entity_id,observed_day,observed_at,name,payload_json)
               VALUES(?,?,?,?,?,?)
               ON CONFLICT(entity_type,entity_id,observed_day) DO UPDATE SET
                 observed_at=excluded.observed_at, name=excluded.name, payload_json=excluded.payload_json""",
            [(kind, entity_id, observed_day, observed_at, name,
              json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
             for kind, entity_id, name, payload in entities],
        )
        conn.execute(
            """INSERT OR REPLACE INTO collection_runs
               (observed_at,status,api_error_count,entity_count,price_count,source)
               VALUES(?,?,?,?,?,'warera_api')""",
            (observed_at, status, len(errors), len(entities), len(valid_prices)),
        )
        cutoff = datetime.fromtimestamp(observed_at, timezone.utc).date().toordinal() - retention_days
        cutoff_day = datetime.fromordinal(max(1, cutoff)).isoformat()
        conn.execute("DELETE FROM entity_snapshots WHERE observed_day < ?", (cutoff_day,))
        conn.execute("DELETE FROM price_snapshots WHERE observed_at < ?", (observed_at - retention_days * 86400,))
        conn.execute("DELETE FROM collection_runs WHERE observed_at < ?", (observed_at - retention_days * 86400,))
        counts = {
            "price_snapshots": conn.execute("SELECT COUNT(*) FROM price_snapshots").fetchone()[0],
            "entity_snapshots": conn.execute("SELECT COUNT(*) FROM entity_snapshots").fetchone()[0],
            "collection_runs": conn.execute("SELECT COUNT(*) FROM collection_runs").fetchone()[0],
        }
        conn.commit()
    return {
        "status": status,
        "observed_at": observed_at,
        "retention_days": retention_days,
        "stored_prices": len(valid_prices),
        "stored_entities": len(entities),
        "counts": counts,
    }


def get_price_history(item_code: str, db_path: str | Path = DEFAULT_DB, limit: int = 2160) -> list[dict]:
    """Return chronological price points for an item (up to 90 days hourly)."""
    if not Path(db_path).exists():
        return []
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT observed_at, price FROM price_snapshots WHERE item_code=? ORDER BY observed_at DESC LIMIT ?",
            (item_code, max(1, min(int(limit), 10000))),
        ).fetchall()
    return [{"t": int(t), "price": float(price)} for t, price in reversed(rows)]


def get_entity_history(entity_type: str, entity_id: str, db_path: str | Path = DEFAULT_DB, limit: int = 30) -> list[dict]:
    """Return chronological archived summaries for one entity (up to 90 days)."""
    if not Path(db_path).exists():
        return []
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT observed_at, observed_day, name, payload_json FROM entity_snapshots "
            "WHERE entity_type=? AND entity_id=? ORDER BY observed_day DESC LIMIT ?",
            (str(entity_type), str(entity_id), max(1, min(int(limit), 90))),
        ).fetchall()
    result = []
    for observed_at, observed_day, name, payload in reversed(rows):
        try:
            values = json.loads(payload)
        except (TypeError, ValueError):
            values = {}
        result.append({"t": int(observed_at), "day": observed_day, "name": name, "values": values})
    return result
