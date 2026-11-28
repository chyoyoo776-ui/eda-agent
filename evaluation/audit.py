"""Independent read-only aggregate SQL checks, including a frozen historical tool replay."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

QUERIES = {
    "weather_season_year_month": ("weather.duckdb", """
        WITH ym AS (
            SELECT s.city, year(d.time) AS yr, month(d.time) AS mon,
                   count(d.prcp) AS n_precip, sum(d.prcp) AS total_mm
            FROM daily d JOIN stations s USING(station)
            WHERE s.city IN ('Tokyo','Berlin','Sydney') GROUP BY 1,2,3
        ) SELECT city, count(*) AS n_year_months,
                 avg(total_mm) FILTER(WHERE mon IN (12,1,2)) AS djf_mean_year_month_mm,
                 avg(total_mm) FILTER(WHERE mon IN (6,7,8)) AS jja_mean_year_month_mm
          FROM ym WHERE n_precip >= 20 GROUP BY 1 ORDER BY 1
    """),
    "weather_mumbai_denominator": ("weather.duckdb", """
        SELECT count(*) AS n_calendar_rows, count(prcp) AS n_observed_precipitation,
               sum(prcp) AS observed_total_mm, avg(prcp) AS observed_day_mean_mm,
               sum(prcp) / count(*) AS observed_total_per_calendar_row_mm,
               100.0 * count(prcp) / count(*) AS observed_pct
        FROM daily WHERE station='43003'
    """),
    "weather_coverage": ("weather.duckdb", """
        SELECT s.city, count(*) AS n_days, count(d.tavg) AS n_temperature,
               count(d.prcp) AS n_precipitation, count(d.tsun) AS n_sunshine,
               count(d.wpgt) AS n_peak_gust, count(d.pres) AS n_pressure
        FROM daily d JOIN stations s USING(station) GROUP BY 1 ORDER BY 1
    """),
    "weather_extreme_rain": ("weather.duckdb", """
        SELECT s.city, count(*) AS n_over_100mm, max(d.prcp) AS max_mm
        FROM daily d JOIN stations s USING(station)
        WHERE d.prcp > 100 GROUP BY 1 ORDER BY 1
    """),
    "weather_season_missing": ("weather.duckdb", """
        SELECT s.city, year(d.time) AS yr, month(d.time) AS mon,
               count(*) AS n_days, count(d.tavg) AS n_temperature
        FROM daily d JOIN stations s USING(station)
        WHERE s.city IN ('Moscow','Sydney') GROUP BY 1,2,3 ORDER BY 1,2,3
    """),
    "olist_repeat": ("olist.duckdb", """
        WITH per_customer AS (
            SELECT c.customer_unique_id, count(DISTINCT o.order_id) AS n_orders
            FROM orders o JOIN customers c USING(customer_id)
            GROUP BY c.customer_unique_id
        ) SELECT count(*) AS sample_customers, sum(n_orders) AS sample_orders,
                 count(*) FILTER(WHERE n_orders > 1) AS repeat_customers,
                 100.0 * count(*) FILTER(WHERE n_orders > 1) / count(*) AS sample_repeat_pct
          FROM per_customer
    """),
    "olist_payment_reconciliation": ("olist.duckdb", """
        WITH pay AS (SELECT order_id, sum(payment_value) AS payment FROM order_payments GROUP BY 1),
             item AS (SELECT order_id, sum(price+freight_value) AS charge FROM order_items GROUP BY 1)
        SELECT count(*) AS n_orders,
               count(*) FILTER(WHERE payment IS NOT NULL AND charge IS NOT NULL) AS n_comparable,
               count(*) FILTER(WHERE charge IS NULL) AS n_missing_item_total,
               count(*) FILTER(WHERE abs(payment-charge) <= 0.02) AS n_confirmed_matches,
               count(*) FILTER(WHERE abs(payment-charge) > 0.02) AS n_mismatches
        FROM orders LEFT JOIN pay USING(order_id) LEFT JOIN item USING(order_id)
    """),
    "olist_late_reviews": ("olist.duckdb", """
        WITH per_order_review AS (
            SELECT order_id, avg(review_score) AS score FROM order_reviews GROUP BY order_id
        ) SELECT o.order_delivered_customer_date > o.order_estimated_delivery_date AS late,
                 count(*) AS n_orders, count(r.score) AS n_scored_orders,
                 avg(r.score) AS mean_score,
                 avg(date_diff('hour', CAST(o.order_purchase_timestamp AS TIMESTAMP),
                     CAST(o.order_delivered_customer_date AS TIMESTAMP)) / 24.0) AS mean_delivery_days
          FROM orders o LEFT JOIN per_order_review r USING(order_id)
          WHERE o.order_delivered_customer_date IS NOT NULL
            AND o.order_estimated_delivery_date IS NOT NULL
          GROUP BY 1 ORDER BY 1
    """),
    "olist_late_reviews_calendar_day": ("olist.duckdb", """
        WITH per_order_review AS (
            SELECT order_id, avg(review_score) AS score FROM order_reviews GROUP BY order_id
        ) SELECT CAST(o.order_delivered_customer_date AS DATE) >
                 CAST(o.order_estimated_delivery_date AS DATE) AS late_calendar_day,
                 count(*) AS n_orders, count(r.score) AS n_scored_orders,
                 avg(r.score) AS mean_score
          FROM orders o LEFT JOIN per_order_review r USING(order_id)
          WHERE o.order_status='delivered'
            AND o.order_delivered_customer_date IS NOT NULL
            AND o.order_estimated_delivery_date IS NOT NULL
          GROUP BY 1 ORDER BY 1
    """),
    "flight_carriers": ("flights.duckdb", """
        SELECT carrier, count(*) AS n_rows, count(arr_delay) AS n_arrivals,
               avg(arr_delay) AS mean_arr_delay_min,
               count(*) FILTER(WHERE arr_delay > 15) AS n_late_gt15,
               100.0 * count(*) FILTER(WHERE arr_delay > 15) / count(*) AS late_pct_all_rows,
               100.0 * count(*) FILTER(WHERE arr_delay > 15) / count(arr_delay) AS late_pct_observed_arrivals
        FROM flights GROUP BY 1 ORDER BY mean_arr_delay_min DESC
    """),
    "flight_origins": ("flights.duckdb", """
        SELECT origin, count(*) AS n_rows, count(arr_delay) AS n_arrivals,
               avg(arr_delay) AS mean_arr_delay_min
        FROM flights GROUP BY 1 ORDER BY 1
    """),
    "flight_months": ("flights.duckdb", """
        SELECT month, count(*) AS n_rows, count(arr_delay) AS n_arrivals,
               avg(arr_delay) AS mean_arr_delay_min
        FROM flights GROUP BY 1 ORDER BY 1
    """),
}


def main():
    output = ROOT / "evaluation/evidence"
    output.mkdir(parents=True, exist_ok=True)
    result = {"executed_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
              "kind": "independent SQL; not live agent evaluation", "duckdb": version("duckdb"),
              "databases": {}, "checks": {}}
    for db in sorted({x[0] for x in QUERIES.values()}):
        path = ROOT / "data" / db
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        with duckdb.connect(str(path), read_only=True) as con:
            tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
            result["databases"][db] = {"sha256": digest, "tables": {
                t: {"rows": con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0],
                    "schema": [list(r[:2]) for r in con.execute(f'DESCRIBE "{t}"').fetchall()]}
                for t in tables}}
            for name, (database, sql) in QUERIES.items():
                if database != db:
                    continue
                cursor = con.execute(sql)
                columns = [c[0] for c in cursor.description]
                rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
                result["checks"][name] = {"database": db, "sql": sql.strip(), "rows": rows}
    (output / "independent_sql.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"Saved {len(result['checks'])} independent SQL checks; all databases opened read-only.")


if __name__ == "__main__":
    main()
