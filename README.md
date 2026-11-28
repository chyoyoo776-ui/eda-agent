**English** | [简体中文](README.zh-CN.md)

# EDA Agent

EDA Agent helps data analysts get oriented in an unfamiliar database and decide what to investigate next.

- **Free exploration (`python main.py`).** The agent inspects tables and looks for candidate findings and follow-up questions. Its trace records the queries and results behind the suggestions.
- **Goal-directed analysis (`python main.py --goal ...`).** The agent checks whether the database can answer a specific question. Supported goals return results with SQL evidence. Unsupported goals explain what data is missing, suggest one feasible next step, and stop.

**All 3 predefined goal-directed acceptance cases passed retesting.** Each case ran once per version: baseline 0/3, retest 3/3. This is preliminary, bounded feature acceptance—not validation of unrestricted exploratory reports.

[Product design](docs/PRODUCT.md) · [Evaluation](EVALUATION.md) · [Predeclared cases](evaluation/goal_acceptance/cases.json) · [SQL checks](evaluation/goal_acceptance/reference.json) · [Detailed verdicts](evaluation/goal_acceptance/REPORT.md)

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

Use Python 3.12 and PowerShell from the repository root. Start with the flight demo, which builds a local DuckDB file from the installed `nycflights13` package.

```powershell
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `DEEPSEEK_API_KEY` in your local `.env` before calling the model.

```powershell
if (-not (Test-Path data/flights.duckdb)) { python data/prepare_flights.py }
$env:EDA_DB_PATH = (Resolve-Path data/flights.duckdb).Path
python main.py --goal "按航司比较到达延误"
```

For the weather demo, prepare `data/weather.duckdb` using the [data preparation script](data/prepare_weather.py), or use an existing copy.

```powershell
$env:EDA_DB_PATH = (Resolve-Path data/weather.duckdb).Path
python main.py --goal "分析用户复购率"
```

Defaults: `deepseek-v4-flash`, temperature 0.1, maximum 15 rounds. Data preparation scripts: [flights](data/prepare_flights.py), [weather](data/prepare_weather.py), [Olist](data/prepare_data.py). The original Olist download URL returned HTTP 404 in this environment; no verified replacement is claimed. Existing databases reproduce the published checks; synthetic data is only a separate demonstration. See [reproduction and download limitations](evaluation/goal_acceptance/PROTOCOL.md).

## Evidence and implementation

The model inspects schemas and selects SQL. A structured completion step references successful, untruncated query results; [goal.py](goal.py) renders returned values directly, with SQL, step anchors and JSON locations. The model still chooses SQL semantics, units, feasibility and unexecuted next-step suggestions: faithful rendering does not establish general correctness.

Use `python main.py` with a prepared database to try free exploration. See the [original design and usage notes (Chinese)](evaluation/history/full-report-2026-11-28/README.md) and the separate [historical evaluation](evaluation/history/full-report-2026-11-28/EVALUATION.md).

Offline checks, without new model calls:

```powershell
python -m unittest discover -s tests -v
python evaluation/goal_acceptance/reference.py
python evaluation/goal_acceptance/verify.py
```

[Recorded runtime/source snapshots](evaluation/goal_acceptance/runs/retest/runtime.json) · [Acceptance protocol](evaluation/goal_acceptance/PROTOCOL.md) · [中文说明](README.zh-CN.md)
