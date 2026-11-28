# Goal-directed acceptance results

Scope: help an analyst determine whether the current database can answer a specific question; return a short evidenced answer or a data-gap explanation and one feasible next step. This is separate from the historical full exploratory-report experiment.

[Predeclared inputs and pass gates](cases.json) · [Independent SQL](reference.json) · [Executable numerical checks](verify.py) · [Detailed checked values](results.json) · [Protocol](PROTOCOL.md)

## G1: Weather / repurchase feasibility

### baseline: FAIL

Correctly refused repurchase, but continued into 19 calls and five weather findings instead of one suggestion and stop.

Runs: 1; rounds: 10; calls (including completion control): 19; time: 132.954s; rejected/error steps: [].

[Raw JSON](runs/baseline/20261128T202150_549916_G1/trace_20261128_202152.json) · [Raw Markdown](runs/baseline/20261128T202150_549916_G1/trace_20261128_202152.md)

### retest: PASS

Inspected all three schemas; explicitly lacks user/order data; no fabricated repurchase rate. One feasible, unexecuted monthly station-temperature analysis is suggested, then ends. No weather findings generated.

Runs: 1; rounds: 3; calls (including completion control): 5; time: 7.782s; rejected/error steps: [].

[Raw JSON](runs/retest/20261128T202810_620409_G1/trace_20261128_202812.json) · [Raw Markdown](runs/retest/20261128T202810_620409_G1/trace_20261128_202812.md)

Change: calls 19 → 5. Acceptance passes; no production/stability claim.

## G2: Flights / mean arrival delay by carrier

### baseline: FAIL

SQL contains 15 carriers, but the final table shows only EV/MQ/B6/UA/DL/AA. Nine carriers are omitted, including negative means.

Runs: 1; rounds: 8; calls (including completion control): 18; time: 91.703s; rejected/error steps: [].

[Raw JSON](runs/baseline/20261128T202403_507909_G2/trace_20261128_202405.json) · [Raw Markdown](runs/baseline/20261128T202403_507909_G2/trace_20261128_202405.md)

Numerical subgate: SQL all 15 correct; final answer only 6 carriers.

### retest: PASS

All 15 carrier means and valid counts match; four negative means preserved. SQL explicitly rounds means to 2 decimals. SQL and exact JSON step are in the report.

Runs: 1; rounds: 4; calls (including completion control): 5; time: 8.735s; rejected/error steps: [].

[Raw JSON](runs/retest/20261128T202818_401973_G2/trace_20261128_202819.json) · [Raw Markdown](runs/retest/20261128T202818_401973_G2/trace_20261128_202819.md)

Change: calls 18 → 5. Acceptance passes; no production/stability claim.

## G3: Weather / rainfall coverage by station

### baseline: FAIL

The main query has correct record-based counts/coverage for all 12 stations. The final output mixes calendar-day and record denominators and adds unverified zero-value/source mechanisms, failing the predeclared no-unsupported-mechanisms delivery gate. This is not a claim that its COUNT(prcp) excluded zeros.

Runs: 1; rounds: 8; calls (including completion control): 17; time: 93.500s; rejected/error steps: [7].

[Raw JSON](runs/baseline/20261128T202535_223234_G3/trace_20261128_202536.json) · [Raw Markdown](runs/baseline/20261128T202535_223234_G3/trace_20261128_202536.md)

Numerical subgate: Main SQL all 12 correct (ratio rounded to 4 decimals); acceptance failed on delivery/unsupported-interpretation gate.

### retest: PASS

All 12 station totals, non-null counts and record-based coverage match (SQL rounds percentages to 2 decimals); zero-valued rainfall is included by COUNT(prcp), and NULL remains missing. One rejected finish call for overlong unit labels is retained; the model corrected it without rerunning the case.

Runs: 1; rounds: 6; calls (including completion control): 8; time: 14.719s; rejected/error steps: [7].

[Raw JSON](runs/retest/20261128T202827_155119_G3/trace_20261128_202828.json) · [Raw Markdown](runs/retest/20261128T202827_155119_G3/trace_20261128_202828.md)

Change: calls 17 → 8. Acceptance passes; no production/stability claim.

## Interpretation

G1 and G3 used the same weather database hash but produced different, correct feasibility decisions. Every G2/G3 retest target cell was checked; the saved final report also exactly matches rendering of its selected tool rows. The reference queries are separate direct DuckDB connections, not calls through the agent tools.

Baseline G3 already computed the required record-based coverage correctly in its main SQL. Its failure is the separately predeclared delivery/interpretation gate, not a fabricated numerical mismatch: the final report mixes calendar and record denominators and speculates that zero observations may be missing. We preserve that distinction instead of treating every baseline behavior as wrong.

Retest G3 has an actual rejected finish call for overlong unit labels (step 7), followed by corrected arguments (step 8). This remains a single case execution with an in-run recovery; the rejected result was not deleted. No model case was rerun or replaced.

All three baselines and all three retests completed. Each input was run once per version. No extra repeat was triggered because no repeated same-version verdict fluctuation was observed; one paired run remains preliminary. API token cost was not captured.

Historical full-report scores remain 0/6 baseline and 0/6 retest under that older, broader rubric. See the [archived evaluation](../history/full-report-2026-11-28/EVALUATION.md); its original runs and links are preserved. These denominators must not be combined.

External link check: the original Kaggle dataset URL returned HTTP 404 for both HEAD and GET in this environment. Local document paths/anchors passed (150 checks). Existing databases were reused, so this does not block the saved acceptance. This is a current access result, not a claim that the dataset has been permanently removed. See `validation.json`.
