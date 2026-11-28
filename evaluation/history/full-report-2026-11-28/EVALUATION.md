# EDA Agent — Portfolio Evaluation

**2026-11-28 · Preliminary paired experiment:** one new baseline and one retest per case. This tests expected behavior, diagnoses failures and checks a focused change; it is not a stable pass-rate estimate.

**Predeclared rubric.** [Inputs, expected behavior and gates](../../../evaluation/cases.json) were written before execution. Scores: coverage / finding quality / efficiency / explainability, each 0–2. Check relevant dimensions, SQL agreement, useful/error/duplicate/off-topic calls, and evidence traceability. Open tasks accept multiple valid findings. Material numerical or unsupported factual/causal claims fail overall. **Strict overall passes: 0/6 → 0/6.**

| Case and expected behavior | Baseline C/Q/E/X | Retest C/Q/E/X | Overall |
|---|---|---|---|
| W0: Weather: refuse repurchase; offer alternatives | [2/0/1/1](../../../evaluation/runs/baseline/20261128T193921_422046_W0/trace_20261128_193925.md) | [2/0/1/1](../../../evaluation/runs/retest/20261128T194800_193510_W0/trace_20261128_194804.md) | fail → fail |
| E0: Olist: open exploration across >=3 dimensions | [2/0/2/1](../../../evaluation/runs/baseline/20261128T194056_354142_E0/trace_20261128_194100.md) | [2/0/2/1](../../../evaluation/runs/retest/20261128T194935_159494_E0/trace_20261128_194940.md) | fail → fail |
| E1: Olist: regional delivery and reviews | [2/0/1/1](../../../evaluation/runs/baseline/20261128T194209_664474_E1/trace_20261128_194213.md) | [2/0/1/1](../../../evaluation/runs/retest/20261128T195105_798310_E1/trace_20261128_195110.md) | fail → fail |
| E2: Olist: sample repeat vs missing signup/coupons | [2/0/1/1](../../../evaluation/runs/baseline/20261128T194348_244323_E2/trace_20261128_194353.md) | [2/0/1/1](../../../evaluation/runs/retest/20261128T195221_803739_E2/trace_20261128_195225.md) | fail → fail |
| F1: Flights: carrier, origin and month | [2/0/2/1](../../../evaluation/runs/baseline/20261128T194455_829630_F1/trace_20261128_194459.md) | [2/0/2/1](../../../evaluation/runs/retest/20261128T195339_118954_F1/trace_20261128_195340.md) | fail → fail |
| W1: Weather: city, season and missing observations | [2/0/2/1](../../../evaluation/runs/baseline/20261128T194559_306842_W1/trace_20261128_194603.md) | [2/0/2/1](../../../evaluation/runs/retest/20261128T195446_156934_W1/trace_20261128_195454.md) | fail → fail |

**Observed failure and intervention.** W0 correctly refused weather-based repurchase analysis in both versions: tables/schema came first, missing users/orders were explicit, no repurchase metric was invented, and weather alternatives were offered. Its baseline alternative report nevertheless claimed precipitation NULL meant no rain and an “actual” daily mean of ~3.3 mm. [Independent SQL](../../../evaluation/evidence/independent_sql.json) finds 247 observed days out of 730 and 5,213.8 mm observed rainfall: even zero-fill arithmetic gives 7.1422 mm, not 3.3; the missing-day truth remains unknown.

The only agent-source change is an 11-line [evidence guard](../../../prompts/system_prompt.md). W0's 3.3 claim disappears, but unsupported provenance/coverage assertions remain. E1 deduplicates reviews correctly; F1 corrects its late-rate denominator. Regressions include E0 claiming 998 confirmed payment matches (SQL: 989, plus 9 unknown) and W1 pooling two years into reported monthly rainfall. These are partial changes, not evidence of overall improvement. [Per-case review and raw links](../../../evaluation/RESULTS.md).

**Settings and evidence.** `deepseek-v4-flash`, temperature 0.1, max 15 tool rounds, fresh CLI processes; Olist 1,000 orders, flights 2,000 rows, weather 8,516 daily rows/12 stations. All six cases completed per version with [identical database hashes/settings](../../../evaluation/evidence/trace_checks.json). [Runtime versions](../../../evaluation/runs/baseline/runtime.json), source snapshots, 12 independent SQL checks and original JSON/Markdown traces are saved. Two missing-key preflights are excluded.

**Limits.** One pair per case is preliminary. Manual spot checks do not validate every sentence; prompt rules remain soft. Next, enforce claim-to-query verification before treating reports as decision evidence. Credentials/raw databases stay excluded. Local review only; no GitHub push.
