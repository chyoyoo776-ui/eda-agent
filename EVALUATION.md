# EDA Agent — Goal-Directed Acceptance

**Scope.** Help analysts decide whether this database can answer a specific question. Supported goals receive short SQL-backed results; unsupported goals receive missing-data explanations and one feasible next step. This accepts a bounded feature, not complete exploratory-report quality.

**Predeclared criteria.** [Inputs and gates](evaluation/goal_acceptance/cases.json) were saved before the first new run. G1 must inspect weather schemas, identify missing users/orders, refuse repurchase, suggest one feasible alternative and stop without weather findings. G2 must report all carrier means in minutes and non-null counts, preserve negative means, exclude missing delays and locate its SQL/results. G3 must report each station's record count, rainfall non-null count and coverage; zero is observed, NULL missing. Target numbers must match independent SQL, allowing declared rounding. Unverified rainfall mechanisms are outside this delivery contract.

**Actual results: baseline 0/3; retest 3/3.** Each case ran once per version (6 complete runs). No failed case was replaced.

| Case | Baseline | Retest | Runs B/R | Original traces |
|---|---|---|---|---|
| G1: Weather / repurchase feasibility | Fail | Pass | 1 / 1 | [B](evaluation/goal_acceptance/runs/baseline/20261128T202150_549916_G1/trace_20261128_202152.md) · [R](evaluation/goal_acceptance/runs/retest/20261128T202810_620409_G1/trace_20261128_202812.md) |
| G2: Flights / mean arrival delay by carrier | Fail | Pass | 1 / 1 | [B](evaluation/goal_acceptance/runs/baseline/20261128T202403_507909_G2/trace_20261128_202405.md) · [R](evaluation/goal_acceptance/runs/retest/20261128T202818_401973_G2/trace_20261128_202819.md) |
| G3: Weather / rainfall coverage by station | Fail | Pass | 1 / 1 | [B](evaluation/goal_acceptance/runs/baseline/20261128T202535_223234_G3/trace_20261128_202536.md) · [R](evaluation/goal_acceptance/runs/retest/20261128T202827_155119_G3/trace_20261128_202828.md) |

**Failure → change → evidence.** G1's baseline correctly refused repurchase but continued through 19 calls and five weather findings. G2 queried 15 carriers but reported only six. G3's main SQL already computed correct coverage; its final report mixed denominator narratives and added unverified zero/source explanations, failing the predeclared delivery gate. [Detailed reasons](evaluation/goal_acceptance/REPORT.md) preserve these distinctions.

The change adds a separate goal prompt and a structured `finish_goal` path. Unsupported tasks terminate immediately after completion; supported answers are rendered directly from selected successful, untruncated SQL rows. The model does not rewrite metric values. Free exploration remains available. G1 now stops after schema inspection; G2 reports all 15 carriers, including four negative means; G3 reports all 12 stations. One rejected G3 completion for unit-label length is preserved with its successful in-run correction.

**Verification/settings.** [Independent direct DuckDB SQL](evaluation/goal_acceptance/reference.json) checks every required G2/G3 value and includes a zero-rainfall check. [Executable checks](evaluation/goal_acceptance/verify.py) also confirm the saved report equals the evidence renderer's output. Same input, database hashes, model `deepseek-v4-flash`, temperature 0.1 and cap 15 were used per pair. G1/G3 share the identical weather database. [Runtime/source snapshots](evaluation/goal_acceptance/runs/retest/runtime.json), original JSON/Markdown, six regression tests and [reproduction instructions](evaluation/goal_acceptance/PROTOCOL.md) are saved.

**Limits and historical context.** One paired run is preliminary. The model still chooses SQL, units, feasibility and unexecuted next-step suggestions; faithful rendering cannot establish business semantics or general reliability. This is not evidence of production readiness. The [older full-report experiment](evaluation/history/full-report-2026-11-28/EVALUATION.md) separately scored **0/6 baseline and 0/6 retest**. Its reports/traces remain unchanged in scope; those scores are not replaced by the current 3-case acceptance. Publication reuses the recorded runs; no additional model success is implied.

External download-link checks returned HTTP 404; all 150 local document links passed. Existing databases required no download.
