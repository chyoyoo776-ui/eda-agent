**English** | [简体中文](README.zh-CN.md)

# EDA Agent

Help analysts decide whether a database can answer a specific question. Supported goals return query-backed results; unsupported goals explain the missing data, suggest one feasible next step, and stop.

**All 3 predefined goal-directed acceptance cases passed retesting.** Each case ran once per version: baseline 0/3, retest 3/3. This is preliminary, bounded feature acceptance—not validation of unrestricted exploratory reports.

[Evaluation](EVALUATION.md) · [Predeclared cases](evaluation/goal_acceptance/cases.json) · [SQL checks](evaluation/goal_acceptance/reference.json) · [Detailed verdicts](evaluation/goal_acceptance/REPORT.md)

## Verified examples

**Unsupported: asking a weather database for user repurchase rate.** The agent lists the tables and inspects `daily`, `monthly`, and `stations`. It identifies missing user/customer and order/transaction entities, refuses to calculate repurchase, suggests one analysis supported by the inspected weather fields, then ends. It does not execute the alternative or fill the report with weather findings.

[Actual schema checks and short response](evaluation/goal_acceptance/runs/retest/20261128T202810_620409_G1/trace_20261128_202812.md) · [Raw JSON](evaluation/goal_acceptance/runs/retest/20261128T202810_620409_G1/trace_20261128_202812.json)

**Supported: comparing arrival delay by airline.** All 15 carriers are reported, including negative means for early arrivals. Counts exclude missing arrival delays; displayed means are rounded to two decimals. Verified excerpt:

| Carrier | Mean arrival delay (minutes) | Valid flights |
|---|---:|---:|
| EV | 17.64 | 291 |
| DL | -0.36 | 288 |

Independent verification query:

```sql
SELECT carrier,
       COUNT(arr_delay) AS valid_flights,
       AVG(arr_delay) AS mean_delay_minutes
FROM flights
GROUP BY carrier
ORDER BY carrier;
```

[Executed agent SQL and all 15 results](evaluation/goal_acceptance/runs/retest/20261128T202818_401973_G2/trace_20261128_202819.md#step-4) · [Raw JSON](evaluation/goal_acceptance/runs/retest/20261128T202818_401973_G2/trace_20261128_202819.json) · [Independent checked values](evaluation/goal_acceptance/results.json)

The third case uses the same weather database to report rainfall observation coverage for all 12 stations. Non-null rainfall, including zero, counts as observed; NULL is missing. [Verified coverage results](evaluation/goal_acceptance/runs/retest/20261128T202827_155119_G3/trace_20261128_202828.md).

## Run locally

Tested with Python 3.12. Published acceptance reuses local DuckDB files; credentials and raw data are not bundled.

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Fill DEEPSEEK_API_KEY in ignored .env, never in .env.example.

$env:EDA_DB_PATH = (Resolve-Path data/flights.duckdb).Path
python main.py --goal "按航司比较到达延误"

$env:EDA_DB_PATH = (Resolve-Path data/weather.duckdb).Path
python main.py --goal "分析用户复购率"
```

Defaults: `deepseek-v4-flash`, temperature 0.1, maximum 15 rounds. Data preparation scripts: [flights](data/prepare_flights.py), [weather](data/prepare_weather.py), [Olist](data/prepare_data.py). The original Olist download URL returned HTTP 404 in this environment; no verified replacement is claimed. Existing databases reproduce the published checks; synthetic data is only a separate demonstration. See [reproduction and download limitations](evaluation/goal_acceptance/PROTOCOL.md).

## Evidence and implementation

The model inspects schemas and selects SQL. A structured completion step references successful, untruncated query results; [goal.py](goal.py) renders returned values directly, with SQL, step anchors and JSON locations. The model still chooses SQL semantics, units, feasibility and unexecuted next-step suggestions: faithful rendering does not establish general correctness.

No goal (`python main.py`) retains the original free-exploration entry. Its broader [historical evaluation](evaluation/history/full-report-2026-11-28/EVALUATION.md) is preserved separately from this acceptance.

Offline checks, without new model calls:

```powershell
python -m unittest discover -s tests -v
python evaluation/goal_acceptance/reference.py
python evaluation/goal_acceptance/verify.py
```

[Recorded runtime/source snapshots](evaluation/goal_acceptance/runs/retest/runtime.json) · [Acceptance protocol](evaluation/goal_acceptance/PROTOCOL.md) · [中文说明](README.zh-CN.md)
