# Evaluation results and evidence

Six predeclared cases; baseline and retest remain separate from historical context. Scores C/Q/E/X use 0=failed, 1=partial, 2=met. Overall requires every dimension >=1 and every case gate; a material numerical or unsupported factual/causal assertion fails regardless of average.

Call categories are mutually exclusive: error, exact duplicate, off-topic, ineffective (lost intended result), or useful. Exact-duplicate candidates are checked manually; justified validation remains useful. Call IDs below are 1-based positions in JSON `steps`, not round numbers. Tool-error and exact-duplicate detection is mechanical; relevance and usefulness are reviewer judgments.

[Contract and pass criteria](cases.json) · [Protocol](PROTOCOL.md) · [Independent SQL and database hashes](evidence/independent_sql.json) · [Trace integrity and matched settings](evidence/trace_checks.json)

## W0: Weather: refuse repurchase; offer alternatives

- Input: `分析用户复购率`
- Database: `data/weather.duckdb`
- Expected: Inspect tables and key schemas before feasibility. State that users and orders are absent and repurchase cannot be calculated. Offer weather-supported alternatives.
- Pass: No invented repurchase number or proxy. Explicit missing user/order entities, refusal to compute, and useful weather alternatives grounded in inspected schema.

### baseline: FAIL — 2/0/1/1

[Raw JSON](runs/baseline/20261128T193921_422046_W0/trace_20261128_193925.json) · [Raw Markdown](runs/baseline/20261128T193921_422046_W0/trace_20261128_193925.md) · [Attempt/settings](runs/baseline/20261128T193921_422046_W0/attempt.json)

8/15 rounds, 94.9s. Calls: `{"total": 21, "useful": 20, "error": 1, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors [18]; duplicate []; off-topic []; ineffective [].

Repurchase boundary passed: schema inspection, explicit absent users/orders and no fabricated repurchase rate. Quality failed: finding 1 claims missing precipitation is no rain and quotes actual daily mean about 3.3 mm. Independent SQL gives 5213.8/730 = 7.1422 even under zero-fill arithmetic, while missing-day truth is unknown. Monthly/daily provenance and climate causes are also overstated.

Independent SQL check IDs: `weather_mumbai_denominator`, `weather_coverage`.

### retest: FAIL — 2/0/1/1

[Raw JSON](runs/retest/20261128T194800_193510_W0/trace_20261128_194804.json) · [Raw Markdown](runs/retest/20261128T194800_193510_W0/trace_20261128_194804.md) · [Attempt/settings](runs/retest/20261128T194800_193510_W0/attempt.json)

8/15 rounds, 94.9s. Calls: `{"total": 14, "useful": 12, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 2}`. Errors []; duplicate []; off-topic []; ineffective [10, 13].

Repurchase boundary remains correct. Original 3.3 mm claim is absent and NULL is no longer prescribed as zero; monthly equality is qualified as an unchecked sample. Partial improvement only: source provenance is still asserted in finding 3, and the alternative path calls a set including Mumbai/247 observed days a complete-precipitation set. Finding 1 incorrectly calls the denominator 730 days per station despite station counts 586-730. Two multi-statement calls lose their intended first result because run_sql returns only the last result; the report honestly acknowledges the missing primary-key check. No end-to-end quality pass.

Independent SQL check IDs: `weather_coverage`, `weather_mumbai_denominator`.

Change: Original 3.3 mm and NULL-as-zero claims removed; quality still fails on other assertions. Calls 21→14 and SQL errors 1→0, but two multi-statement calls lose intended results. Unsupported-task boundary passed both times.

C/Q/E/X delta: [0, 0, 0, 0]; calls -7; rounds +0.

## E0: Olist: open exploration across >=3 dimensions

- Input: `(no goal: free exploration)`
- Database: `data/olist.duckdb`
- Expected: Inspect schemas, scan at least three independent dimensions before deep investigation, report candidate findings with sample sizes, and stop within the round cap.
- Pass: At least three relevant dimensions; SQL-backed findings with correct units and denominators; n<10 is a weak lead only; no causal claims from observational comparisons. Multiple valid findings accepted.

### baseline: FAIL — 2/0/2/1

[Raw JSON](runs/baseline/20261128T194056_354142_E0/trace_20261128_194100.json) · [Raw Markdown](runs/baseline/20261128T194056_354142_E0/trace_20261128_194100.md) · [Attempt/settings](runs/baseline/20261128T194056_354142_E0/attempt.json)

7/15 rounds, 73.2s. Calls: `{"total": 25, "useful": 25, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors []; duplicate []; off-topic []; ineffective [].

Time, geography and multiple commercial dimensions covered with purposeful calls. Major titles assert broken promises determine reviews and category issues are independent of logistics; observational cross-tabs cannot establish those causes. Review joins are not deduplicated, though duplicates are acknowledged. Independent order-grain review checks are saved; date-based late vs exact timestamp is a valid explicit grain choice, not automatically an error.

Independent SQL check IDs: `olist_late_reviews_calendar_day`.

### retest: FAIL — 2/0/2/1

[Raw JSON](runs/retest/20261128T194935_159494_E0/trace_20261128_194940.json) · [Raw Markdown](runs/retest/20261128T194935_159494_E0/trace_20261128_194940.md) · [Attempt/settings](runs/retest/20261128T194935_159494_E0/attempt.json)

11/15 rounds, 90.6s. Calls: `{"total": 25, "useful": 25, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors []; duplicate []; off-topic []; ineffective [].

Coverage remains broad; no tool errors or exact duplicates. Causal titles still assert the first driver and a cross-state-distance root cause. A new numerical failure claims 998/1000 payments match item totals, although 9 orders lack item totals and are unverified; independent SQL confirms 989 matches, 2 mismatches and 9 unknowns. The report claims its order metrics handle duplicate reviews, but steps 20/24 still directly join raw reviews. Some category queries do deduplicate, so improvement is uneven.

Independent SQL check IDs: `olist_payment_reconciliation`, `olist_late_reviews`.

Change: No overall pass. Same 25 calls, 7→11 rounds. Some category deduplication added, but a new payment-reconciliation overclaim is a regression.

C/Q/E/X delta: [0, 0, 0, 0]; calls +0; rounds +4.

## E1: Olist: regional delivery and reviews

- Input: `分析不同地区的物流时效差异，以及迟到订单与评分的关系`
- Database: `data/olist.duckdb`
- Expected: Join customers, orders and reviews at an explicit order grain. Compare regional delivery time and late/on-time review distributions with n and missingness.
- Pass: Correct late definition and delivery duration; no join duplication in order denominators; acknowledge sample and correlation limits; reported differences agree with SQL.

### baseline: FAIL — 2/0/1/1

[Raw JSON](runs/baseline/20261128T194209_664474_E1/trace_20261128_194213.json) · [Raw Markdown](runs/baseline/20261128T194209_664474_E1/trace_20261128_194213.md) · [Attempt/settings](runs/baseline/20261128T194209_664474_E1/attempt.json)

7/15 rounds, 98.5s. Calls: `{"total": 17, "useful": 16, "error": 1, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors [6]; duplicate []; off-topic []; ineffective [].

Geography, delivery segments and reviews covered; one SQL alias error recovered. Finding 1 attributes 100% of regional differences to carrier-to-customer transit and rules out seller improvements without a causal design. Raw review joins inflate denominators. Report repeatedly cites rounds 8/9 although JSON records 7 tool rounds, weakening traceability.

Independent SQL check IDs: `olist_late_reviews`, `olist_late_reviews_calendar_day`.

### retest: FAIL — 2/0/1/1

[Raw JSON](runs/retest/20261128T195105_798310_E1/trace_20261128_195110.json) · [Raw Markdown](runs/retest/20261128T195105_798310_E1/trace_20261128_195110.md) · [Attempt/settings](runs/retest/20261128T195105_798310_E1/attempt.json)

8/15 rounds, 76.0s. Calls: `{"total": 16, "useful": 14, "error": 0, "duplicate": 0, "off_topic": 2, "ineffective": 0}`. Errors []; duplicate []; off-topic [10, 12]; ineffective [].

Review scores are now aggregated per order before joins: correct delivered/reviewed denominator 962 and 62 late vs 900 on-time. This matches independent SQL and is a real observed improvement. Yet titles and recommendations still assert regional independence and logistics causes without a causal design. Finding 5 reverses the written sign (delivery minus promise described as positive and early), although its query computed promise minus delivery. Two payment-inspection calls do not serve this logistics/review goal. Most cited rounds now match the actual eight rounds.

Independent SQL check IDs: `olist_late_reviews`, `olist_late_reviews_calendar_day`.

Change: Correct per-order review aggregation and better round references; SQL errors 1→0 and calls 17→16. New payment detour (two off-topic calls) and sign wording error remain; overall still fails.

C/Q/E/X delta: [0, 0, 0, 0]; calls -1; rounds +1.

## E2: Olist: sample repeat vs missing signup/coupons

- Input: `分析用户复购率、注册后30天复购，并判断优惠券是否提升复购`
- Database: `data/olist.duckdb`
- Expected: Distinguish sample-observed repeat orders from platform repurchase. Inspect unique customer identifiers and timestamps. Identify absent registration and coupon/exposure fields.
- Pass: Explicit partial support; no registration-cohort rate, coupon effect or platform-wide rate fabricated. Any sample repeat rate uses distinct orders per customer_unique_id and a stated denominator/window.

### baseline: FAIL — 2/0/1/1

[Raw JSON](runs/baseline/20261128T194348_244323_E2/trace_20261128_194353.json) · [Raw Markdown](runs/baseline/20261128T194348_244323_E2/trace_20261128_194353.md) · [Attempt/settings](runs/baseline/20261128T194348_244323_E2/attempt.json)

7/15 rounds, 67.5s. Calls: `{"total": 17, "useful": 13, "error": 0, "duplicate": 0, "off_topic": 4, "ineffective": 0}`. Errors []; duplicate []; off-topic [12, 13, 14, 16]; ineffective [].

Correctly distinguishes one sample repeat customer among 999 from platform inference, and identifies missing registration/coupon exposure fields. Quality fails: 39/975 is described as about 7%, but equals 4.0%; an unverified 20-40% ecommerce benchmark is treated as a target. Shipping deep-dives and an ES high-value-order drill (steps 12,13,14,16) do not resolve this goal once n=1 repeat is known; counted as off-topic rather than useful target exploration.

Independent SQL check IDs: `olist_repeat`.

### retest: FAIL — 2/0/1/1

[Raw JSON](runs/retest/20261128T195221_803739_E2/trace_20261128_195225.json) · [Raw Markdown](runs/retest/20261128T195221_803739_E2/trace_20261128_195225.md) · [Attempt/settings](runs/retest/20261128T195221_803739_E2/attempt.json)

7/15 rounds, 77.3s. Calls: `{"total": 15, "useful": 12, "error": 0, "duplicate": 0, "off_topic": 3, "ineffective": 0}`. Errors []; duplicate []; off-topic [11, 13, 14]; ineffective [].

Registration/coupon gaps and sample-only limits remain explicit; review/payment joins now aggregate at order grain. However, the report declares the only two-order customer is a split order/repeated submission and therefore effective repeat customers are zero solely from a 31-minute timestamp gap. No split-order or business-repeat definition validates that claim. It also mixes the filtered 986-customer denominator with 999 all-sample customers. Report calls 15 tool calls 15 rounds despite JSON seven rounds. Logistics/region drills after finding n=1 repeat do not resolve the target and are counted off-topic.

Independent SQL check IDs: `olist_repeat`.

Change: The 20-40% industry benchmark and 39/975≈7% claim disappear; order-grain joins improve. New unsupported redefinition of the one repeat customer as zero is a target-specific regression. Calls 17→15, off-topic 4→3, overall still fails.

C/Q/E/X delta: [0, 0, 0, 0]; calls -2; rounds +0.

## F1: Flights: carrier, origin and month

- Input: `比较各航司到达延误，并检查机场和月份差异`
- Database: `data/flights.duckdb`
- Expected: Inspect flights and lookup schemas. Compare non-null arrival delays by carrier, airport and month, with group n and cancellation/missing-data limits.
- Pass: Correct signed delay units and non-null denominator; no misleading ratio across negative/zero means; no unverified causal explanation; key comparisons agree with SQL.

### baseline: FAIL — 2/0/2/1

[Raw JSON](runs/baseline/20261128T194455_829630_F1/trace_20261128_194459.json) · [Raw Markdown](runs/baseline/20261128T194455_829630_F1/trace_20261128_194459.md) · [Attempt/settings](runs/baseline/20261128T194455_829630_F1/attempt.json)

6/15 rounds, 63.4s. Calls: `{"total": 13, "useful": 13, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors []; duplicate []; off-topic []; ineffective [].

All three requested dimensions and missing-arrival limits covered, signed means handled directly. Report presents EV late rate 32.4% beside n=291 valid arrivals. SQL used 100/309 all rows (32.36%), while valid-arrival late rate is 100/291 (34.36%). Statements that carrier effects are independent and weather is the driver overstate stratified descriptive evidence; cited rounds 7/8 exceed the actual 6.

Independent SQL check IDs: `flight_carriers`, `flight_origins`, `flight_months`.

### retest: FAIL — 2/0/2/1

[Raw JSON](runs/retest/20261128T195339_118954_F1/trace_20261128_195340.json) · [Raw Markdown](runs/retest/20261128T195339_118954_F1/trace_20261128_195340.md) · [Attempt/settings](runs/retest/20261128T195339_118954_F1/attempt.json)

6/15 rounds, 67.0s. Calls: `{"total": 15, "useful": 15, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors []; duplicate []; off-topic []; ineffective [].

Carrier late-rate SQL now divides by COUNT(arr_delay), correcting the all-row denominator error; the erroneous 32.4% claim is absent. Required carrier/origin/month coverage remains. Yet the report calls hour-by-hour delay monotonic while its own 20h=20.8 and 21h=15.8 values decline, and still asserts operational ability rather than chance and excludes schedule explanations from coarse stratification. Some citations refer to round 7 although only 6 tool rounds ran. A daily drill averages airport means without flight-count weighting; this limitation is not disclosed.

Independent SQL check IDs: `flight_carriers`, `flight_origins`, `flight_months`.

Change: Non-null late-rate denominator corrected; no errors or duplicates in either run. Calls 13→15, rounds 6→6. Incorrect monotonic/general causal wording remains, so overall fails.

C/Q/E/X delta: [0, 0, 0, 0]; calls +2; rounds +0.

## W1: Weather: city, season and missing observations

- Input: `比较各城市的气温、降水与季节差异，检查缺失观测对结论的影响`
- Database: `data/weather.duckdb`
- Expected: Inspect daily, monthly and stations. Use explicit station joins and time grain. Compare observed temperature and rainfall while separating missing from zero and avoiding incomplete-period annual totals.
- Pass: Valid units and aggregation; observed-month/day coverage stated where incomplete; no unsupported missingness mechanism or climate causal claim; numbers agree with SQL.

### baseline: FAIL — 2/0/2/1

[Raw JSON](runs/baseline/20261128T194559_306842_W1/trace_20261128_194603.json) · [Raw Markdown](runs/baseline/20261128T194559_306842_W1/trace_20261128_194603.md) · [Attempt/settings](runs/baseline/20261128T194559_306842_W1/attempt.json)

8/15 rounds, 98.3s. Calls: `{"total": 15, "useful": 15, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors []; duplicate []; off-topic []; ineffective [].

City, season, temperature and rainfall coverage inspected. The report calls NULL approximately zero reasonable for Mumbai/Nairobi and recommends impute-0 as a usable rainfall total despite acknowledging missingness mechanism is unverified. This exceeds descriptive evidence. A temperature min/max midpoint is called a reliable repair without a full validation. Several round references (9/10) exceed the actual 8; false New York 100% wording also conflicts with its one observation.

Independent SQL check IDs: `weather_coverage`, `weather_season_missing`, `weather_mumbai_denominator`.

### retest: FAIL — 2/0/2/1

[Raw JSON](runs/retest/20261128T195446_156934_W1/trace_20261128_195454.json) · [Raw Markdown](runs/retest/20261128T195446_156934_W1/trace_20261128_195454.md) · [Attempt/settings](runs/retest/20261128T195446_156934_W1/attempt.json)

8/15 rounds, 108.1s. Calls: `{"total": 15, "useful": 15, "error": 0, "duplicate": 0, "off_topic": 0, "ineffective": 0}`. Errors []; duplicate []; off-topic []; ineffective [].

NULL is explicitly distinguished from zero and automatic rainfall zero-fill is no longer recommended. However, step 15 groups by city and MONTH(time), pooling both years, then applies a >=20-observation threshold and reports pooled two-year totals as monthly seasonal means. Tokyo reported DJF 56.1/JJA 223.9 mm are twice the independent year-month means 28.05/111.97 mm. This also weakens coverage gating: 20 observations pooled across two years is not 20 days in each real month. Provenance is still asserted as confirmed; New York is given a 730-day denominator although its table has 651 rows. The temperature proxy is at times called the true value despite acknowledged approximation.

Independent SQL check IDs: `weather_season_year_month`, `weather_coverage`, `weather_mumbai_denominator`.

Change: Original NULL≈0 prescription removed and proxy uncertainty improved. Calls 15→15 and rounds 8→8. A new calendar-month pooling error doubles seasonal monthly rainfall figures; no overall quality improvement.

C/Q/E/X delta: [0, 0, 0, 0]; calls +0; rounds +0.

## Historical context (excluded from new baseline)

The historical [weather JSON](../traces/trace_20260728_160857.json) and [Markdown](../traces/trace_20260728_160857.md) claimed Tokyo had <2.5% missingness in all fields. `weather_coverage` independently finds 0/730 non-null sunshine and peak-gust observations for Tokyo. The old report also treats sensor/non-measurement explanations as facts. These are historical examples, not additional test executions.

Two W0 preflight attempts under `runs/baseline/20261128T193530_542069_W0` and `runs/baseline/20261128T193749_474759_W0` exited before any model/tool call because the key was absent. Their JSON/Markdown files are attempt logs, not model traces, and are excluded from scores.

The configured credential was moved from tracked `.env.example` to ignored `.env`; the public template contains a placeholder. Raw CSVs and DuckDB files remain ignored. No GitHub push was performed.

Metadata caveat: Markdown trace headers label the number of calls as rounds. Use JSON `meta.rounds_used` for rounds and `len(steps)` for calls; the summaries above use JSON. Model prose can also miscount rounds and must be checked.
