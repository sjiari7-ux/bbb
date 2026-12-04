# WARERA INTELLIGENCE — Update 09 Report

## Scope

Update 09 introduces the first Strategy Intelligence layer on top of Update 08. It preserves the existing static-site and GitHub Actions deployment model and uses only data already collected by the project.

## Implemented

- Added `strategy_engine.py` with evidence-linked `what_to_do_today`, `opportunity_radar`, `risk_radar`, and `daily_report` outputs.
- Added market watch signals only when a two-sided visible order book has a known recent quote timestamp, a spread at or below 1%, and at least four visible orders.
- Added risk flags for wide visible spreads, one-sided books, old quotes, data-quality warnings/errors, stale snapshots, and partial battle pagination.
- Added `simulate_trade()` with transparent sale-fee handling, break-even price, and explicit excluded-cost assumptions.
- Added `compare_decisions()` to rank user-supplied scenario results without inventing missing costs or values.
- Integrated strategy generation into the existing `fetch_data.py` analytics pipeline.
- Added a Strategy Intelligence dashboard panel and a client-side trade scenario calculator.
- Added an initial strategy payload to the supplied `data.json` so the new panel can be previewed before the next scheduled data collection.
- Updated README documentation and added `test_strategy_engine.py`.

## Data integrity and limitations

- No new WarEra API endpoint, scraper, or network request was introduced.
- Market opportunities are watch signals, not buy/sell instructions or forecasts. Visible order-book data does not establish actual fills, queue priority, complete depth, or fees.
- The trade simulator applies the entered fee only to sale proceeds. Production, transport, listing, and other costs are excluded unless the user adds them separately.
- A full personalized Best Investment Finder requires a player's available budget, holdings, and verified production/input costs; this update does not invent those values.
- A natural-language LLM assistant, persistent personal strategy planner, and weekly report are not claimed as completed in this update. The current assistant remains a rule-based analytics dashboard.
- The battle section remains partial when the API supplies a next-page cursor.

## Verification

- Python compilation: passed.
- Automated unit tests: **43/43 passed**.
- Inline JavaScript syntax: 2 scripts passed with Node.js.
- JSON parsing: 5 project JSON files passed.
- No live WarEra API request was made during this update.

## Files changed

- Added: `strategy_engine.py`
- Added: `test_strategy_engine.py`
- Added: `UPDATE_09_REPORT.md`
- Updated: `fetch_data.py`
- Updated: `index.html`
- Updated: `data.json`
- Updated: `README.md`

## Deployment

1. Extract the ZIP archive.
2. Upload the contents of `bbb-main` to the existing GitHub repository, preserving the existing Actions secrets.
3. Run the existing **Update data** workflow.
4. Confirm that the workflow passes and that `data.json` contains `analytics.strategy`.
5. Open the website and visit the AI Assistant section to view Strategy Intelligence and the trade scenario calculator.

No new secret, endpoint, or hosting service is required.
