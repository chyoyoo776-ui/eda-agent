# Goal acceptance protocol and reproduction

The timestamped `cases.json` is the contract saved before any of these six model runs. `runs/baseline` records the exact current source after the preceding prompt-only experiment, not a recycled historical trace. Baseline finished all three cases before the goal flow was installed. `runs/retest` uses the identical inputs, databases and settings.

## Reproduce

```powershell
python -m pip install -r requirements.txt
# Configure DEEPSEEK_API_KEY in ignored .env; keep raw databases local.
python -m unittest discover -s tests -v
python evaluation/goal_acceptance/reference.py
python evaluation/goal_acceptance/verify.py
# Run the current code under a fresh evidence version:
python evaluation/goal_acceptance/run.py --version review
```

The runner starts `main.py --goal <input>` in a fresh process, explicitly sets the absolute EDA_DB_PATH, and pins the contract's model/temperature/round cap. It saves database/source SHA-256, runtime versions, attempts and original JSON/Markdown. To reproduce an old source, copy its archived source files into a separate working copy with the same local databases. The baseline manifest intentionally has null hashes for goal.py and goal_prompt.md, which did not yet exist; do not copy later versions into a historical baseline.

Changing source or case contract requires a new version name; existing runs cannot be overwritten. Missing credentials/database or runtime problems must remain pending/error attempts rather than scored passes. The runner has a 30-minute process timeout; a timeout is incomplete. All six current cases completed; no missing credentials or downloads remain. The local shell lacked a Python command, so execution used bundled Python 3.12.14 plus the existing chat-local work/runtime packages via PYTHONPATH, not a global install. Exact package versions are in each runtime.json.

## Verify and interpret

`reference.py` opens the original databases read-only in independent DuckDB connections. Carrier means use AVG(arr_delay) and valid counts use COUNT(arr_delay); NULL is excluded automatically and negative means retained. Rainfall coverage is COUNT(prcp)/COUNT(*) by station, including zeros. Separate zero counts make that convention auditable. `verify.py` compares all required group values and verifies that retest Markdown equals direct rendering of selected tool rows. Mean/percentage tolerance follows the actual SQL ROUND precision: one decimal for baseline carrier mean, two decimals for retest means/percentages, and four ratio decimals for baseline station coverage.

Final-report scope, unsupported entity judgment and alternative feasibility are manually reviewed. Baseline G3's numerical subgate passed in the main SQL, but its narrative fails the predeclared no-unverified-mechanisms/consistent-delivery gate; it is not marked as a numerical mismatch. All actual failures remain in raw traces. Retest G3 recovered from one rejected finish argument inside its single run.

Calls include finish_goal and rejected completion attempts. Baseline rounds count tool turns; goal mode caps model decision turns (including rejected text-only turns). Both use the same configured maximum of 15; counts are diagnostic, not a controlled latency benchmark. No token-cost measurement, seed or provider backend revision was captured. One run per version per case is preliminary; observed improvement does not establish a stable success rate.

Free exploration is preserved by routing empty goals to the original agent loop; its effective prompt hash is checked against the pre-change snapshot. Unit tests also exercise that route, early termination, negative/zero rendering and invalid/truncated evidence. This is an offline regression smoke check, not a new live open-exploration evaluation.

The old 6-case full-report experiment stays under evaluation/runs, with its report archived under evaluation/history/full-report-2026-11-28. It uses a broader rubric and remains 0/6 for both versions. Do not pool those scores with this three-case acceptance. Public review exports omit .env, raw CSV/DuckDB and .git. Repository publication follows explicit user authorization; it reuses these recorded model runs.

External link check: the original Kaggle dataset URL returned HTTP 404 for both HEAD and GET in this environment. Local document paths/anchors passed (150 checks). Existing databases were reused, so this does not block the saved acceptance. This is a current access result, not a claim that the dataset has been permanently removed. See `validation.json`.
