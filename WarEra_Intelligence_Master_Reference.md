# WarEra Intelligence — Living Master Reference

Updated: 2026-12-04

> This file is the maintained project reference created from the supplied Update 11–14 roadmap and the Update 10.1 codebase/reports. The separate historical `WarEra_Intelligence_Master_Reference` named in the roadmap was not present in the uploaded materials, so this document does not claim to reproduce missing material. Merge any older reference into this file when supplied.

## Project mission

A modular, explainable WarEra intelligence platform using verified game/API data. Never invent mechanics, formulas, costs, statistics or endpoint behavior. Beta/Dev/experimental features are not active unless confirmed live. Unknown or partial data must remain explicitly unknown.

## Personal defaults

- Primary goal: Economic.
- Priority: Maximize.
- Specialization: Eco Build.
- Horizon: Long-term.
- Keep other players' War, Hybrid and custom build analysis available.
- Do not change the user's personal defaults without permission.

## Architecture

- `fetch_data.py`: API collection and scheduled refresh.
- `config.json`: last successfully collected game configuration; must not be described as live until a current refresh succeeds.
- `data.json`: current collected data and analytics.
- `history.json`, `snapshots.json`, `citizens.json`: market/player historical caches.
- `intelligence_store.py`: SQLite archive with 90-day retention.
- `intelligence.py`, `player_engine.py`, `country_engine.py`, `alliance_engine.py`, `military_engine.py`, `market_engine.py`, `strategy_engine.py`: existing analysis engines.
- `economic_optimizer.py`, `economic_live.py`, `build_profile_engine.py`: Update 10 skill/build and live economic analysis.
- `economy_intelligence.py`: Update 11 company, employee, production-chain and conditional profit analysis.
- `index.html`: static dashboard and browser-side live account controls.
- `.github/workflows/update.yml`: hourly data refresh, tests, data commit and Telegram failure notification.

## Source hierarchy

1. Official WarEra API documentation and successful official API responses for API availability and schemas.
2. Official live game configuration for costs, skill levels, item recipes and mechanics represented there.
3. Official patch notes for versioned mechanics, only after checking release/live status.
4. Community API explorers and SDKs only for endpoint discovery and observed response shapes; not authoritative for game rules.
5. User-supplied account screenshots and explicit economic assumptions for personal account data.

## Existing milestones

- Updates 01–09: existing market/player/country/alliance/military/strategy analytics, history, SQLite, alerts and dashboards. Preserve these modules and their contracts.
- Update 10: live rules and Build Intelligence, including screenshot-first skill allocation, current config registry, Economic Maximize personal defaults and allocation optimizer.
- Update 10.1: browser-side live economic data panel, company roster and after-payroll contribution proxy. It correctly does not call this proxy net profit.
- Update 11: advanced economy intelligence (see `UPDATE_11_REPORT.md`).
- Updates 12–14: not started in this codebase. Implement sequentially, test and deliver each independently.

## Economic accounting boundaries

- Employee roster `hourly.production` is raw Production Points/hour; multiply by live `gameStat.getPpMoneyValue` to express its gross money-equivalent.
- `wageCost` and `managerCost` are money/hour. Contribution after payroll is gross PP money-equivalent minus these costs; it is not realized net profit.
- Current market reference prices do not guarantee completed sales or sale absorption.
- A one-page transaction response is a sample, not a complete accounting ledger.
- Production-chain input requirements come from the current `gameConfig.items[*].productionNeeds` only when the config was successfully refreshed.
- Model net profit only when actual/explicit sell-through, input costs, taxes and other operating expenses are known. Label assumptions and keep unknown values unknown.
- Company work history endpoint `work.getStatsByCompany` is reported by the community explorer as Premium-only; do not call automatically without verifying authorization.

## Update 11 API collection

When `WARERA_PLAYER_ID` is configured, the collector attempts company IDs, company details, employee company rosters, production-bonus data, current PP money value and one transaction page. Each company/endpoint failure is isolated in `data.json -> errors`. It collects at most 30 companies per run. No API credentials are written into the repository.

## Configuration

- `WARERA_PLAYER_ID`: exact account/player ID used for account-specific scheduled analysis.
- `WARERA_API_KEY`: optional GitHub Actions secret; never put in source or committed JSON.
- `economic_profile.json -> company_assumptions`: optional per-company values for sell-through %, tax cost/hour, other operating cost/hour and raw-material cost/hour override. Enter measured values only.
- `account_override.json`: screenshot-first skill levels; do not convert displayed values to levels without a unique exact live-config mapping.

## Development sequence

1. Finish Update 11, run all existing/new tests, deliver ZIP/report.
2. Only then begin Update 12 (Military Intelligence).
3. Only after Update 12 passes, begin Update 13 (Personal Strategy Engine).
4. Only after Update 13 passes, begin Update 14 (Intelligence Automation).
5. Preserve backward compatibility, existing JSON contracts, SQLite history, GitHub Actions and Telegram alerts.
