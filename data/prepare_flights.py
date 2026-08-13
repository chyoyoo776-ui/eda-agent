"""换域通用性验证用数据集：nycflights13（2013 纽约三大机场航班）。

领域与电商订单完全不同（航空/交通），用于"素颜测试"现有 agent 在陌生领域灵不灵。
故意**不清洗**脏数据（取消航班的 NULL 时间、planes 缺失 year/speed、孤儿 tailnum
都原样保留），这样才能真正压测。

写入独立的 data/flights.duckdb，**绝不触碰 data/olist.duckdb**。

用法：
    python data/prepare_flights.py            # 生成抽样子集（默认 2000 航班）
    python data/prepare_flights.py --full     # 全量写入（不抽样）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
import nycflights13 as nf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import ROOT  # noqa: E402

FLIGHTS_DB = ROOT / "data" / "flights.duckdb"
SAMPLE_FLIGHTS = 2000
SAMPLE_SEED = 42

# 5 张关联表；flights 是事实表，其余为维表/参照表
SOURCE = {
    "flights": nf.flights,
    "airlines": nf.airlines,
    "airports": nf.airports,
    "planes": nf.planes,
    "weather": nf.weather,
}


def build(sample: bool) -> None:
    FLIGHTS_DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(FLIGHTS_DB))

    flights = SOURCE["flights"]
    if sample:
        n = min(SAMPLE_FLIGHTS, len(flights))
        flights_s = flights.sample(n=n, random_state=SAMPLE_SEED)
        print(f"[sample] 以 flights 抽 {n} 条为锚")
    else:
        flights_s = flights
        print(f"[full] flights 全量 {len(flights_s):,} 条")

    keep_tail = set(flights_s["tailnum"].dropna())

    # 事实表抽样后收敛 planes（按 tailnum）；airlines/airports/weather 是
    # 小维表/参照表，整表保留（与 Olist 里 geolocation/category 的处理一致）。
    tables = {
        "flights": flights_s,
        "airlines": SOURCE["airlines"],
        "airports": SOURCE["airports"],
        "planes": SOURCE["planes"][SOURCE["planes"]["tailnum"].isin(keep_tail)],
        "weather": SOURCE["weather"],
    }

    print(f"[write] -> {FLIGHTS_DB}")
    for name, df in tables.items():
        con.register("df_tmp", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM df_tmp")
        con.unregister("df_tmp")
        cnt = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        print(f"  {name:10s} {cnt:>8,} 行")

    con.close()
    print("[done] 航班数据准备完成。脏数据（NULL/缺失/孤儿键）已原样保留。")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="全量写入，不抽样")
    args = ap.parse_args()
    build(sample=not args.full)


if __name__ == "__main__":
    main()
