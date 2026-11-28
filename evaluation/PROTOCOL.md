# Portfolio evaluation protocol

Declared before new model execution on 2026-11-28 (Asia/Shanghai). The six inputs, expected behavior and pass gates are in [cases.json](cases.json). The four requested PRD dimensions are operationalized there; no separate PRD file was supplied or found in this checkout.

1. Keep existing files, changes and databases. Record Git HEAD/status, database SHA-256, table counts, schema, dependency versions, effective model/temperature/round cap, and prompt/code hashes. Do not store keys, environment dumps or authenticated endpoint URLs.
2. Run W0 first using `EDA_DB_PATH=data/weather.duckdb` and `python main.py --goal "分析用户复购率"`. Then run E0, E1, E2, F1, W1 once each with the current prompt. Preserve JSON and Markdown traces separately from historical evidence.
3. Review all four dimensions (0/1/2), annotate error, exact duplicate and off-topic calls, and independently query key numbers. Exact duplicates are an automatic candidate list; a reviewer decides whether revalidation is justified. Only successful, relevant calls count as useful. A blocked case has null scores, not a failure or pass.
4. Select one observed failure. Prefer report/SQL mismatch or hypothesis-as-fact. Make a small change, snapshot it, and rerun identical goals, databases, effective settings and cap. Label all unexecuted retests pending. Repeat a key result only if a clear fluctuation warrants another run. Do not claim a model improvement from offline checks.
5. Keep new run attempts, raw completed JSON/Markdown, reviewer decisions and independent SQL evidence. Historical runs are context, never new baseline observations. Publish only reviewed aggregate traces; credentials, raw databases and private data stay ignored.

## Reproduction

From the project root after installing the existing requirements and configuring `.env`:

```powershell
python evaluation/audit.py
python evaluation/check_traces.py
# Evaluate the current source without overwriting archived evidence:
python evaluation/run.py --version review --only W0
python evaluation/run.py --version review --only E0 E1 E2 F1 W1
```

The runner invokes `main.py` in a fresh process per case, explicitly sets the selected absolute database path, pins model/temperature/round cap to the contract, and uses the unmodified CLI. It archives the actual prompt/code and complete raw traces under a unique run directory. Missing credentials and runtime failures generate attempt records with no fabricated model report. Failed API requests are recorded by error class/status only, without response bodies. The CLI retains the normal SDK retry behavior. The runner has a 30-minute case timeout to avoid an indefinite stalled process; a timeout is incomplete and is never scored.

Do not rerun `--version baseline` after changing the prompt: the prompt SHA must match the archived baseline. A deliberate new experiment needs a new version name. The runner does not score semantics automatically: `results.json` records human-style review and SQL checks separately.

## Archived experiment and local runtime

The archived experiment used `--version baseline`, then changed only the system prompt, then used `--version retest`. To reproduce an archived source version, copy its `runs/<version>/source/` files into a separate working copy and run the contract there under a new version name, using the same local databases. Do not overwrite the current project or archived evidence. Source snapshots include the six agent files and the case contract; the runner/audit utilities live in this directory. Reinstall the package versions in `runs/<version>/runtime.json` if exact runtime matching is required. A provider model alias may change behind the same identifier; no seed or backend revision was captured.

The local shell had no `python` command. Runs used the app's bundled Python 3.12.14 with missing runtime packages installed in this chat's `work/runtime` via `PYTHONPATH`, leaving `requirements.txt` unchanged. Standard commands above assume an available Python interpreter with the project dependencies installed. No database rebuild, data download or login was needed. API calls completed after local key configuration. Secrets and absolute interpreter/dependency paths are not needed in public artifacts.

The final review uses twelve independent aggregate SQL queries. The additional checks added after baseline (e.g. payment reconciliation and year-month rainfall) diagnose observed failures; they do not change the predeclared inputs, pass gates or source settings. Each model version was run once per case. No extra repeat was triggered because the strict overall result remained failed for each pair; local improvements and regressions are reported without a stability claim.
