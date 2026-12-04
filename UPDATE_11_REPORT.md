# WarEra Intelligence — Update 11: Advanced Economy Intelligence

Date: 4 December 2026

## Scope and compatibility

Additive extension of Update 10.1. Existing Updates 01–10, the economic skill optimizer, existing collectors, navigation and alert workflow are retained. Update 12 has not been started.

## Implemented

- Added `economy_intelligence.py` to analyze observed company and employee snapshots.
- The scheduled collector now optionally retrieves up to 30 companies for `WARERA_PLAYER_ID`, each company's detail, `employee.getCompanyRoster`, `company.getProductionBonus`, current `gameStat.getPpMoneyValue`, and one page of up to 100 user transactions. Individual endpoint errors are isolated and recorded; no API key is written into data.
- Company comparisons include item/industry type from live game config, explicit company level where returned, employee count/capacity utilization, production PP/hour, gross PP money value, wage/manager costs, contribution after payroll, explicit storage-like fields, production bonus response and production-chain analysis.
- Employee comparisons include returned Production/Luck/Responsibility, Happiness, Age, Traits, Potential, training/specialization history, tools/equipment and hourly estimate/wage when present. Missing fields remain unknown. Employee contribution is an individual proxy before shared company costs.
- Production chains use `gameConfig.items.productionNeeds`, `productionPoints` and `itemTrading.getPrices`. The output labels market reference margin before labor/fees/tax; it does not assume the output sells.
- Added conditional per-company modeled net profit when explicit assumptions are supplied in `economic_profile.json -> company_assumptions`: sell-through %, tax cost/hour, other operating cost/hour, upgrade cost/hour and known input costs. An optional explicit raw-material-cost/hour override is supported. Missing values block net-profit output.
- Added a dashboard for company comparison, employee comparison and production-chain margins.
- Daily company-economy summaries are archived in the existing SQLite entity history table with the existing 90-day retention.

## Not implemented / unavailable by evidence

- Exact storage inventory/current-vs-capacity is shown only if the company response contains explicit storage fields; no field is fabricated.
- Actual executed sales, complete accounting ledger, unsold inventory, and full tax accounting are not derived from one transaction page.
- `work.getStatsByCompany` is reported by the community explorer as Premium-only; it is not automatically called.
- Employee upgrade/replacement and company investment recommendations are withheld unless a complete comparable net-profit model exists. No employee ROI is inferred from gross PP alone.
- Automated production internals and upgrade ROI are only shown if supported by returned company/config data; no guessed formulas are introduced.

## API/source verification

- Official API docs: https://api2.warera.io/docs
- Current community endpoint explorer (endpoint discovery only): https://warera.realmarijn.nl/api-explorer
- Live endpoint descriptions consulted: company list/details/production bonus; employee roster; PP money value; market prices; transactions; Premium-only company work history. See `SOURCES.md`.
- The official game config response is used for item recipes and PP per unit. The collector must successfully refresh `config.json` before those values can be described as current live values.

## Tests and validation

- Added 6 tests in `test_economy_intelligence.py` for company comparisons, employee comparisons, explicit net-profit assumptions, missing recipe prices, transaction sample boundaries and missing account data.
- Added SQLite daily company-economy archive test.
- Full suite: 64/64 Python unit tests passed. Python compileall passed, both inline JavaScript bundles passed `node --check`, and all project JSON files parsed successfully.
- Live API execution from the build container was not available during this build; the scheduled GitHub Actions collector is the live verification path after deployment.

## Configuration and deployment

1. Set GitHub Actions variable `WARERA_PLAYER_ID` to the exact account ID.
2. Keep `WARERA_API_KEY` only as a GitHub Actions secret if required by other endpoints; it is never committed.
3. Run the existing `Update data` workflow.
4. Confirm `data.json -> analytics -> economy_intelligence` has `status: ok`, company counts and a recent `verified_at`.
5. Optional measured company assumptions belong in `economic_profile.json -> company_assumptions`, keyed by company ID: `sell_through_pct`, `tax_cost_per_hour`, `other_operating_cost_per_hour`, `upgrade_cost_per_hour`, and optional `raw_material_cost_per_hour`. Do not enter guessed values; use explicit zero only when truly zero.
6. Deploy the existing static site as usual.

## Files added/modified

Added: `economy_intelligence.py`, `test_economy_intelligence.py`, `UPDATE_11_REPORT.md`, `WarEra_Intelligence_Master_Reference.md`.
Modified: `fetch_data.py`, `index.html`, `intelligence_store.py`, `test_intelligence_store.py`, `economic_profile.json`, `README.md`, `SOURCES.md`.

Update 12 has not been started; this ZIP is the independently tested Update 11 milestone.
