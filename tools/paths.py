#!/usr/bin/env python3
"""Single source of truth for where the project's JSON data files live.

All runtime JSON files (collector output, accumulated caches, state files and the
user-editable configuration files) live in DATA_DIR. Change DATA_DIR_NAME here to move
them elsewhere; collectors, engines and tests read the paths from this module.
`intelligence.sqlite3` and `index.html` stay at the repository root.
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR_NAME = "data"
DATA_DIR = ROOT / DATA_DIR_NAME

# Every JSON file the project owns. Used for the one-time migration from the repository root.
JSON_FILES = (
    "account_override.json", "ai_config.json", "ai_state.json", "alerts.json", "alerts_state.json",
    "automation.json", "automation_config.json", "automation_history.json", "automation_state.json",
    "build_profiles.json", "citizens.json", "config.json", "data.json", "economic_profile.json",
    "history.json", "map.json", "personal_strategy.json", "snapshots.json",
)


def data_path(name: str, data_dir: Path | None = None) -> Path:
    return (data_dir or DATA_DIR) / name


def migrate_legacy_json(root: Path | None = None, data_dir: Path | None = None) -> dict:
    """Move JSON files still sitting in the repository root into DATA_DIR.

    Never overwrites: if a file exists in both places the DATA_DIR copy wins and the root
    copy is left untouched and reported, so accumulated caches are never lost or replaced.
    """
    root = root or ROOT
    data_dir = data_dir or DATA_DIR
    moved, skipped = [], []
    for name in JSON_FILES:
        old, new = root / name, data_dir / name
        if not old.is_file():
            continue
        if new.exists():
            skipped.append(name)
            continue
        data_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), str(new))
        moved.append(name)
    return {"moved": moved, "skipped_existing": skipped}
