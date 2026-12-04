# WARERA INTELLIGENCE — Update 10 Report

## Scope

Update 10 extends Update 09. It does not replace or remove Updates 01–09. It adds an account-aware Economic Build layer and a constrained economic skill optimizer.

## Implemented

- `economic_optimizer.py` builds the active economic skill registry from the latest `gameConfig.getGameConfig` response.
- The registry includes Energy, Production, Companies, Management and Leadership only when each skill exists in the live configuration. Entrepreneurship is retained only as a historical migration/audit label and is never an active upgrade.
- Every available level's `value`, `totalCost`, incremental `cost` and `unlockAtLevel` are read from the live config. No universal cost formula is used.
- Account extraction keeps explicit Skill Levels, displayed/current values, raw skill data and Skill Points spent as separate fields. `account_override.json` gives screenshot-derived levels priority over API fallback values; the original image is kept in `account_reference/` and is marked preserved only if the exact file exists there.
- Displayed values are mapped to a Skill Level only if there is exactly one exact match in the current live config. Ambiguous or unmatched values remain unknown.
- Optional account collection uses `WARERA_PLAYER_ID` and the existing public `user.getUserLite` / `company.getCompanies` calls.
- `economic_profile.json` is a user-editable input file for actual employees, wages, company expansion assumptions, self-work margins, taxes and energy overflow value.
- The profit model separates employee Production statistics from the player's Production skill. It models employee base output as Production / 4 per hour, applies the configured Management value, employee happiness, tool bonus, same-good bonus (capped at 20%), core-region bonus and an explicitly supplied manager bonus.
- The model calculates net margin after supplied wages, wage tax and other operating costs. It does not infer market selling prices, raw-material costs, training costs or company profitability.
- Self-work output comes from the live Production skill value in the game config, and daily work is constrained by user-supplied energy availability and work cost.
- Energy capacity and additional company slots are valued only when the user supplies a measurable recovered-energy or marginal-company net-profit assumption.
- The optimizer enumerates feasible combinations within the Skill Point budget, using exact live cumulative costs, unlock requirements and max levels. It compares the result against the current allocation and can recommend saving points.
- The dashboard shows the live skill registry, account-data completeness, recommendation status and user-local Eco Build / Maximize / Long-term defaults.
- Added `build_profile_engine.py` and `build_profiles.json` so verified Eco, War, Hybrid and custom player allocations can be imported and compared without changing the personal Eco Build default.
- The dashboard can filter imported build profiles and reorder the next-skill comparison by net profit or profit per Skill Point. The primary personal optimizer remains Maximize.
- Added `test_economic_optimizer.py` and `test_build_profile_engine.py`.
- Validation before Update 10.1: 54/54 Python unit tests passed; all Python modules compiled; both inline JavaScript bundles passed `node --check`; all project JSON files parsed successfully.

## Live-mechanics evidence and verification status

**Confirmed by official WarEra v0.27 notes (25 October 2026):**
- Entrepreneurship removed and points refunded.
- Energy: 100 base + 10 per level.
- Self-work Production: 30 base + 3 per level.
- Management gives +2% employee production per point.
- Leadership introduced and unlocks at player level 10.
- Employees produce Production / 4 each hour; happiness, tools, time on the same good, Management and core-region status affect output.
- Employee wages are paid hourly; wage costs and income tax are part of the economic model.

**Live status:** The official v0.27 notes identify these as v0.27 changes. The official October 29 live follow-up says v0.27 was running live and that Entrepreneurship had been replaced by Leadership. The application still treats the current API config as the source of truth for exact costs, max levels and unlocks.

**v0.28.5-beta (30 November 2026):** The official article is explicitly labeled beta. Its cross-company tool behavior, workforce profit comparison UI and other beta changes are not promoted to confirmed live rules by this update. They are not required for the optimizer's core formulas. Re-check the live game config and official release notes before enabling any beta-only mechanic.

**API limitation during this build:** The official API documentation lists `gameConfig.getGameConfig`, but the live API response could not be retrieved in this build environment because DNS/network resolution was unavailable. The project is wired to fetch it on every scheduled data refresh. Until the workflow successfully fetches a current response, the bundled config snapshot must not be described as current live config.

## Personal account data limitation

The supplied Update 09 ZIP does not contain the account screenshot referenced in the Update 10 requirements. No screenshot values were fabricated or substituted. Upload the original screenshot unchanged into `account_reference/` and enter its exact filename in `account_override.json`; screenshot-derived levels take priority over API fallback values. `WARERA_PLAYER_ID` is optional and must be configured by the owner. The dashboard will show unknown account values until the screenshot or verified account profile data is available.

The current archive also does not contain an authoritative Skill Point budget or complete employee/company economic inputs. Therefore no personal next-skill recommendation or numerical long-term optimum is asserted from the archive alone.

## Optimization model and limitations

- Employee hourly output uses the documented Production / 4 base and multiplicative bonuses.
- Profit requires user-supplied net money value per production point, employee wages, tax, tool and happiness values, and other hourly costs.
- Self-work requires user-supplied net value per production point, realistic actions/day, energy budget and other costs.
- Extra company slots require an explicit marginal company net-profit assumption and a planned expansion count.
- Energy requires an explicit estimate of overflow energy recovered per additional capacity unit and its net money value.
- Leadership is present in the live registry when returned, but its training/event effects are not assigned invented monetary values. It will not receive a fabricated ROI.
- Training costs and benefits, raw material recipes, market price impact, storage caps and other operating expenses must be supplied or separately verified before they can affect the optimum.
- The exhaustive search is bounded; if the search space exceeds the configured safety limit, it reports insufficient data rather than approximating an optimum.
- A global optimum is withheld whenever an economic channel is unquantified. Explicit zero values are accepted only when the user confirms that a channel is not part of the account's plan.

## Deployment

1. Extract the archive and upload the contents of `bbb-main` to the existing repository, preserving Updates 01–09.
2. Optionally add repository variable `WARERA_PLAYER_ID` with the account's exact player ID.
3. Edit `economic_profile.json` with verified current economic inputs and available Skill Points. Do not guess missing values.
4. Run the existing **Update data** workflow.
5. Confirm that `config.json` is refreshed and `data.json -> analytics -> economic_optimizer` contains the current registry and account status.
6. Open the AI Assistant tab and inspect Economic Build Intelligence.

No API key is written into the repository. Existing `WARERA_API_KEY` remains an optional GitHub Actions secret.


## Update 10.1 — Live Economic Data Integration (4 December 2026)

### Implemented

- Added a browser-side **Live Economic Data** action inside Economic Build Intelligence. It uses the username already entered in the Account panel and calls WarEra endpoints directly from the browser.
- Retrieves the selected player's profile and company IDs, then requests `employee.getCompanyRoster`, `employee.getManagerPointValue`, and `company.getById` per company. It also requests `gameStat.getPpMoneyValue` and a bounded first page of `transaction.getPaginatedTransactions`.
- Shows per-company employee count, production points/hour, gross output value/hour, wage cost/hour, manager cost/hour, contribution after payroll/hour, and the incremental production/gross value associated with one Management point when returned.
- Shows employee roster details where returned. Recent transactions are summarized by observed type, clearly labelled as a one-page sample.
- Live results remain in the current page/session; this new panel does not write account data to `data.json`, `localStorage`, or GitHub. The API key, if entered, is sent directly to `api2.warera.io`. The existing explicit “remember” option remains separate and may store the key in browser localStorage.
- Added `economic_live.py` pure helpers and tests for safe company contribution accounting and transaction sample labelling.

### Accounting safeguards

- Employee production from `employee.getCompanyRoster.hourly.production` is treated as raw Production Points/hour, not money.
- Gross output value is calculated only when both production and the live `gameStat.getPpMoneyValue` are numeric.
- Contribution after payroll is `gross output value - wageCost - managerCost`. It is **not** labelled net profit.
- Raw material/input costs, actual sales absorption, unsold output, storage constraints, taxes and other operating expenses are not assumed.
- `employee.getManagerPointValue` is displayed as incremental production only; no monetary ROI or skill recommendation is calculated without the associated marginal compensation and operating-cost data.
- The recent transaction endpoint is one page (up to 100 rows); it is not a complete ledger and is not used to infer total sales or tax rates.
- The live panel does not override the optimizer's verified-input requirements or assert a mathematically optimal Skill Point allocation from partial live data.

### Evidence and verification status

- Official game/API reference: `https://api2.warera.io/docs` for the official API surface and `https://warera.io/en/articles/v0-27-0bfe36` for official v0.27 economic rules.
- Endpoint discovery and live-response notes: `https://warera.realmarijn.nl/api-explorer` (community-maintained API explorer; useful for endpoint names, parameters and observed response shapes, not authoritative for game rules). The explorer documents `employee.getCompanyRoster` as public for arbitrary company IDs, its `hourly.production` as raw Production Points/hour, wages/managerCost as money/hour, and `gameStat.getPpMoneyValue` as the conversion value.
- Official `v0.28.5-beta` article dated 30 November 2026 remains explicitly labelled beta in the article; Update 10.1 does not promote beta-only mechanics to confirmed live rules. Source: `https://warera.io/en/articles/v0-28-5-beta-xmas-event-cc4e1c`.
- Local validation: 57/57 Python unit tests pass; all Python modules compile; both JavaScript bundles pass `node --check`; project JSON files parse.
- Live API requests could not be executed from the build container because DNS resolution was unavailable. Therefore endpoint responses are not claimed as freshly fetched for the user's account; the live button performs that check in the user's browser.
