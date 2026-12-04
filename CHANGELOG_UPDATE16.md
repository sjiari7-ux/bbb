# Changelog — Update 16

## Added
- `tools/situation_awareness.py`: deterministic situation report, market/entity/battle change detection, explicit data-quality and coverage threats, opportunity reuse, event deduplication, resolution lifecycle, and read-only safety metadata.
- `tools/test_situation_awareness.py`: tests for first snapshots, price increases/decreases, thresholding, missing history, stale data, partial military coverage, missing country/alliance data, collector warnings, duplicate prevention, database integrity/preservation, opportunity reuse, Update 15 compatibility, country history, economy warnings, alert resolution, and safety.
- `UPDATE_16_REPORT.md`: implementation, architecture, database, validation, limitations, and installation documentation.
- `CHANGELOG_UPDATE16.md`: this change inventory.
- SQLite additive table `situation_events` plus indexes; a pre-migration database backup is generated if absent.
- Dashboard panel and renderer for Update 16 situation awareness.

## Modified
- `tools/fetch_data.py`: runs Update 16 after the existing Update 15 AI Core and Automation steps; output is stored under `analytics.situation_awareness`.
- `index.html`: adds the Update 16 panel without removing the Update 15 panel or existing dashboard sections.
- `data.json`: embeds the generated Update 15 and Update 16 reports for the supplied existing snapshot.
- `README.md` and `WarEra_Intelligence_Master_Reference.md`: document Update 16 architecture and operational boundaries.
- `intelligence.sqlite3`: adds event history without deleting or rewriting the existing collection, price, or entity records.

## Preserved
- All Updates 10–15 modules, tests, reports, JSON configuration files, historical snapshots, and dashboard sections.
- Existing GitHub Actions workflow and its Python 3.12 test-discovery step.
- Read-only game-data boundary; no Dev Server source, external AI API, or game action.
