# WarEra Economic Integration — Source Register

Verification date: 2026-12-04

| Source | Type | Use | Trust boundary |
|---|---|---|---|
| https://api2.warera.io/docs | Official API documentation | Official API base and documented procedures, including `gameConfig.getGameConfig` | Authoritative API reference; a listed procedure still needs a successful live response to confirm account-specific availability |
| https://warera.io/en/articles/v0-27-0bfe36 | Official patch notes | v0.27 employee and skill mechanics | Official game rules for that release; exact current values/costs must still come from live config |
| https://warera.io/en/articles/v0-28-5-beta-xmas-event-cc4e1c | Official beta announcement | v0.28.5-beta tool/workforce changes | Explicitly beta; not treated as confirmed live mechanics |
| https://warera.realmarijn.nl/api-explorer | Community API explorer | Discover endpoint names, parameters and observed live response shapes for employee/company/transaction/gameStat APIs | Not official; endpoint and schema observations are supporting evidence only, not game-rule authority |
| https://gateway.warerastats.io/ | Community API gateway | Optional cached proxy and public dataset discovery | Third-party service; this build does not send personal API keys or account-specific calls through it |

## Live Economic Data endpoint map

- `user.getUserById` / `user.getUserLite`: identify and read the selected public player profile.
- `company.getCompanies`: enumerate companies for the selected player.
- `company.getById`: read company metadata.
- `employee.getCompanyRoster`: per-company employee list and hourly aggregate. Community explorer reports `hourly.production` in raw PP/hour and `hourly.wageCost` / `hourly.managerCost` in money/hour.
- `employee.getManagerPointValue`: incremental production points/hour attributed to one additional Management point for that company.
- `gameStat.getPpMoneyValue`: live money conversion for one Production Point.
- `transaction.getPaginatedTransactions`: bounded recent transaction page; never treated as a complete accounting ledger.

The live browser panel displays an after-payroll contribution proxy, not net profit. Raw inputs, completed sales, unsold inventory, taxes and other expenses remain outside the calculation until verified.


## Update 11 — advanced economy endpoint verification (2026-12-04)

- `company.getCompanies` (`userId`, `perPage`, `cursor`) and `company.getById` — endpoint parameters documented in the community API explorer; company list is cursor-paginated.
- `employee.getCompanyRoster` — community explorer reports per-employee `estimate.production` (raw PP/hour), `estimate.wage` (money/hour), and company hourly `{production, wageCost, managerCost, cap}`; public companyId lookup observed live.
- `company.getProductionBonus` — explorer notes post-v0.27 response contains `depositBonus` and `total`; strategic/ethic bonus fields were removed and deposit bonus currently observed as zero.
- `gameStat.getPpMoneyValue` — no-input procedure; returns current money value per PP. Called without an empty input object.
- `transaction.getPaginatedTransactions` — one bounded page (max 100); never treated as a complete ledger.
- `itemTrading.getPrices` and `gameConfig.getGameConfig` — current market reference prices and item recipes.
- `work.getStatsByCompany` — documented by community explorer as Premium-only; not called by default.

Community endpoint descriptions are discovery/observability evidence, not official game rules. Official game configuration remains the source for item recipes and production point requirements.
