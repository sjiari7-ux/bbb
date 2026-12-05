#!/usr/bin/env python3
"""Update 15: deterministic, evidence-linked AI intelligence core.

This module deliberately does not call external models or mutate game/account data.
It turns existing Update 10-14 outputs into a validated strategic context and
explainable recommendations. Unknown inputs remain unknown.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from typing import Any


ENGINE_VERSION = "15.0.0"


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def _status(value: Any) -> str:
    if isinstance(value, dict):
        status = value.get("status")
        return str(status).upper() if status is not None else ("AVAILABLE" if value else "UNKNOWN")
    if value is None:
        return "UNKNOWN"
    return "AVAILABLE" if value else "UNAVAILABLE"


def _count(value: Any) -> int | None:
    if isinstance(value, list):
        return len(value)
    if isinstance(value, dict):
        return len(value)
    return None


def validate_inputs(data: Any, now: int | None = None,
                    max_age_seconds: int = 7200) -> dict:
    """Validate top-level snapshot and freshness without rewriting source values."""
    snapshot = _mapping(data)
    updated = _number(snapshot.get("updated"))
    current = int(now if now is not None else datetime.now(timezone.utc).timestamp())
    errors = []
    if not snapshot:
        errors.append("snapshot_missing_or_not_object")
    if updated is None:
        errors.append("updated_timestamp_missing_or_invalid")
        age = None
    else:
        age = max(0, current - int(updated))
        if age > max_age_seconds:
            errors.append("snapshot_stale")
    analytics = _mapping(snapshot.get("analytics"))
    if not analytics:
        errors.append("analytics_missing")
    source_errors = _mapping(snapshot.get("errors"))
    if source_errors:
        errors.append("source_errors_present")
    quality = _mapping(analytics.get("quality"))
    quality_status = str(quality.get("status") or "UNKNOWN").upper()
    if quality_status in {"WARNING", "ERROR", "FAILED", "INVALID"}:
        errors.append("data_quality_" + quality_status.lower())
    return {
        "status": "VALID" if not errors else "WARNING",
        "snapshot_age_seconds": age,
        "max_age_seconds": int(max_age_seconds),
        "quality_status": quality_status,
        "source_error_count": len(source_errors),
        "errors": errors,
    }


def build_context(data: Any, validation: dict | None = None) -> dict:
    """Create a compact cross-engine context using only existing project outputs."""
    snapshot = _mapping(data)
    analytics = _mapping(snapshot.get("analytics"))
    validation = validation or validate_inputs(snapshot)
    keys = (
        "players", "countries", "alliances", "military", "order_book",
        "recommendations", "strategy", "economic_optimizer",
        "build_profiles", "economy_intelligence", "personal_strategy", "automation",
    )
    engines = {key: _status(analytics.get(key)) for key in keys}
    counts = {
        "prices": _count(snapshot.get("prices")),
        "countries": _count(snapshot.get("countries")),
        "alliances": _count(snapshot.get("alliances")),
        "users": _count(snapshot.get("users")),
        "citizens": _count(snapshot.get("citizens")),
        "active_battles": _count(_mapping(snapshot.get("battles")).get("items"))
            if isinstance(snapshot.get("battles"), dict) else _count(snapshot.get("battles")),
    }
    economy = _mapping(analytics.get("economy_intelligence"))
    optimizer = _mapping(analytics.get("economic_optimizer"))
    military = _mapping(analytics.get("military"))
    strategy = _mapping(analytics.get("strategy"))
    automation = _mapping(analytics.get("automation"))
    personal = _mapping(analytics.get("personal_strategy"))
    return {
        "snapshot_updated": snapshot.get("updated"),
        "validation": validation,
        "engine_status": engines,
        "observed_counts": counts,
        "signals": {
            "economy_status": _status(economy),
            "optimizer_status": _status(optimizer),
            "military_status": _status(military),
            "personal_strategy_status": _status(personal),
            "automation_status": _status(automation),
            "battle_coverage": military.get("coverage") or military.get("status"),
            "strategy_priority_count": _count(strategy.get("priorities")),
            "strategy_risk_count": _count(strategy.get("risk_radar")),
            "market_opportunity_count": _count(strategy.get("opportunity_radar")),
            "account_status": _mapping(optimizer.get("account")).get("status")
                or personal.get("status") or "UNKNOWN",
        },
        "limitations": [
            "Context is limited to fields present in the supplied snapshot and existing analytics.",
            "Missing values are unknown; they are never converted to zero or inferred.",
            "No game actions are executed and no live API calls are made by the AI core.",
        ],
    }


def _recommendation(category: str, priority: str, title: str, rationale: str,
                    evidence: list[str], confidence: float, action: str) -> dict:
    return {
        "id": category,
        "category": category,
        "priority": priority,
        "title": title,
        "recommended_action": action,
        "rationale": rationale,
        "evidence": evidence,
        "confidence": round(max(0.0, min(1.0, confidence)), 2),
        "confidence_label": "high" if confidence >= .8 else "medium" if confidence >= .55 else "low",
        "execution": "advisory_only",
    }


def build_recommendations(data: Any, context: dict, config: Any = None) -> list[dict]:
    snapshot = _mapping(data)
    analytics = _mapping(snapshot.get("analytics"))
    cfg = _mapping(config)
    validation = _mapping(context.get("validation"))
    recs = []
    errors = validation.get("errors") if isinstance(validation.get("errors"), list) else []
    if errors:
        recs.append(_recommendation(
            "data_integrity", "critical" if "snapshot_stale" in errors else "high",
            "Resolve data freshness and quality warnings",
            "Strategic conclusions are less reliable until the snapshot and source quality are checked.",
            ["analytics.quality", "data.updated", "data.errors"],
            .92 if "snapshot_stale" in errors else .84,
            "Refresh the official Live snapshot and review the listed collection or quality errors."
        ))
    optimizer = _mapping(analytics.get("economic_optimizer"))
    optimization = _mapping(optimizer.get("optimization"))
    if optimization.get("status") == "ok" and optimization.get("recommendation"):
        recs.append(_recommendation(
            "economic_skills", "medium", "Review the verified economic skill optimizer",
            "The existing optimizer reports a recommendation using the supplied live game configuration and account fields.",
            ["analytics.economic_optimizer.optimization", "config.json"],
            .78,
            "Review the optimizer's allocation, costs, unlocks and assumptions before making any in-game change."
        ))
    account = _mapping(optimizer.get("account"))
    personal = _mapping(analytics.get("personal_strategy"))
    if not (account.get("player_id") or account.get("username") or personal.get("status") == "ACCOUNT_CONFIGURED"):
        recs.append(_recommendation(
            "account_data", "medium", "Connect a verified player account for personal analysis",
            "The current dataset does not confirm a configured player identity, so account-specific conclusions are limited.",
            ["analytics.economic_optimizer.account", "analytics.personal_strategy.status"],
            .95,
            "Set the exact WARERA_PLAYER_ID in the repository's Actions variables if personal account analysis is wanted."
        ))
    military = _mapping(analytics.get("military"))
    if military.get("cursor_available") or str(military.get("coverage", "")).upper() == "PARTIAL":
        recs.append(_recommendation(
            "military_coverage", "medium", "Treat battle intelligence as a partial view",
            "The existing military engine indicates incomplete pagination or coverage; unobserved battles cannot be assessed.",
            ["analytics.military.cursor_available", "analytics.military"],
            .9,
            "Review the available battle page and avoid treating it as a complete view of all active battles."
        ))
    strategy = _mapping(analytics.get("strategy"))
    for item in (strategy.get("priorities") or [])[:3] if isinstance(strategy.get("priorities"), list) else []:
        if not isinstance(item, dict):
            continue
        evidence = item.get("evidence")
        recs.append(_recommendation(
            "existing_strategy", str(item.get("priority") or "low").lower(),
            str(item.get("title") or item.get("action") or "Review existing strategy priority"),
            str(item.get("reason") or item.get("description") or "Existing Strategy Intelligence priority."),
            [str(evidence)] if evidence else ["analytics.strategy.priorities"],
            .65,
            str(item.get("action") or item.get("title") or "Review this existing priority.")
        ))
    # Stable order; never imply the recommendations are executable.
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    recs.sort(key=lambda row: (rank.get(row["priority"], 4), -row["confidence"], row["id"]))
    limit = cfg.get("max_recommendations", 12)
    limit = int(limit) if isinstance(limit, int) and not isinstance(limit, bool) else 12
    return recs[:max(1, min(30, limit))]


def _confidence(validation: dict, context: dict, evidence_count: int) -> dict:
    score = 1.0
    errors = validation.get("errors", [])
    if "snapshot_stale" in errors:
        score -= .35
    if "analytics_missing" in errors:
        score -= .25
    if "source_errors_present" in errors:
        score -= min(.25, .05 * int(validation.get("source_error_count") or 1))
    if validation.get("quality_status") in {"WARNING", "ERROR", "FAILED", "INVALID"}:
        score -= .15
    if evidence_count == 0:
        score -= .2
    score = round(max(.05, min(1.0, score)), 2)
    return {
        "score": score,
        "label": "high" if score >= .8 else "medium" if score >= .55 else "low",
        "method": "Deterministic evidence and data-quality heuristic; not a statistical probability.",
        "evidence_items": evidence_count,
    }


def build_ai_intelligence(data: Any, config: Any = None, now: int | None = None) -> dict:
    cfg = _mapping(config)
    validation = validate_inputs(
        data, now=now,
        max_age_seconds=int(cfg.get("max_snapshot_age_seconds", 7200))
        if isinstance(cfg.get("max_snapshot_age_seconds", 7200), int) else 7200,
    )
    context = build_context(data, validation)
    recommendations = build_recommendations(data, context, cfg)
    evidence_count = sum(len(x.get("evidence", [])) for x in recommendations)
    confidence = _confidence(validation, context, evidence_count)
    payload = {
        "engine": "WarEra AI Intelligence Core",
        "version": ENGINE_VERSION,
        "generated_at": int(now if now is not None else datetime.now(timezone.utc).timestamp()),
        "status": "READY" if validation["status"] == "VALID" else "LIMITED",
        "validation": validation,
        "confidence": confidence,
        "strategic_context": context,
        "recommendations": recommendations,
        "summary": {
            "recommendations": len(recommendations),
            "critical": sum(x["priority"] == "critical" for x in recommendations),
            "high": sum(x["priority"] == "high" for x in recommendations),
            "medium": sum(x["priority"] == "medium" for x in recommendations),
        },
        "safety": {
            "mode": "read_only_advisory",
            "external_model_used": False,
            "game_actions_executed": False,
            "live_api_calls_made": False,
            "dev_server_data_used": False,
            "unknown_values_policy": "preserve_as_unknown",
        },
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    payload["analysis_fingerprint"] = sha256(canonical.encode("utf-8")).hexdigest()
    return payload
