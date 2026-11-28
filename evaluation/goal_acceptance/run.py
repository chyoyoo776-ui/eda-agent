"""Run predeclared cases through the real CLI; never synthesize model results."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import hashlib
from importlib.metadata import version as package_version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import config  # noqa: E402

CONTRACT = json.loads((ROOT / "evaluation/goal_acceptance/cases.json").read_text(encoding="utf-8"))
SOURCES = ["agent.py", "config.py", "main.py", "tools.py", "trace.py", "prompts/system_prompt.md", "goal.py", "prompts/goal_prompt.md"]


def sha(path):
    if not Path(path).exists():
        return None
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_case(case, folder, snapshot):
    start = datetime.now(timezone(timedelta(hours=8)))
    output = folder / (start.strftime("%Y%m%dT%H%M%S_%f") + "_" + case["id"])
    output.mkdir(parents=True)
    db = ROOT / "data" / case["database"]
    command = [sys.executable, "main.py", "--goal", case["goal"]]
    settings = CONTRACT["settings"]
    env = dict(os.environ, EDA_DB_PATH=str(db), DEEPSEEK_MODEL=settings["model"],
               EDA_TEMPERATURE=str(settings["temperature"]),
               EDA_MAX_ROUNDS=str(settings["max_rounds"]), PYTHONIOENCODING="utf-8")
    before = set((ROOT / "traces").glob("trace_*.json"))
    # No key is ever put in an argument, file or log.
    record = {"case_id": case["id"], "goal": case["goal"], "database": case["database"],
              "database_sha256": sha(db) if db.exists() else None,
              "started_at": start.isoformat(), "settings": settings,
              "source_sha256": snapshot, "command": ["python", *command[1:]],
              "key_present": bool(config.API_KEY), "status": "pending",
              "scores": None, "trace_files": []}
    tick = time.monotonic()
    try:
        completed = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
                                   encoding="utf-8", errors="replace", timeout=1800)
        record["exit_code"] = completed.returncode
        record["status"] = "completed_unreviewed" if completed.returncode == 0 else "runtime_error"
        # Missing-key CLI exit is itself an actual attempted execution.
        if not config.API_KEY:
            record["status"] = "blocked_missing_credentials"
        elif not db.exists():
            record["status"] = "blocked_missing_database"
        # Save no arbitrary exception body: SDK errors may contain request details.
        if completed.returncode:
            record["failure_summary"] = ("DEEPSEEK_API_KEY is missing; the CLI exited before any model or tool call."
                                          if not config.API_KEY else "CLI failed; inspect privately and fix before rerunning.")
        else:
            for trace in sorted(set((ROOT / "traces").glob("trace_*.json")) - before):
                for source in (trace, trace.with_suffix(".md")):
                    if source.exists():
                        shutil.copy2(source, output / source.name)
                        record["trace_files"].append(source.name)
            if len(record["trace_files"]) != 2:
                record["status"] = "incomplete_missing_trace"
    except subprocess.TimeoutExpired:
        record["status"] = "incomplete_timeout"
        record["failure_summary"] = "Case exceeded 1800 seconds; child was terminated; no result scored."
    record["duration_seconds"] = round(time.monotonic() - tick, 3)
    record["ended_at"] = datetime.now(timezone(timedelta(hours=8))).isoformat()
    write_json(output / "attempt.json", record)
    (output / "attempt.md").write_text(
        f"# {case['id']} — {record['status']}\n\n"
        f"- Input: `{case['goal'] or '(free exploration)'}`\n"
        f"- Database: `{case['database']}` (SHA-256 in JSON)\n"
        f"- Settings: `{json.dumps(settings)}`\n"
        f"- Start: {record['started_at']}\n"
        f"- Duration: {record['duration_seconds']} s\n"
        f"- Raw traces: {', '.join(record['trace_files']) or 'none; no completed model run'}\n\n"
        f"{record.get('failure_summary', 'Completed; semantic review pending.')}\n\n"
        "This attempt record is not a model trace. Unexecuted cases are pending, with null scores.\n",
        encoding="utf-8")
    print(f"{case['id']}: {record['status']} -> {output.relative_to(ROOT)}", flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="e.g. baseline or retest")
    parser.add_argument("--only", nargs="+", choices=[c["id"] for c in CONTRACT["cases"]])
    args = parser.parse_args()
    if not args.version.replace("-", "").replace("_", "").isalnum():
        parser.error("version must contain letters/digits/hyphens/underscores only")
    folder = ROOT / "evaluation/goal_acceptance/runs" / args.version
    folder.mkdir(parents=True, exist_ok=True)
    snapshot = {p: sha(ROOT / p) for p in SOURCES}
    snapshot["evaluation/goal_acceptance/cases.json"] = sha(ROOT / "evaluation/goal_acceptance/cases.json")
    manifest = folder / "source_manifest.json"
    if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8")) != snapshot:
        parser.error("source/contract changed: choose a new version; existing evidence is immutable")
    write_json(manifest, snapshot)
    for relative in SOURCES + ["evaluation/goal_acceptance/cases.json"]:
        target = folder / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() and (ROOT / relative).exists():
            shutil.copy2(ROOT / relative, target)
    versions = {p: package_version(p) for p in ("openai", "duckdb", "pandas", "numpy", "python-dotenv")}
    write_json(folder / "runtime.json", {"python": sys.version, "packages": versions,
                                        "settings": CONTRACT["settings"], "timezone": "Asia/Shanghai"})
    selected = [c for c in CONTRACT["cases"] if not args.only or c["id"] in args.only]
    for case in selected:
        record = run_case(case, folder, snapshot)
        if record["status"] == "blocked_missing_credentials":
            # Same missing prerequisite blocks all cases; avoid five redundant subprocesses.
            break


if __name__ == "__main__":
    main()
