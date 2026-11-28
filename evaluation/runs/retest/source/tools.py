"""6 个数据工具 + 它们的 DeepSeek function-calling schema。

每个工具都返回一个 dict（会被 json.dumps 后塞回 messages 给模型）。
所有工具对错误做兜底：出错也返回 {"error": "..."}，绝不抛异常打断主循环——
让模型看到错误信息、自己纠正（比如猜错了字段名）。
"""
from __future__ import annotations

import json
from typing import Any

import duckdb
import pandas as pd

from config import DB_PATH, MAX_CELL_CHARS, MAX_SQL_ROWS

_con: duckdb.DuckDBPyConnection | None = None


def _connect() -> duckdb.DuckDBPyConnection:
    global _con
    if _con is None:
        _con = duckdb.connect(str(DB_PATH), read_only=True)
    return _con


def _truncate_df(df: pd.DataFrame, max_rows: int = MAX_SQL_ROWS) -> dict[str, Any]:
    """把 DataFrame 转成体积可控的 JSON 友好结构。"""
    total = len(df)
    df = df.head(max_rows).copy()
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype(str).str.slice(0, MAX_CELL_CHARS)
    # 处理 NaN / 时间戳 -> 可 JSON 化
    records = json.loads(df.to_json(orient="records", date_format="iso"))
    return {
        "columns": list(df.columns),
        "row_count_returned": len(records),
        "row_count_total": total,
        "truncated": total > len(records),
        "rows": records,
    }


# --------------------------------------------------------------------------- #
# 1. list_tables
# --------------------------------------------------------------------------- #
def list_tables() -> dict[str, Any]:
    con = _connect()
    rows = con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()
    tables = [r[0] for r in rows]
    counts = {}
    for t in tables:
        counts[t] = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
    return {"tables": tables, "row_counts": counts}


# --------------------------------------------------------------------------- #
# 2. describe_table
# --------------------------------------------------------------------------- #
def describe_table(table: str) -> dict[str, Any]:
    con = _connect()
    if not _table_exists(con, table):
        return {"error": f"表 '{table}' 不存在。先调用 list_tables 看有哪些表。"}

    total = con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
    schema = con.execute(f'PRAGMA table_info("{table}")').fetchall()
    # PRAGMA table_info: (cid, name, type, notnull, dflt_value, pk)

    fields = []
    for col in schema:
        name, dtype = col[1], col[2]
        q = f'"{name}"'
        non_null = con.execute(
            f'SELECT count({q}) FROM "{table}"'
        ).fetchone()[0]
        distinct = con.execute(
            f'SELECT count(DISTINCT {q}) FROM "{table}"'
        ).fetchone()[0]
        missing_rate = round(1 - non_null / total, 4) if total else None

        info: dict[str, Any] = {
            "name": name,
            "type": dtype,
            "missing_rate": missing_rate,
            "distinct_count": distinct,
        }
        # min/max（数值和时间列才有意义；字符串也给，DuckDB 支持）
        try:
            mn, mx = con.execute(
                f'SELECT min({q}), max({q}) FROM "{table}"'
            ).fetchone()
            info["min"] = str(mn) if mn is not None else None
            info["max"] = str(mx) if mx is not None else None
        except duckdb.Error:
            info["min"] = info["max"] = None
        # 3 条样例值（非空、去重）
        samples = con.execute(
            f'SELECT DISTINCT {q} FROM "{table}" WHERE {q} IS NOT NULL LIMIT 3'
        ).fetchall()
        info["sample_values"] = [str(s[0])[:MAX_CELL_CHARS] for s in samples]
        fields.append(info)

    return {"table": table, "row_count": total, "fields": fields}


# --------------------------------------------------------------------------- #
# 3. run_sql
# --------------------------------------------------------------------------- #
def run_sql(query: str) -> dict[str, Any]:
    con = _connect()
    stripped = query.strip().rstrip(";").lower()
    # 只读库已经保证安全，但仍挡掉明显的写操作，给模型清晰反馈
    forbidden = ("insert", "update", "delete", "drop", "create", "alter", "attach")
    if stripped.split(" ", 1)[0] in forbidden:
        return {"error": "只允许只读查询（SELECT / WITH / DESCRIBE / SUMMARIZE）。"}
    try:
        df = con.execute(query).fetchdf()
    except duckdb.Error as e:
        return {"error": f"SQL 执行失败: {e}", "query": query}
    return {"query": query, **_truncate_df(df)}


# --------------------------------------------------------------------------- #
# 4. compute_stats
# --------------------------------------------------------------------------- #
def compute_stats(table: str, column: str) -> dict[str, Any]:
    con = _connect()
    if not _table_exists(con, table):
        return {"error": f"表 '{table}' 不存在。"}
    if not _column_exists(con, table, column):
        return {"error": f"表 '{table}' 没有字段 '{column}'。先 describe_table。"}

    q = f'"{column}"'
    dtype = _column_type(con, table, column)
    total = con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
    non_null = con.execute(f'SELECT count({q}) FROM "{table}"').fetchone()[0]
    distinct = con.execute(f'SELECT count(DISTINCT {q}) FROM "{table}"').fetchone()[0]

    out: dict[str, Any] = {
        "table": table,
        "column": column,
        "type": dtype,
        "count": non_null,
        "missing_rate": round(1 - non_null / total, 4) if total else None,
        "distinct_count": distinct,
    }

    if _is_numeric(dtype):
        stats = con.execute(f"""
            SELECT
                avg({q}), stddev_samp({q}),
                min({q}), max({q}),
                quantile_cont({q}, 0.25),
                quantile_cont({q}, 0.50),
                quantile_cont({q}, 0.75),
                quantile_cont({q}, 0.95)
            FROM "{table}"
        """).fetchone()
        out["numeric"] = {
            "mean": _round(stats[0]), "std": _round(stats[1]),
            "min": _round(stats[2]), "max": _round(stats[3]),
            "p25": _round(stats[4]), "median": _round(stats[5]),
            "p75": _round(stats[6]), "p95": _round(stats[7]),
        }
    else:
        # 分类型：给 top 频次分布
        rows = con.execute(f"""
            SELECT {q} AS value, count(*) AS cnt
            FROM "{table}" WHERE {q} IS NOT NULL
            GROUP BY {q} ORDER BY cnt DESC LIMIT 15
        """).fetchall()
        out["top_values"] = [
            {"value": str(v)[:MAX_CELL_CHARS], "count": c,
             "share": round(c / non_null, 4) if non_null else None}
            for v, c in rows
        ]
    return out


# --------------------------------------------------------------------------- #
# 5. compare_groups
# --------------------------------------------------------------------------- #
def compare_groups(table: str, group_col: str, metric_col: str) -> dict[str, Any]:
    con = _connect()
    if not _table_exists(con, table):
        return {"error": f"表 '{table}' 不存在。"}
    for c in (group_col, metric_col):
        if not _column_exists(con, table, c):
            return {"error": f"表 '{table}' 没有字段 '{c}'。先 describe_table。"}

    g, m = f'"{group_col}"', f'"{metric_col}"'
    if not _is_numeric(_column_type(con, table, metric_col)):
        return {"error": f"metric_col '{metric_col}' 不是数值型，无法做分组均值对比。"}

    rows = con.execute(f"""
        SELECT {g} AS grp,
               count(*) AS n,
               avg({m}) AS mean,
               median({m}) AS median,
               stddev_samp({m}) AS std
        FROM "{table}"
        WHERE {g} IS NOT NULL AND {m} IS NOT NULL
        GROUP BY {g}
        ORDER BY mean DESC
        LIMIT 30
    """).fetchall()

    groups = [
        {"group": str(r[0])[:MAX_CELL_CHARS], "n": r[1],
         "mean": _round(r[2]), "median": _round(r[3]), "std": _round(r[4])}
        for r in rows
    ]
    spread = None
    if len(groups) >= 2:
        means = [x["mean"] for x in groups if x["mean"] is not None]
        if means and min(means) not in (0, None):
            spread = round(max(means) / min(means), 2)
    return {
        "table": table, "group_col": group_col, "metric_col": metric_col,
        "n_groups": len(groups),
        "max_min_mean_ratio": spread,   # 组间均值极差比，>2 值得注意
        "groups": groups,
    }


# --------------------------------------------------------------------------- #
# 6. flag_anomalies
# --------------------------------------------------------------------------- #
def flag_anomalies(table: str, column: str) -> dict[str, Any]:
    con = _connect()
    if not _table_exists(con, table):
        return {"error": f"表 '{table}' 不存在。"}
    if not _column_exists(con, table, column):
        return {"error": f"表 '{table}' 没有字段 '{column}'。"}

    dtype = _column_type(con, table, column)
    q = f'"{column}"'
    total = con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
    non_null = con.execute(f'SELECT count({q}) FROM "{table}"').fetchone()[0]

    if not _is_numeric(dtype):
        return {"error": f"flag_anomalies 目前只支持数值列，'{column}' 是 {dtype}。"}

    q25, q75 = con.execute(
        f'SELECT quantile_cont({q},0.25), quantile_cont({q},0.75) FROM "{table}"'
    ).fetchone()
    iqr = (q75 - q25) if (q25 is not None and q75 is not None) else None
    if iqr is None:
        return {"error": "无法计算 IQR（可能全为空）。"}

    lo, hi = q25 - 1.5 * iqr, q75 + 1.5 * iqr
    n_out = con.execute(
        f'SELECT count(*) FROM "{table}" WHERE {q} < {lo} OR {q} > {hi}'
    ).fetchone()[0]
    n_neg = con.execute(
        f'SELECT count(*) FROM "{table}" WHERE {q} < 0'
    ).fetchone()[0]
    extremes = con.execute(
        f'SELECT {q} FROM "{table}" WHERE {q} > {hi} ORDER BY {q} DESC LIMIT 5'
    ).fetchall()

    return {
        "table": table, "column": column,
        "method": "IQR (1.5x) 离群检测",
        "iqr_bounds": {"lower": _round(lo), "upper": _round(hi)},
        "n_total": non_null,
        "n_outliers": n_out,
        "outlier_rate": round(n_out / non_null, 4) if non_null else None,
        "n_negative": n_neg,
        "missing_rate": round(1 - non_null / total, 4) if total else None,
        "top_extreme_values": [_round(e[0]) for e in extremes],
    }


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _table_exists(con, table: str) -> bool:
    r = con.execute(
        "SELECT 1 FROM information_schema.tables "
        "WHERE table_schema='main' AND table_name=?", [table]
    ).fetchone()
    return r is not None


def _column_exists(con, table: str, column: str) -> bool:
    cols = [c[1] for c in con.execute(f'PRAGMA table_info("{table}")').fetchall()]
    return column in cols


def _column_type(con, table: str, column: str) -> str:
    for c in con.execute(f'PRAGMA table_info("{table}")').fetchall():
        if c[1] == column:
            return c[2]
    return ""


def _is_numeric(dtype: str) -> bool:
    d = dtype.upper()
    return any(k in d for k in
               ("INT", "DECIMAL", "DOUBLE", "FLOAT", "REAL", "NUMERIC", "HUGEINT", "BIGINT"))


def _round(x, n: int = 4):
    if x is None:
        return None
    try:
        return round(float(x), n)
    except (TypeError, ValueError):
        return x


# --------------------------------------------------------------------------- #
# 派发表 + DeepSeek function-calling schema
# --------------------------------------------------------------------------- #
TOOL_FUNCTIONS = {
    "list_tables": list_tables,
    "describe_table": describe_table,
    "run_sql": run_sql,
    "compute_stats": compute_stats,
    "compare_groups": compare_groups,
    "flag_anomalies": flag_anomalies,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_tables",
            "description": "列出数据库里所有表名及每张表的行数。探索的第一步应该先调它。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "describe_table",
            "description": ("返回某张表的字段画像：每个字段的类型、缺失率、唯一值数、"
                            "min/max、以及 3 条样例值。用它来搞清一张表长什么样、字段怎么命名。"),
            "parameters": {
                "type": "object",
                "properties": {
                    "table": {"type": "string", "description": "表名，来自 list_tables"},
                },
                "required": ["table"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_sql",
            "description": ("执行只读 SQL（DuckDB 方言），返回结果行（最多 50 行，会截断）。"
                            "最灵活的工具。写聚合/GROUP BY，别 SELECT * 拉全表。"
                            "调用前先用 describe_table 确认字段名。"),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "一条 SELECT/WITH 查询"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compute_stats",
            "description": ("单列描述统计。数值列给 mean/std/分位数/极值；"
                            "分类列给 top 频次分布。用来快速看一个字段的分布。"),
            "parameters": {
                "type": "object",
                "properties": {
                    "table": {"type": "string"},
                    "column": {"type": "string"},
                },
                "required": ["table", "column"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_groups",
            "description": ("按 group_col 分组，对比 metric_col（必须是数值列）的均值/中位数/样本量。"
                            "返回组间均值极差比，>2 提示组间差异悬殊。用于发现分组信号。"),
            "parameters": {
                "type": "object",
                "properties": {
                    "table": {"type": "string"},
                    "group_col": {"type": "string", "description": "分组维度列（类别/地区等）"},
                    "metric_col": {"type": "string", "description": "被对比的数值指标列"},
                },
                "required": ["table", "group_col", "metric_col"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "flag_anomalies",
            "description": ("对某个数值列做 IQR 离群检测，返回离群占比、负值数、缺失率、"
                            "以及最极端的几个值。用来快速判断一列有没有异常。"),
            "parameters": {
                "type": "object",
                "properties": {
                    "table": {"type": "string"},
                    "column": {"type": "string", "description": "数值列"},
                },
                "required": ["table", "column"],
            },
        },
    },
]
