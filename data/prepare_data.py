"""把 Olist 载入 DuckDB，并建一个抽样子集。

两种数据来源：
1. 真实数据：把 Kaggle 上的 9 个 Olist CSV 放进 data/raw/ （文件名见 OLIST_FILES）。
   Kaggle 需要登录，脚本不自动下载；下载地址：
   https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. 合成数据：拿不到真实 CSV 时，用 --synthetic 生成一份结构相同、带注入异常的
   假数据，让骨架可以先端到端跑通。跑通后把真实 CSV 放进 data/raw/ 再重跑即可。

用法：
    python data/prepare_data.py            # 有真实 CSV 就用真实的，否则报错提示
    python data/prepare_data.py --synthetic  # 强制用合成数据
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import DB_PATH, RAW_DIR, ROOT, SAMPLE_ORDERS  # noqa: E402

# 真实 CSV 的候选目录：优先 data/raw/，其次 data/（用户可能直接丢在 data 下）
CSV_DIRS = [RAW_DIR, ROOT / "data"]


def _resolve_csv(fname: str) -> Path | None:
    for d in CSV_DIRS:
        p = d / fname
        if p.exists():
            return p
    return None

# 逻辑表名 -> Kaggle 原始文件名
OLIST_FILES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "products": "olist_products_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

# 抽样时以 orders 为锚，其它表跟随 order_id / 主键收敛
SAMPLE_SEED = 42


# --------------------------------------------------------------------------- #
# 真实数据路径
# --------------------------------------------------------------------------- #
def load_real(con: duckdb.DuckDBPyConnection) -> None:
    print("[real] 读取真实 Olist CSV ...")
    frames = {}
    for tbl, fname in OLIST_FILES.items():
        path = _resolve_csv(fname)
        if path is None:
            raise FileNotFoundError(
                f"缺少 {fname}。请放进 data/raw/ 或 data/，"
                f"或改用 --synthetic 生成合成数据。"
            )
        frames[tbl] = pd.read_csv(path)
        print(f"  {tbl:22s} {len(frames[tbl]):>8,} 行  ({path.parent.name}/{fname})")

    _build_sample(con, frames)


# --------------------------------------------------------------------------- #
# 合成数据路径（结构与真实一致，故意注入几处异常供 Agent 发现）
# --------------------------------------------------------------------------- #
def make_synthetic() -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(SAMPLE_SEED)
    n_orders = SAMPLE_ORDERS
    n_customers = int(n_orders * 0.9)
    n_sellers = 120
    n_products = 400

    states = ["SP", "RJ", "MG", "RS", "PR", "SC", "BA", "DF", "GO", "PE"]
    # SP 权重故意拉高 -> 地理高度集中（一个可发现的信号）
    state_p = np.array([0.42, 0.13, 0.11, 0.07, 0.07, 0.05, 0.04, 0.04, 0.03, 0.04])
    state_p = state_p / state_p.sum()

    categories = [
        "cama_mesa_banho", "beleza_saude", "esporte_lazer", "informatica_acessorios",
        "moveis_decoracao", "utilidades_domesticas", "relogios_presentes",
        "telefonia", "automotivo", "brinquedos",
    ]
    cat_pt = categories
    cat_en = [
        "bed_bath_table", "health_beauty", "sports_leisure", "computers_accessories",
        "furniture_decor", "housewares", "watches_gifts",
        "telephony", "auto", "toys",
    ]

    # customers
    customers = pd.DataFrame({
        "customer_id": [f"cust_{i:06d}" for i in range(n_customers)],
        "customer_unique_id": [f"uniq_{i:06d}" for i in range(n_customers)],
        "customer_zip_code_prefix": rng.integers(1000, 99999, n_customers),
        "customer_city": "city_" + rng.integers(0, 200, n_customers).astype(str),
        "customer_state": rng.choice(states, n_customers, p=state_p),
    })

    # sellers
    sellers = pd.DataFrame({
        "seller_id": [f"sell_{i:04d}" for i in range(n_sellers)],
        "seller_zip_code_prefix": rng.integers(1000, 99999, n_sellers),
        "seller_city": "city_" + rng.integers(0, 200, n_sellers).astype(str),
        "seller_state": rng.choice(states, n_sellers, p=state_p),
    })

    # products （product_category_name 故意留 8% 缺失 -> 结构性缺失信号）
    prod_cat = rng.choice(cat_pt, n_products)
    miss_mask = rng.random(n_products) < 0.08
    prod_cat = np.where(miss_mask, None, prod_cat)
    products = pd.DataFrame({
        "product_id": [f"prod_{i:05d}" for i in range(n_products)],
        "product_category_name": prod_cat,
        "product_weight_g": rng.integers(50, 40000, n_products),
        "product_length_cm": rng.integers(5, 100, n_products),
        "product_height_cm": rng.integers(2, 100, n_products),
        "product_width_cm": rng.integers(5, 100, n_products),
    })

    # orders + 时间线
    base = pd.Timestamp("2017-01-01")
    purchase = base + pd.to_timedelta(rng.integers(0, 550, n_orders), unit="D") \
        + pd.to_timedelta(rng.integers(0, 86400, n_orders), unit="s")
    approved = purchase + pd.to_timedelta(rng.integers(300, 7200, n_orders), unit="s")
    ship_days = rng.integers(1, 8, n_orders)
    carrier = approved + pd.to_timedelta(ship_days, unit="D")
    deliver_days = rng.gamma(2.0, 4.0, n_orders) + 1          # 右偏长尾 -> 物流时效信号
    delivered = carrier + pd.to_timedelta(deliver_days, unit="D")
    estimated = purchase + pd.to_timedelta(rng.integers(10, 30, n_orders), unit="D")

    status = rng.choice(
        ["delivered", "shipped", "canceled", "invoiced", "processing"],
        n_orders, p=[0.90, 0.03, 0.03, 0.02, 0.02],
    )
    # 未送达状态的送达时间置空
    not_delivered = status != "delivered"
    delivered_arr = pd.Series(delivered)
    delivered_arr[not_delivered] = pd.NaT

    orders = pd.DataFrame({
        "order_id": [f"ord_{i:06d}" for i in range(n_orders)],
        "customer_id": rng.choice(customers["customer_id"], n_orders),
        "order_status": status,
        "order_purchase_timestamp": purchase,
        "order_approved_at": approved,
        "order_delivered_carrier_date": carrier,
        "order_delivered_customer_date": delivered_arr.values,
        "order_estimated_delivery_date": estimated,
    })

    # order_items （价格右偏 + 注入极端离群值 -> 金额分布信号）
    items_per_order = rng.integers(1, 4, n_orders)
    rows = []
    for oid, k in zip(orders["order_id"], items_per_order):
        for j in range(k):
            price = float(np.round(rng.gamma(2.0, 40.0), 2))
            rows.append((oid, j + 1,
                         rng.choice(products["product_id"]),
                         rng.choice(sellers["seller_id"]),
                         price,
                         float(np.round(rng.gamma(1.5, 12.0), 2))))
    order_items = pd.DataFrame(
        rows,
        columns=["order_id", "order_item_id", "product_id", "seller_id",
                 "price", "freight_value"],
    )
    # 注入 5 条离群大额
    outlier_idx = rng.choice(len(order_items), 5, replace=False)
    order_items.loc[outlier_idx, "price"] = rng.uniform(5000, 12000, 5).round(2)

    # order_payments
    pay_rows = []
    for oid in orders["order_id"]:
        ptype = rng.choice(["credit_card", "boleto", "voucher", "debit_card"],
                           p=[0.74, 0.19, 0.05, 0.02])
        installments = int(rng.integers(1, 11)) if ptype == "credit_card" else 1
        value = float(np.round(rng.gamma(2.0, 60.0), 2))
        pay_rows.append((oid, 1, ptype, installments, value))
    order_payments = pd.DataFrame(
        pay_rows,
        columns=["order_id", "payment_sequential", "payment_type",
                 "payment_installments", "payment_value"],
    )

    # order_reviews （评分左右不均，SP 以外某些州分数偏低是隐藏信号；这里简单右偏）
    scores = rng.choice([1, 2, 3, 4, 5], n_orders, p=[0.11, 0.04, 0.08, 0.19, 0.58])
    order_reviews = pd.DataFrame({
        "review_id": [f"rev_{i:06d}" for i in range(n_orders)],
        "order_id": orders["order_id"],
        "review_score": scores,
        "review_creation_date": purchase + pd.to_timedelta(rng.integers(1, 20, n_orders), unit="D"),
    })

    # geolocation
    n_geo = 3000
    geolocation = pd.DataFrame({
        "geolocation_zip_code_prefix": rng.integers(1000, 99999, n_geo),
        "geolocation_lat": rng.uniform(-33, 5, n_geo),
        "geolocation_lng": rng.uniform(-73, -34, n_geo),
        "geolocation_city": "city_" + rng.integers(0, 200, n_geo).astype(str),
        "geolocation_state": rng.choice(states, n_geo, p=state_p),
    })

    category_translation = pd.DataFrame({
        "product_category_name": cat_pt,
        "product_category_name_english": cat_en,
    })

    return {
        "orders": orders,
        "order_items": order_items,
        "order_payments": order_payments,
        "order_reviews": order_reviews,
        "products": products,
        "customers": customers,
        "sellers": sellers,
        "geolocation": geolocation,
        "category_translation": category_translation,
    }


# --------------------------------------------------------------------------- #
# 抽样：以 orders 为锚，收敛关联表
# --------------------------------------------------------------------------- #
def _build_sample(con: duckdb.DuckDBPyConnection,
                  frames: dict[str, pd.DataFrame]) -> None:
    orders = frames["orders"]
    n = min(SAMPLE_ORDERS, len(orders))
    orders_s = orders.sample(n=n, random_state=SAMPLE_SEED)
    keep_orders = set(orders_s["order_id"])

    def by_order(df):
        return df[df["order_id"].isin(keep_orders)] if "order_id" in df.columns else df

    order_items_s = by_order(frames["order_items"])
    keep_products = set(order_items_s.get("product_id", pd.Series(dtype=str)))
    keep_sellers = set(order_items_s.get("seller_id", pd.Series(dtype=str)))
    keep_customers = set(orders_s["customer_id"])

    sampled = {
        "orders": orders_s,
        "order_items": order_items_s,
        "order_payments": by_order(frames["order_payments"]),
        "order_reviews": by_order(frames["order_reviews"]),
        "products": frames["products"][frames["products"]["product_id"].isin(keep_products)],
        "customers": frames["customers"][frames["customers"]["customer_id"].isin(keep_customers)],
        "sellers": frames["sellers"][frames["sellers"]["seller_id"].isin(keep_sellers)],
        # 这两张是维表/参照表，整表保留
        "geolocation": frames["geolocation"],
        "category_translation": frames["category_translation"],
    }

    print(f"[sample] 以 orders 抽 {n} 条为锚，写入 DuckDB -> {DB_PATH}")
    for tbl, df in sampled.items():
        con.register("df_tmp", df)
        con.execute(f"CREATE OR REPLACE TABLE {tbl} AS SELECT * FROM df_tmp")
        con.unregister("df_tmp")
        cnt = con.execute(f"SELECT count(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl:22s} {cnt:>8,} 行")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true",
                    help="强制用合成数据（拿不到真实 Olist CSV 时用）")
    args = ap.parse_args()

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))

    real_available = all(_resolve_csv(f) is not None for f in OLIST_FILES.values())
    if args.synthetic or not real_available:
        if not args.synthetic:
            print("[info] data/raw/ 未找到完整 Olist CSV，自动切换到合成数据。")
        print("[synthetic] 生成合成 Olist 数据（含注入异常）...")
        _build_sample(con, make_synthetic())
    else:
        load_real(con)

    con.close()
    print("[done] 数据准备完成。")


if __name__ == "__main__":
    main()
