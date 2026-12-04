#!/usr/bin/env python3
"""Transparent relative scoring helpers for observed WarEra data."""
from __future__ import annotations
from math import isfinite


def percentile_scores(records: list[dict], metric: str, higher_is_better: bool = True) -> dict[str, float]:
    """Return 0..100 percentile scores keyed by record id; ties share mid-rank."""
    valid = []
    for row in records:
        value = row.get(metric)
        key = row.get("id")
        if key is not None and isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value):
            valid.append((str(key), float(value)))
    if not valid:
        return {}
    ordered = sorted(valid, key=lambda x: x[1], reverse= higher_is_better)
    n = len(ordered)
    scores = {}
    i = 0
    while i < n:
        j = i + 1
        while j < n and ordered[j][1] == ordered[i][1]:
            j += 1
        # First rank is best; midpoint rank makes ties fair.
        rank_mid = (i + j - 1) / 2
        score = 100.0 if n == 1 else 100.0 * (n - 1 - rank_mid) / (n - 1)
        for k in range(i, j):
            scores[ordered[k][0]] = round(score, 2)
        i = j
    return scores
