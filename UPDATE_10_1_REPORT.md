# WarEra Intelligence — Update 10.1

Date: 4 December 2026

## What changed

This is an additive extension to Update 10. It preserves Updates 01–09 and the existing Economic Build optimizer.

### Live Economic Data panel

Open **المساعد الذكي → Economic Build Intelligence** and press **جلب بيانات الاقتصاد الحية**. The tool uses the username in the **حسابي** section and queries the WarEra API from the browser.

It requests:

- `user.getUserById` (fallback: `user.getUserLite`)
- `company.getCompanies`
- `company.getById`
- `employee.getCompanyRoster`
- `employee.getManagerPointValue`
- `gameStat.getPpMoneyValue`
- `transaction.getPaginatedTransactions` (one page, up to 100 rows)

### What is calculated

For each company, where fields are available:

`gross output value/hour = production points/hour × live money value per production point`

`contribution after payroll/hour = gross output value/hour − wage cost/hour − manager cost/hour`

This is a payroll-adjusted contribution proxy. It is not net profit and is not used as a final Skill Point recommendation.

### What is deliberately not inferred

- Raw material/input costs
- Actual completed sales or the portion of output that sells
- Unsold inventory and storage blockage
- Taxes and all other operating costs
- Incremental manager compensation after a Management upgrade

The Management-point endpoint is shown only as extra production and its gross PP-money equivalent. No ROI is claimed without its incremental costs.

### Privacy and API key

The new panel makes requests directly to `https://api2.warera.io/trpc/`. It does not send the API key to the project host and does not write the live result to the repository or localStorage. The existing checkbox in the Account panel can still explicitly remember the key in the browser's localStorage; leave it unchecked if you do not want that.

The public company roster flow may work without an API key. If the API rejects a request, the panel reports the error instead of filling missing values with estimates.

## Verification

- 57/57 Python unit tests passed.
- Python modules compile.
- Both JavaScript bundles pass Node syntax checks.
- All project JSON files parse.
- Network access from the build container was unavailable, so no live response is claimed from this build run. Use the in-app button to test your own player ID/account in your browser.

## Source hierarchy

Official WarEra patch notes and official API documentation are the sources for game rules and the official API surface. The community API Explorer is used only to discover endpoint names and observed response fields; it is not treated as an official game-rule source. See `SOURCES.md`.
