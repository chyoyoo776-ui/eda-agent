"""第三次换域验证用数据集：Meteostat 全球多站点气象数据。

领域=气象/气候监测,与电商订单、航班延误都不同,且没有单一核心指标
(温度/降水/风/气压/日照多指标并列),用于"素颜测试"agent 在更模糊情境下
能否自己找到探索方向。

3 张表,统一用 station（站点 id）关联：
  - stations  站点元数据（多国家/多区域）
  - daily     逐日观测（事实表,多指标时序）
  - monthly   逐月汇总

故意**不清洗**脏数据:tsun/wpgt 常年全空、prcp/pres 在部分站点结构性缺失、
tavg 在个别站点大面积缺失、region/elevation 可能为空——都原样保留作压测点。

写入独立的 data/weather.duckdb,**绝不触碰 olist.duckdb / flights.duckdb**。

用法：
    python data/prepare_weather.py           # 抽样子集（12 站 × 2017-2018 两年）
    python data/prepare_weather.py --full     # 更宽窗口 2010-2019
"""
from __future__ import annotations

import argparse
import sys
import warnings
from datetime import datetime
from pathlib import Path

warnings.filterwarnings("ignore")

import duckdb
import pandas as pd
from meteostat import Daily, Monthly, Stations

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import ROOT  # noqa: E402

WEATHER_DB = ROOT / "data" / "weather.duckdb"

# 跨大洲/多国家/多气候带的城市锚点（用最近有数据的站点代表）
CITIES = {
    "New York": (40.71, -74.01),
    "Los Angeles": (34.05, -118.24),
    "London": (51.51, -0.13),
    "Berlin": (52.52, 13.40),
    "Moscow": (55.76, 37.62),
    "Tokyo": (35.68, 139.69),
    "Mumbai": (19.08, 72.88),
    "Cairo": (30.04, 31.24),
    "Sao Paulo": (-23.55, -46.63),
    "Buenos Aires": (-34.60, -58.38),
    "Sydney": (-33.87, 151.21),
    "Nairobi": (-1.29, 36.82),
}

# 抽样窗口 vs 全量窗口
SAMPLE_WINDOW = (datetime(2017, 1, 1), datetime(2018, 12, 31))
FULL_WINDOW = (datetime(2010, 1, 1), datetime(2019, 12, 31))

STATION_META_COLS = ["name", "country", "region", "latitude",
                     "longitude", "elevation", "timezone"]


def _pick_station(lat: float, lon: float, start, end) -> tuple | None:
    """取该城市最近、且窗口内确有逐日数据的站点。返回 (id, meta_row)。"""
    cand = Stations().nearby(lat, lon).fetch(6)
    for sid, row in cand.iterrows():
        d = Daily(sid, start, end).fetch()
        if len(d) > 200:
            return sid, row
    return None


def build(full: bool) -> None:
    start, end = FULL_WINDOW if full else SAMPLE_WINDOW
    tag = "full" if full else "sample"
    print(f"[{tag}] 窗口 {start.date()} ~ {end.date()},在 {len(CITIES)} 个城市各取"
          f"最近的有数据站点...")

    station_rows, daily_parts, monthly_parts = [], [], []
    for city, (lat, lon) in CITIES.items():
        picked = _pick_station(lat, lon, start, end)
        if picked is None:
            print(f"  [skip] {city}: 窗口内无可用站点")
            continue
        sid, meta = picked

        meta_dict = {"station": sid, "city": city}
        for c in STATION_META_COLS:
            meta_dict[c] = meta.get(c)
        station_rows.append(meta_dict)

        d = Daily(sid, start, end).fetch().reset_index()   # 'time' + 指标列
        d.insert(0, "station", sid)
        daily_parts.append(d)

        m = Monthly(sid, start, end).fetch().reset_index()
        m.insert(0, "station", sid)
        monthly_parts.append(m)

        print(f"  {city:14s} {sid:8s} {meta.get('country')}  "
              f"daily={len(d):>4}  monthly={len(m):>3}")

    stations = pd.DataFrame(station_rows)
    daily = pd.concat(daily_parts, ignore_index=True)
    monthly = pd.concat(monthly_parts, ignore_index=True)

    WEATHER_DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(WEATHER_DB))
    print(f"[write] -> {WEATHER_DB}")
    for name, df in {"stations": stations, "daily": daily,
                     "monthly": monthly}.items():
        con.register("df_tmp", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM df_tmp")
        con.unregister("df_tmp")
        cnt = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
        print(f"  {name:10s} {cnt:>6,} 行")
    con.close()
    print("[done] 气象数据准备完成。脏数据（结构性缺失/全空列）已原样保留。")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="用更宽的 2010-2019 窗口")
    args = ap.parse_args()
    build(full=args.full)


if __name__ == "__main__":
    main()
