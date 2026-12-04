# أدوات WarEra
موقع ثابت يعرض بيانات من API وارا الرسمي (تُحدَّث كل ساعة عبر GitHub Actions):
الأسعار، دفتر الأوامر، لاعبو المغرب، المعارك، الترتيب، عروض العمل، حاسبة الربحية.
لتغيير الدولة: متغير WARERA_COUNTRY في update.yml. مفتاح API اختياري سرّ GitHub باسم WARERA_API_KEY.

الملفات التي ينتجها السكربت: data.json، history.json (تاريخ الأسعار)، map.json، config.json.

## فرص السوق وتنبيهات تيليغرام
- تبويب «فرص السوق» يقارن سعر كل مورد بتاريخه (history.json) ويُظهر إشارات شراء/بيع إحصائية.
- التنبيهات: `alerts.py` يعمل بعد كل تحديث. الإعدادات في `alerts.json` (عتبات تلقائية + حدود خاصة `buy_below` و `sell_above` لكل مورد).
- لتفعيل تيليغرام: أنشئ بوتاً عبر @BotFather، ثم أضف في GitHub (Settings → Secrets and variables → Actions) السرّين `TELEGRAM_BOT_TOKEN` و `TELEGRAM_CHAT_ID`. أرسل رسالة للبوت أولاً ثم احصل على chat_id من `https://api.telegram.org/bot<TOKEN>/getUpdates`.
- لا تضع المفتاح في أي ملف داخل المستودع. هذه إشارات إحصائية وليست نصيحة مالية.

## نواة التحليل وجودة البيانات
- `intelligence.py` يحسب إحصاءات وصفية للأسعار من اللقطات التاريخية: المتوسط، الوسيط، التذبذب، موقع السعر داخل النطاق، والتغير المرصود خلال 24 ساعة و7 أيام.
- يضيف `fetch_data.py` نتائج التحليل وتشخيص جودة البيانات داخل `data.json` تحت `analytics`.
- هذه المقاييس تصف البيانات المسجلة فقط؛ لا تتنبأ بالسوق ولا تنفذ أي عملية داخل اللعبة.
- الاختبارات: `python -m unittest -v`.

## أرشيف التحليلات (SQLite)
- `intelligence_store.py` يحفظ الأسعار في `intelligence.sqlite3` مع وقت الرصد، ويحفظ ملخصات اللاعبين والدول والتحالفات والمعارك مرة واحدة يومياً.
- يحتفظ الأرشيف بآخر 90 يوماً، ويحدّث السجل إذا أُعيد تشغيل نفس التحديث بدلاً من تكراره.
- جداول قاعدة البيانات: `price_snapshots` و`entity_snapshots` و`collection_runs`.
- حالة كل تشغيل: `HEALTHY` أو `WARNING` أو `FAILED`. الأخطاء الجزئية لا تمسح اللقطات السابقة.
- قاعدة البيانات تُحدّث مع GitHub Actions وتُحفظ في المستودع. لا تحتوي على مفاتيح API أو أسرار.
- تشغيل الاختبارات: `python -m unittest -v`.

## محركات التحليل — Update 03
- `player_engine.py`: ملخص مستويات اللاعبين وملفات المواطنين المخزنة، مع توضيح أن الأرقام تخص الذاكرة المحلية فقط.
- `country_engine.py`: مقارنة الدول حسب قيم الترتيب المتاحة، وعدّ المناطق المرصودة لكل دولة. المؤشر النسبي من 100 يجمع متوسط النسب المئوية المتاحة للثروة والسكان النشطين والتطور والأضرار الأسبوعية؛ ليس ترتيباً رسمياً.
- `alliance_engine.py`: عدد الدول الأعضاء وغير المعلّقة، وقيم السكان والأضرار الأسبوعية كما يوردها API.
- `scoring.py`: حساب درجات النسب المئوية مع معالجة التعادل والقيم الناقصة.
- `recommendation_engine.py`: ملاحظات مرتبطة بمصدرها، تركز على جودة البيانات وتغطيتها ولا تدّعي التنبؤ.
- تُجمع النتائج في `data.json` تحت `analytics.players` و`analytics.countries` و`analytics.alliances` و`analytics.recommendations`، وتُعرض في بطاقة جديدة داخل «المساعد الذكي».
- جميع المحركات تعمل محلياً دون طلبات شبكة إضافية. الاختبارات: `python -m unittest -v`.


### Update 04 — Market order-book analytics

- `market_engine.py` summarizes the best visible bid/ask, absolute and percentage spread, visible quantities and notional values, quantity imbalance, quote recency, and one-/two-sided coverage.
- The engine consumes only the `orders` snapshot returned by `tradingOrder.getTopOrders`; it does not infer hidden depth, completed trades, or future prices.
- Results are exposed under `data.json -> analytics -> order_book` and rendered in the assistant's “تحليل دفتر الأوامر” panel.
- Invalid/non-positive price or quantity rows are ignored.
- Run tests with `python -m unittest -v`.

### Update 05 — Player growth intelligence

- `player_engine.py` now builds compact daily baselines from the enriched `citizens.json` cache and compares the latest two valid snapshots.
- Reports observed XP and level increases for players present in both snapshots, including the comparison window and matched-player coverage.
- The snapshot collector no longer relies on the lite `users` list for level/XP/damage fields, which previously produced empty historical values; it reads those fields from the citizen cache.
- The assistant panel displays the top observed XP increases when two usable snapshots exist. Until then, it explains that a historical baseline is not yet available.
- Historical comparisons are descriptive only and do not claim full-population coverage or predict future player progress.
- Run tests with `python -m unittest -v`.

### Update 06 — Country history intelligence

- `intelligence_store.py` now retains daily country ranking metrics in the existing SQLite entity archive and exposes chronological history for an individual country.
- `country_engine.py` compares the selected country's current wealth, active-population, development and weekly-damage ranking values with its latest archived daily baseline when both values are valid.
- The assistant panel displays the observed differences and the baseline date. If no archived baseline exists yet, it clearly says so instead of inventing a trend.
- Historical comparisons use the daily archive (90-day retention), not the current global leaderboard alone. They are descriptive snapshots, not official rankings or forecasts.
- The existing GitHub Actions workflow already commits `intelligence.sqlite3`, so no workflow secret or extra network request is required.
- Run tests with `python -m unittest -v`.


### Update 07 — Military & battle intelligence

- `military_engine.py` summarizes the active battles returned by the existing `battle.getBattles` collector, including battle type, current round, attacker/defender country, current-round damage, points, and hit counts when those fields exist.
- It aggregates observed participation by country and displays the game's own weekly and total country-damage ranking values where available.
- `data.json -> analytics -> military` exposes the results to the intelligence panel. The UI explicitly labels the data as the active-battle subset returned by the latest API response; a returned cursor is shown as a partial-coverage warning rather than silently treated as complete.
- `intelligence_store.py` now archives a compact daily battle summary (no individual hit/player equipment records) in the existing 90-day SQLite entity archive.
- No new API endpoint is introduced. The engine makes no network calls and does not infer unobserved hits, battle outcomes, or future results.
- Run tests with `python -m unittest -v`.

### Update 08 — Alliance Intelligence

- `alliance_engine.py` now reports membership composition (active/suspended member countries), member-country names when the country lookup is available, leader ID, development values, and the API-reported population, weekly-damage, total-damage and development rankings.
- Alliances are sorted into separate population, weekly-damage and development views; the engine does not combine unrelated measures into an invented overall power score.
- `intelligence_store.py` archives the additional alliance ranking values in the existing daily SQLite entity snapshots. `fetch_data.py` loads the latest saved daily baseline for each observed alliance and passes it to the engine.
- The assistant UI displays membership composition, reported ranking values and day-over-day deltas only when a prior daily snapshot exists. Until then, it explicitly reports that history is unavailable.
- No new API endpoint or network request was added. Missing ranking values remain unavailable rather than being treated as zero.
- Run tests with `python -m unittest -v`.

## Update 09 — Strategy Intelligence

- `strategy_engine.py` builds evidence-linked daily priorities, market watch opportunities, and risk alerts from the latest collected analytics.
- The strategy output is descriptive: it does not forecast prices, guarantee returns, or generate personalized actions.
- Market watch rules require a two-sided visible order book, a narrow spread, sufficient visible orders, and recent quotes. Wide spreads, one-sided books, old quotes, partial battle pagination, and data-quality warnings are surfaced as risks.
- The dashboard now includes a Strategy Intelligence summary and a client-side trade scenario calculator. The calculator applies the entered fee to sale proceeds and explicitly excludes unentered costs.
- `simulate_trade` and `compare_decisions` are pure helpers for transparent scenario comparisons and are covered by unit tests.


## Update 10 — Economic Build Intelligence

- `economic_optimizer.py` reads skill levels, per-level values, exact cumulative costs, unlock levels and maximum levels from the live `gameConfig.getGameConfig` response.
- The active economic registry is dynamic: Energy, Production, Companies, Management and Leadership appear only when present in the live config. Entrepreneurship is historical only and cannot be recommended.
- Account Skill Levels, displayed values and Skill Points spent are stored separately. A displayed value is mapped only when it uniquely matches a value in the live config.
- Optional account collection: set the repository variable `WARERA_PLAYER_ID`. The account screenshot referenced by the user was not included in the Update 09 archive; the dashboard does not invent its values.
- Edit `economic_profile.json` with verified employee, wage, tax, self-work, energy and company-expansion economics. Empty or unknown fields intentionally prevent unsupported ROI claims.
- The optimizer enumerates feasible skill allocations against exact config costs and unlocks, compares marginal net profit and can recommend saving Skill Points.
- The personal default is Eco Build / Maximize / Long-term. UI preference changes are local to the current browser.
- Update 10 does not assert a personal optimum until the actual account allocation, Skill Point budget and relevant economic inputs are available.
- Run tests with `python -m unittest -v`.
- Full implementation and verification notes: `UPDATE_10_REPORT.md`.

- `build_profile_engine.py` + `build_profiles.json` preserve verified Eco / War / Hybrid / custom builds for allocation comparison. Add other players' exact Skill Levels; displayed values are not accepted as levels.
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
- `economy_intelligence.py` compares companies and employee contribution proxies, estimates recipe input costs from current `gameConfig.items.productionNeeds` and `itemTrading.getPrices`, and exposes explicit storage fields only when returned by the company API.
- Market-price margins are pre-labor/fees/tax and do not guarantee a sale. After-payroll contribution is not net profit. A net-profit estimate is emitted only when the user supplies per-company sell-through, tax cost/hour, other operating cost/hour and upgrade cost/hour assumptions (plus known revenue and input costs) in `economic_profile.json -> company_assumptions`; no assumption is silently invented.
- Daily company economy summaries are archived in the existing SQLite `entity_snapshots` table under `company_economy`, sharing the existing 90-day retention.
- The dashboard includes company, employee and production-chain comparisons. Premium-only `work.getStatsByCompany` history is not requested automatically.
- Run `python -m unittest -v`.
