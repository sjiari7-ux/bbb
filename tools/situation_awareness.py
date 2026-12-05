#!/usr/bin/env python3
"""Update 16 deterministic, read-only situation awareness.

Consumes only the already-collected official Live snapshot and the project's
verified SQLite history. Missing/partial fields are never interpreted as zero.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .intelligence_store import DEFAULT_DB, initialize as initialize_store

ENGINE_VERSION = "16.0.0"


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("items", "results", "data"):
            if isinstance(value.get(key), list):
                return value[key]
    return []


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def _id(row: dict) -> str | None:
    value = row.get("_id", row.get("id"))
    return str(value) if value is not None else None


def _fingerprint(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _initialize(db_path: str | Path) -> None:
    # Additive migration only. Preserve a byte-for-byte pre-migration backup once.
    path = Path(db_path)
    if path.exists() and path.stat().st_size and not path.with_suffix(path.suffix + ".update16.bak").exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".update16.bak"))
    initialize_store(path)
    with sqlite3.connect(path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS situation_events (
            event_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL UNIQUE,
            event_type TEXT NOT NULL, category TEXT NOT NULL, severity TEXT NOT NULL,
            title TEXT NOT NULL, description TEXT NOT NULL, observed_at INTEGER NOT NULL,
            source TEXT NOT NULL, confidence REAL NOT NULL,
            evidence_json TEXT NOT NULL, recommended_action TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE'
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_situation_events_time ON situation_events(observed_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_situation_events_status ON situation_events(status, observed_at)")
        conn.commit()


def _event(events: list, *, kind: str, category: str, severity: str, title: str,
           description: str, at: int, source: str, confidence: float,
           evidence: list, action: str) -> None:
    body = {"event_type": kind, "category": category, "severity": severity,
            "title": title, "description": description, "source": source,
            "evidence": evidence}
    fp = _fingerprint(body)
    events.append({"event_id": fp[:24], "fingerprint": fp, **body,
                   "observed_at": at, "confidence": round(max(0, min(1, confidence)), 2),
                   "recommended_action": action,
                   "status": "ACTIVE" if kind in {"threat", "data_quality", "collection_warning"} else "RECORDED"})


def _previous_price_snapshot(conn: sqlite3.Connection, at: int) -> tuple[int | None, dict]:
    row = conn.execute("SELECT MAX(observed_at) FROM price_snapshots WHERE observed_at < ?", (at,)).fetchone()
    if not row or row[0] is None:
        return None, {}
    previous_at = int(row[0])
    prices = {str(code): float(price) for code, price in conn.execute(
        "SELECT item_code, price FROM price_snapshots WHERE observed_at=?", (previous_at,))}
    return previous_at, prices


def _entity_changes(conn: sqlite3.Connection, data: dict, at: int, events: list) -> None:
    day = datetime.fromtimestamp(at, timezone.utc).date().isoformat()
    definitions = (("country", "countries", "country", ("money", "population", "power", "currentDevelopment", "averageDevelopment", "coreDevelopment")),
                   ("alliance", "alliances", "alliance", ("membersCount", "memberCount", "level", "currentDevelopment", "averageDevelopment", "coreDevelopment")),
                   ("battle", "battles", "military", ("isActive", "currentRound.number", "currentRound.isActive", "currentRound.attacker.points", "currentRound.defender.points", "currentRound.attacker.damages", "currentRound.defender.damages")))
    for entity_type, source_key, category, fields in definitions:
        current = _list(data.get(source_key))
        for entity in current:
            if not isinstance(entity, dict) or not _id(entity):
                continue
            entity_id = _id(entity)
            prior = conn.execute("""SELECT observed_at,payload_json FROM entity_snapshots
                WHERE entity_type=? AND entity_id=? AND observed_day < ?
                ORDER BY observed_day DESC LIMIT 1""", (entity_type, entity_id, day)).fetchone()
            if not prior:
                continue
            try:
                old = json.loads(prior[1])
            except (TypeError, ValueError):
                continue
            changed = []
            for field in fields:
                def nested(obj, path):
                    value = obj
                    for part in path.split("."):
                        value = value.get(part) if isinstance(value, dict) else None
                    return value
                before, after = nested(old, field), nested(entity, field)
                a, b = _num(before), _num(after)
                if a is not None and b is not None and a != b:
                    changed.append({"field": field, "previous": a, "current": b, "delta": round(b-a, 6)})
            if changed:
                name = str(entity.get("name") or entity.get("tag") or entity.get("type") or entity_id)
                _event(events, kind=f"{entity_type}_change", category=category, severity="medium",
                       title=f"Observed {entity_type} metrics changed: {name}",
                       description="One or more numeric fields differ from the previous archived daily snapshot.",
                       at=at, source="sqlite.entity_snapshots + current Live snapshot", confidence=.78,
                       evidence=[{"entity_id": entity_id, "previous_observed_at": int(prior[0]), "changes": changed}],
                       action="Review the recorded metric changes and verify the entity context before drawing strategic conclusions.")


def _existing_opportunities(data: dict) -> list[dict]:
    analytics = _dict(data.get("analytics"))
    strategy = _dict(analytics.get("strategy"))
    economy = _dict(analytics.get("economy_intelligence"))
    result = []
    for source, items in (("strategy.opportunity_radar", strategy.get("opportunity_radar")),
                          ("economy_intelligence", economy.get("opportunities"))):
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            result.append({"source": source, "title": str(item.get("title") or item.get("name") or "Existing engine opportunity"),
                           "description": str(item.get("reason") or item.get("description") or "Reported by an existing intelligence engine."),
                           "evidence": item.get("evidence") if item.get("evidence") is not None else source,
                           "confidence": .65, "recommended_action": "Review the original engine output and its assumptions; no action is executed."})
    return result[:30]


def build_situation_awareness(data: Any, db_path: str | Path = DEFAULT_DB,
                              now: int | None = None, min_market_change_pct: float = 5.0) -> dict:
    snapshot = _dict(data)
    at = int(now if now is not None else snapshot.get("updated") or datetime.now(timezone.utc).timestamp())
    db = Path(db_path)
    events: list[dict] = []
    coverage = {"snapshot": "AVAILABLE" if snapshot else "UNKNOWN",
                "prices": "AVAILABLE" if isinstance(snapshot.get("prices"), dict) else "UNKNOWN",
                "countries": "AVAILABLE" if "countries" in snapshot else "UNKNOWN",
                "alliances": "AVAILABLE" if "alliances" in snapshot else "UNKNOWN",
                "military": "UNKNOWN"}
    analytics = _dict(snapshot.get("analytics"))
    # Reuse the validated Update 15 strategic context rather than recomputing it.
    ai_core = _dict(analytics.get("ai_intelligence"))
    core_context = _dict(ai_core.get("strategic_context"))
    core_validation = _dict(core_context.get("validation"))
    core_confidence = _dict(ai_core.get("confidence"))
    military = _dict(analytics.get("military"))
    if military:
        coverage["military"] = str(military.get("coverage") or military.get("status") or "AVAILABLE").upper()
    errors = _dict(snapshot.get("errors"))
    updated = _num(snapshot.get("updated"))
    age = max(0, at-int(updated)) if updated is not None else None
    if age is None:
        _event(events, kind="data_quality", category="data_quality", severity="high", title="Snapshot timestamp unavailable",
               description="The current snapshot has no valid updated timestamp; freshness cannot be verified.", at=at,
               source="data.updated", confidence=.98, evidence=["updated timestamp missing or invalid"],
               action="Check the collector output and timestamp before relying on this report.")
    elif age > 7200:
        _event(events, kind="data_quality", category="data_quality", severity="high", title="Live snapshot is stale",
               description=f"Snapshot age is {age} seconds, exceeding the 7200-second freshness threshold.", at=at,
               source="data.updated", confidence=.99, evidence=[{"age_seconds": age, "threshold_seconds": 7200}],
               action="Run the official Live data collection and inspect collection errors.")
    if errors:
        _event(events, kind="collection_warning", category="data_quality", severity="medium", title="Data collection reported errors",
               description="The current collector output contains one or more source errors.", at=at,
               source="data.errors", confidence=.95, evidence=[{"error_sources": sorted(map(str, errors.keys()))}],
               action="Inspect the collector error details and treat affected domains as incomplete.")

    threats = []
    if coverage["military"] in {"PARTIAL", "INCOMPLETE", "WARNING"} or military.get("cursor_available"):
        threats.append({"category": "military_coverage", "severity": "medium", "title": "Military intelligence coverage is partial",
                        "description": "The existing military engine indicates incomplete coverage; unobserved activity remains unknown.",
                        "source": "analytics.military", "confidence": .9,
                        "evidence": [{"coverage": coverage["military"], "cursor_available": military.get("cursor_available")}],
                        "recommended_action": "Review available battle pages and avoid interpreting them as a complete military picture."})
    for threat in threats:
        _event(events, kind="threat", category=threat["category"], severity=threat["severity"], title=threat["title"],
               description=threat["description"], at=at, source=threat["source"], confidence=threat["confidence"],
               evidence=threat["evidence"], action=threat["recommended_action"])
    opportunities = _existing_opportunities(snapshot)
    economy = _dict(analytics.get("economy_intelligence"))
    economy_status = str(economy.get("status") or "UNKNOWN").upper()
    if economy_status in {"WARNING", "ERROR", "FAILED", "PARTIAL"}:
        _event(events, kind="threat", category="economic_data_warning", severity="medium",
               title="Economy intelligence reports incomplete or failed analysis",
               description="The existing Economy Intelligence engine explicitly reports a warning or failure; this is an analysis-coverage issue, not proof of economic instability.",
               at=at, source="analytics.economy_intelligence", confidence=.9,
               evidence=[{"status": economy_status, "error": economy.get("error")}],
               action="Inspect the Economy Intelligence status and missing inputs before relying on its estimates.")

    if isinstance(snapshot.get("prices"), dict):
        _initialize(db)
        with sqlite3.connect(db) as conn:
            previous_at, previous = _previous_price_snapshot(conn, at)
            current = snapshot["prices"]
            if previous_at is not None:
                for code, raw in current.items():
                    before, after = _num(previous.get(str(code))), _num(raw)
                    if before is None or after is None or before <= 0 or before == after:
                        continue
                    change = (after-before)/before*100
                    if abs(change) >= max(0.1, float(min_market_change_pct)):
                        direction = "increased" if change > 0 else "decreased"
                        _event(events, kind="market_price_change", category="market", severity="medium" if abs(change) < 15 else "high",
                               title=f"{code} price {direction} {abs(change):.2f}%",
                               description=f"Observed price changed from {before:g} to {after:g} ({change:+.2f}%) since the previous stored price snapshot.",
                               at=at, source="sqlite.price_snapshots + current Live snapshot", confidence=.9,
                               evidence=[{"item_code": str(code), "previous_price": before, "current_price": after,
                                          "change_pct": round(change, 3), "previous_observed_at": previous_at}],
                               action="Review current order-book depth and recent observations; a price move alone does not establish a trade opportunity.")
            _entity_changes(conn, snapshot, at, events)
            # Existing engine signals are reused, not recalculated.
            # Conditions are re-evaluated each run. Prior active warnings resolve when absent;
            # recurring identical warnings are reactivated idempotently. Historical changes remain RECORDED.
            conn.execute("UPDATE situation_events SET status='RESOLVED' WHERE status='ACTIVE'")
            for event in events:
                conn.execute("""INSERT INTO situation_events
                    (event_id,fingerprint,event_type,category,severity,title,description,observed_at,source,confidence,evidence_json,recommended_action,status)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(fingerprint) DO UPDATE SET status=excluded.status, observed_at=excluded.observed_at""",
                    (event["event_id"], event["fingerprint"], event["event_type"], event["category"], event["severity"],
                     event["title"], event["description"], event["observed_at"], event["source"], event["confidence"],
                     json.dumps(event["evidence"], ensure_ascii=False), event["recommended_action"], event["status"]))
            conn.commit()
            rows = conn.execute("""SELECT event_id,event_type,category,severity,title,description,observed_at,source,confidence,evidence_json,recommended_action,status
                FROM situation_events ORDER BY observed_at DESC LIMIT 100""").fetchall()
            timeline = [{"event_id": r[0], "event_type": r[1], "category": r[2], "severity": r[3], "title": r[4],
                         "description": r[5], "observed_at": r[6], "source": r[7], "confidence": r[8],
                         "evidence": json.loads(r[9]), "recommended_action": r[10], "status": r[11]} for r in rows]
            db_counts = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                         for table in ("collection_runs", "price_snapshots", "entity_snapshots", "situation_events")}
    else:
        timeline = events[-100:]
        db_counts = {"situation_events": 0}
        if not db.exists():
            coverage["history"] = "UNAVAILABLE"

    current_events = [e for e in timeline if e.get("status") != "RESOLVED"]
    active = [e for e in current_events if e.get("status") == "ACTIVE"]
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    current_events.sort(key=lambda e: (rank.get(e.get("severity"), 4), -int(e.get("observed_at", 0))))
    overall = "CRITICAL" if any(e["severity"] == "critical" for e in active) else "WARNING" if any(e["severity"] == "high" for e in active) else "WATCH" if current_events else "STABLE"
    return {"engine": "WarEra AI Situation Awareness", "version": ENGINE_VERSION, "generated_at": at,
            "status": overall, "event_count": len(events), "active_event_count": len(active),
            "critical_events": [e for e in active if e["severity"] == "critical"],
            "high_priority_events": [e for e in active if e["severity"] == "high"],
            "recent_events": current_events[:30], "timeline": timeline[:100], "threats": [e for e in active if e["event_type"] == "threat" or e["category"] == "data_quality"],
            "opportunities": opportunities, "economic": {"status": _dict(analytics.get("economy_intelligence")).get("status", "UNKNOWN"), "market_price_events": sum(e["category"] == "market" for e in events)},
            "market": {"status": coverage["prices"], "previous_snapshot_at": previous_at if db.exists() and isinstance(snapshot.get("prices"), dict) else None},
            "military": {"coverage": coverage["military"], "status": military.get("status", "UNKNOWN")},
            "data_coverage": coverage, "data_age_seconds": age, "database_counts": db_counts,
            "update15_context": {"status": ai_core.get("status", "UNAVAILABLE"),
                                 "engine_version": ai_core.get("version", "UNKNOWN"),
                                 "confidence": core_confidence.get("score"),
                                 "confidence_label": core_confidence.get("label", "UNKNOWN"),
                                 "validation": core_validation,
                                 "engine_status": core_context.get("engine_status", {}),
                                 "signals": core_context.get("signals", {}),
                                 "reused": bool(core_context)},
            "limitations": ["Only fields present in the official Live collector output are analyzed.",
                            "Resource shortages are not inferred without explicit verified availability data.",
                            "A partial military view cannot establish absence of military activity.",
                            "Market price changes are observations, not proof of executed trades or future direction."],
            "safety": {"mode": "read_only_advisory", "game_actions_executed": False,
                       "external_model_used": False, "dev_server_data_used": False}}
