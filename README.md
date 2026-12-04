# أدوات WarEra

## Repository layout

- `index.html` remains at the repository root for GitHub Pages.
- All Python tools, data collectors, analysis engines and tests are grouped in `tools/`.
- JSON datasets, configuration, SQLite history, documentation and GitHub workflows remain at the root/their existing locations because the application reads them from those paths.
- Run the collector with `python -m tools.fetch_data`; run tests with `python -m unittest discover -s tools -t . -v`.

موقع ثابت يعرض بيانات من API وارا الرسمي (تُحدَّث كل ساعة عبر GitHub Actions):
الأسعار، دفتر الأوامر، لاعبو المغرب، المعارك، الترتيب، حاسبة الربحية.
لتغيير الدولة: متغير WARERA_COUNTRY في update.yml. مفتاح API اختياري سرّ GitHub باسم WARERA_API_KEY.

الملفات التي ينتجها السكربت: data.json، history.json (تاريخ الأسعار)، map.json، config.json.

## فرص السوق وتحليل الإشارات
- تبويب «فرص السوق» يقارن سعر كل مورد بتاريخه في `history.json`، ويعرض المتوسط والنطاق التاريخي وموقع السعر وإشارات الشراء/البيع الإحصائية.
- `tools/alerts.py` يحسب الإشارات بعد كل تحديث ويحفظ حالتها في `alerts_state.json` لمنع تكرار الإشارة نفسها ما دامت فعّالة، مع احترام فترة التهدئة `cooldown_hours`.
- الإعدادات في `alerts.json`: الحدود التلقائية (`auto`) والحدود اليدوية لكل مورد (`buy_below` و `sell_above`). تظهر الحدود اليدوية أيضاً في جدول «فرص السوق».
- لا يعتمد تحليل السوق على خدمات إرسال خارجية. هذه إشارات وصفية مبنية على الأسعار المسجلة، وليست توقعاً أو نصيحة مالية، ولا تنفّذ عمليات شراء أو بيع داخل اللعبة.

## نواة التحليل وجودة البيانات
- `tools/intelligence.py` يحسب إحصاءات وصفية للأسعار من اللقطات التاريخية: المتوسط، الوسيط، التذبذب، موقع السعر داخل النطاق، والتغير المرصود خلال 24 ساعة و7 أيام.
- يضيف `tools/fetch_data.py` نتائج التحليل وتشخيص جودة البيانات داخل `data.json` تحت `analytics`.
- هذه المقاييس تصف البيانات المسجلة فقط؛ لا تتنبأ بالسوق ولا تنفذ أي عملية داخل اللعبة.
- الاختبارات: `python -m unittest discover -s tools -t . -v`.

## أرشيف التحليلات (SQLite)
- `tools/intelligence_store.py` يحفظ الأسعار في `intelligence.sqlite3` مع وقت الرصد، ويحفظ ملخصات اللاعبين والدول والتحالفات والمعارك مرة واحدة يومياً.
- يحتفظ الأرشيف بآخر 90 يوماً، ويحدّث السجل إذا أُعيد تشغيل نفس التحديث بدلاً من تكراره.
- جداول قاعدة البيانات: `price_snapshots` و`entity_snapshots` و`collection_runs`.
- حالة كل تشغيل: `HEALTHY` أو `WARNING` أو `FAILED`. الأخطاء الجزئية لا تمسح اللقطات السابقة.
- قاعدة البيانات تُحدّث مع GitHub Actions وتُحفظ في المستودع. لا تحتوي على مفاتيح API أو أسرار.
- تشغيل الاختبارات: `python -m unittest discover -s tools -t . -v`.

## محركات التحليل — Update 03
- `tools/player_engine.py`: ملخص مستويات اللاعبين وملفات المواطنين المخزنة، مع توضيح أن الأرقام تخص الذاكرة المحلية فقط.
- `tools/country_engine.py`: مقارنة الدول حسب قيم الترتيب المتاحة، وعدّ المناطق المرصودة لكل دولة. المؤشر النسبي من 100 يجمع متوسط النسب المئوية المتاحة للثروة والسكان النشطين والتطور والأضرار الأسبوعية؛ ليس ترتيباً رسمياً.
- `tools/alliance_engine.py`: عدد الدول الأعضاء وغير المعلّقة، وقيم السكان والأضرار الأسبوعية كما يوردها API.
- `tools/scoring.py`: حساب درجات النسب المئوية مع معالجة التعادل والقيم الناقصة.
- `tools/recommendation_engine.py`: ملاحظات مرتبطة بمصدرها، تركز على جودة البيانات وتغطيتها ولا تدّعي التنبؤ.
- تُجمع النتائج في `data.json` تحت `analytics.players` و`analytics.countries` و`analytics.alliances` و`analytics.recommendations`، وتُعرض في بطاقة جديدة داخل «المساعد الذكي».
- جميع المحركات تعمل محلياً دون طلبات شبكة إضافية. الاختبارات: `python -m unittest discover -s tools -t . -v`.


### Update 04 — Market order-book analytics

- `tools/market_engine.py` summarizes the best visible bid/ask, absolute and percentage spread, visible quantities and notional values, quantity imbalance, quote recency, and one-/two-sided coverage.
- The engine consumes only the `orders` snapshot returned by `tradingOrder.getTopOrders`; it does not infer hidden depth, completed trades, or future prices.
- Results are exposed under `data.json -> analytics -> order_book` and rendered in the assistant's “تحليل دفتر الأوامر” panel.
- Invalid/non-positive price or quantity rows are ignored.
- Run tests with `python -m unittest discover -s tools -t . -v`.

### Update 05 — Player growth intelligence

- `tools/player_engine.py` now builds compact daily baselines from the enriched `citizens.json` cache and compares the latest two valid snapshots.
- Reports observed XP and level increases for players present in both snapshots, including the comparison window and matched-player coverage.
- The snapshot collector no longer relies on the lite `users` list for level/XP/damage fields, which previously produced empty historical values; it reads those fields from the citizen cache.
- The assistant panel displays the top observed XP increases when two usable snapshots exist. Until then, it explains that a historical baseline is not yet available.
- Historical comparisons are descriptive only and do not claim full-population coverage or predict future player progress.
- Run tests with `python -m unittest discover -s tools -t . -v`.

### Update 06 — Country history intelligence

- `tools/intelligence_store.py` now retains daily country ranking metrics in the existing SQLite entity archive and exposes chronological history for an individual country.
- `tools/country_engine.py` compares the selected country's current wealth, active-population, development and weekly-damage ranking values with its latest archived daily baseline when both values are valid.
- The assistant panel displays the observed differences and the baseline date. If no archived baseline exists yet, it clearly says so instead of inventing a trend.
- Historical comparisons use the daily archive (90-day retention), not the current global leaderboard alone. They are descriptive snapshots, not official rankings or forecasts.
- The existing GitHub Actions workflow already commits `intelligence.sqlite3`, so no workflow secret or extra network request is required.
- Run tests with `python -m unittest discover -s tools -t . -v`.


### Update 07 — Military & battle intelligence

- `tools/military_engine.py` summarizes the active battles returned by the existing `battle.getBattles` collector, including battle type, current round, attacker/defender country, current-round damage, points, and hit counts when those fields exist.
- It aggregates observed participation by country and displays the game's own weekly and total country-damage ranking values where available.
- `data.json -> analytics -> military` exposes the results to the intelligence panel. The UI explicitly labels the data as the active-battle subset returned by the latest API response; a returned cursor is shown as a partial-coverage warning rather than silently treated as complete.
- `tools/intelligence_store.py` now archives a compact daily battle summary (no individual hit/player equipment records) in the existing 90-day SQLite entity archive.
- No new API endpoint is introduced. The engine makes no network calls and does not infer unobserved hits, battle outcomes, or future results.
- Run tests with `python -m unittest discover -s tools -t . -v`.

### Update 08 — Alliance Intelligence

- `tools/alliance_engine.py` now reports membership composition (active/suspended member countries), member-country names when the country lookup is available, leader ID, development values, and the API-reported population, weekly-damage, total-damage and development rankings.
- Alliances are sorted into separate population, weekly-damage and development views; the engine does not combine unrelated measures into an invented overall power score.
- `tools/intelligence_store.py` archives the additional alliance ranking values in the existing daily SQLite entity snapshots. `tools/fetch_data.py` loads the latest saved daily baseline for each observed alliance and passes it to the engine.
- The assistant UI displays membership composition, reported ranking values and day-over-day deltas only when a prior daily snapshot exists. Until then, it explicitly reports that history is unavailable.
- No new API endpoint or network request was added. Missing ranking values remain unavailable rather than being treated as zero.
- Run tests with `python -m unittest discover -s tools -t . -v`.

## Update 09 — Strategy Intelligence

- `tools/strategy_engine.py` builds evidence-linked daily priorities, market watch opportunities, and risk alerts from the latest collected analytics.
- The strategy output is descriptive: it does not forecast prices, guarantee returns, or generate personalized actions.
- Market watch rules require a two-sided visible order book, a narrow spread, sufficient visible orders, and recent quotes. Wide spreads, one-sided books, old quotes, partial battle pagination, and data-quality warnings are surfaced as risks.
- The dashboard now includes a Strategy Intelligence summary and a client-side trade scenario calculator. The calculator applies the entered fee to sale proceeds and explicitly excludes unentered costs.
- `simulate_trade` and `compare_decisions` are pure helpers for transparent scenario comparisons and are covered by unit tests.


## Update 10 — Economic Build Intelligence

- `tools/economic_optimizer.py` reads skill levels, per-level values, exact cumulative costs, unlock levels and maximum levels from the live `gameConfig.getGameConfig` response.
- The active economic registry is dynamic: Energy, Production, Companies, Management and Leadership appear only when present in the live config. Entrepreneurship is historical only and cannot be recommended.
- Account Skill Levels, displayed values and Skill Points spent are stored separately. A displayed value is mapped only when it uniquely matches a value in the live config.
- Optional account collection: set the repository variable `WARERA_PLAYER_ID`. The account screenshot referenced by the user was not included in the Update 09 archive; the dashboard does not invent its values.
- Edit `economic_profile.json` with verified employee, wage, tax, self-work, energy and company-expansion economics. Empty or unknown fields intentionally prevent unsupported ROI claims.
- The optimizer enumerates feasible skill allocations against exact config costs and unlocks, compares marginal net profit and can recommend saving Skill Points.
- The personal default is Eco Build / Maximize / Long-term. UI preference changes are local to the current browser.
- Update 10 does not assert a personal optimum until the actual account allocation, Skill Point budget and relevant economic inputs are available.
- Run tests with `python -m unittest discover -s tools -t . -v`.
- Full implementation and verification notes: `UPDATE_10_REPORT.md`.

- `tools/build_profile_engine.py` + `build_profiles.json` preserve verified Eco / War / Hybrid / custom builds for allocation comparison. Add other players' exact Skill Levels; displayed values are not accepted as levels.
- A global economic optimum is withheld if any relevant channel (employees, self-work, training, storage/inputs, energy, companies or Leadership) remains unquantified. Enter explicit zero only when the channel is genuinely unused.

- `account_override.json` is the screenshot-first account override. Place the original image unchanged in `account_reference/` and set its exact filename. Unknown values must remain blank; screenshot levels take priority over public API fallback values.


## Update 10.1 — Live Economic Data Integration

- The Economic Build panel now has a **جلب بيانات الاقتصاد الحية** action. It resolves the entered username, reads the public player/company data, and requests each company's live employee roster and hourly estimate directly from the official WarEra API from the user's browser.
- Verified endpoint names against the community API Explorer (discovery/observability source, not official game rules): `user.getUserById` / `user.getUserLite`, `company.getCompanies`, `company.getById`, `employee.getCompanyRoster`, `employee.getManagerPointValue`, `gameStat.getPpMoneyValue`, and `transaction.getPaginatedTransactions`.
- The live panel reports employee count, raw Production Points/hour, live PP money value, wage cost/hour, manager cost/hour, and the contribution remaining after payroll. `employee.getCompanyRoster.hourly.production` is raw PP/hour; it is converted with `gameStat.getPpMoneyValue`.
- The +1 Management display uses `employee.getManagerPointValue` and shows only the extra production and its gross PP-money equivalent. It does not include any change in manager compensation or other costs.
- Recent transactions are displayed as a one-page sample only; they are not treated as a complete accounting ledger.
- **Important accounting boundary:** contribution after payroll is not net profit. Raw-material/input costs, actual sales/unsold output, storage constraints, taxes and other operating expenses remain excluded unless separately verified. The live panel does not silently feed this partial contribution into the global Skill Point optimizer and does not issue an unsupported optimum.
- The API key is optional for the public company roster flow. If supplied, browser requests go directly to `api2.warera.io`; the new panel does not transmit it to the project server or write the live results to `localStorage`. The existing “remember in this browser” checkbox in the Account tab still controls whether the user explicitly saves the key locally.
- No API key, employee roster or personal transaction sample is committed into the repository.
- Local verification: 57 Python unit tests pass; both JavaScript bundles pass `node --check`; JSON files parse. Live network execution was not possible from the build environment, so the user should run the button in their browser to verify their own account response.


## Update 11 — Advanced Economy Intelligence

- When `WARERA_PLAYER_ID` is configured, the scheduled collector fetches up to 30 owned companies, company details, employee rosters/hourly totals, production-bonus response, current PP money value and one bounded page of the player's transactions. API failures are recorded per company/endpoint and do not erase previous intelligence.
- `tools/economy_intelligence.py` compares companies and employee contribution proxies, estimates recipe input costs from current `gameConfig.items.productionNeeds` and `itemTrading.getPrices`, and exposes explicit storage fields only when returned by the company API.
- Market-price margins are pre-labor/fees/tax and do not guarantee a sale. After-payroll contribution is not net profit. A net-profit estimate is emitted only when the user supplies per-company sell-through, tax cost/hour, other operating cost/hour and upgrade cost/hour assumptions (plus known revenue and input costs) in `economic_profile.json -> company_assumptions`; no assumption is silently invented.
- Daily company economy summaries are archived in the existing SQLite `entity_snapshots` table under `company_economy`, sharing the existing 90-day retention.
- The dashboard includes company, employee and production-chain comparisons. Premium-only `work.getStatsByCompany` history is not requested automatically.
- Run `python -m unittest discover -s tools -t . -v`.

## Update 12 — Advanced Military Intelligence

Update 12 extends the military dashboard with descriptive analysis of the recent `lastHits` records returned inside active battle rounds: player sample totals, recorded damage, miss/critical rates where flags exist, weapon observations and equipment fields. When `WARERA_PLAYER_ID` is configured, the collector also attempts the full user profile, skill block and current equipped items. Missing fields and endpoint failures remain explicit.

These are bounded recent samples, not complete battle history or lifetime player performance. No damage, armor, dodge, precision or energy formula is invented. See `UPDATE_12_REPORT.md` for scope, evidence, limitations and deployment.

## Update 13 — Personal Strategy Engine

`tools/personal_strategy_engine.py` connects the available economic, military and strategy outputs into an explainable personal summary. It preserves the default profile `ECONOMIC / MAXIMIZE / long_term`, supports Economic Maximize, Economic Stability, Military Maximize, Hybrid and Custom profiles, and only creates account-specific recommendations when the underlying data is present. The browser dashboard includes a two-option decision simulator using user-entered upfront cost, daily net result, one-time benefit and duration. It does not forecast game outcomes or invent missing costs. See `UPDATE_13_REPORT.md`.

## Update 14 — Intelligence Automation

`tools/automation_engine.py` builds a website-first monitoring dashboard from supported API data: market prices/orders, company and employee statistics, countries, alliances, active battles, rankings and game configuration. It exposes current market alerts from the existing duplicate-protected signal engine, tracks company/employee/country/alliance/battle/ranking changes when two daily snapshots exist, detects game-config fingerprint changes, and writes daily/weekly report history with 90-day retention. The dashboard includes data freshness, monitoring coverage, alerts, change events, report summaries and a browser-local decision journal where expected and actual results can be entered manually. No external messaging or bot delivery is used. See `UPDATE_14_REPORT.md`.


## Update 15 — AI Intelligence Core
- `tools/ai_core.py` builds a deterministic, explainable strategic context from existing Update 10–14 analytics.
- Validates snapshot age, source errors and quality status; missing values remain unknown.
- Produces evidence-linked, confidence-labelled advisory recommendations and a stable analysis fingerprint.
- `ai_config.json` controls enablement, maximum snapshot age and recommendation count. `ai_state.json` stores runtime metadata only.
- `data.json -> analytics -> ai_intelligence` exposes the output; the website has an Update 15 panel.
- The core is read-only: no external LLM, no game actions, no extra API calls and no Dev Server data.
- Tests: `python -m unittest discover -s tools -t . -v`.

## Update 16 — AI Situation Awareness

- `tools/situation_awareness.py` consumes the existing official Live snapshot and verified SQLite history to build one explainable situation report.
- Detects significant price changes, country/alliance/battle metric changes when compatible historical observations exist, explicit data-quality problems, and partial military coverage.
- Reuses Update 15's validated strategic context and confidence when available, and reuses existing Strategy/Economy opportunity outputs rather than duplicating their calculations.
- Persists a deduplicated event timeline in the additive SQLite `situation_events` table. Ongoing warnings can resolve when their condition disappears; historical changes remain recorded.
- The dashboard adds an `UPDATE 16 — AI SITUATION AWARENESS` panel.
- Read-only advisory mode; no external AI API, no Dev Server data, and no game actions. Unknown resource availability remains unknown.
- See `UPDATE_16_REPORT.md` and `CHANGELOG_UPDATE16.md`. Run `python -m unittest discover -s tools -t . -v`.
