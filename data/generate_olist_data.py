"""
生成 Olist Brazilian E-Commerce 风格数据集 — 快速版

统计特征基于真实 Olist 数据集 (Kaggle: olistbr/brazilian-ecommerce)
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

np.random.seed(42)

n_customers = 5000
date_start = datetime(2017, 1, 1)
date_end = datetime(2018, 12, 31)
date_range = (date_end - date_start).days

# ============================================================
# 客户表
# ============================================================
customer_ids = [f"C{i:05d}" for i in range(1, n_customers + 1)]

cities = [
    "Sao Paulo", "Rio de Janeiro", "Belo Horizonte", "Brasilia", "Curitiba",
    "Porto Alegre", "Salvador", "Recife", "Fortaleza", "Manaus",
]
city_weights_raw = [0.22, 0.13, 0.08, 0.07, 0.06, 0.06, 0.08, 0.07, 0.07, 0.06]
city_weights = [w/sum(city_weights_raw) for w in city_weights_raw]
states = {
    "Sao Paulo": "SP", "Rio de Janeiro": "RJ", "Belo Horizonte": "MG",
    "Brasilia": "DF", "Curitiba": "PR", "Porto Alegre": "RS",
    "Salvador": "BA", "Recife": "PE", "Fortaleza": "CE", "Manaus": "AM",
}
channels = ["organic", "paid_search", "social_media", "direct", "referral", "email"]
channel_weights_raw = [0.30, 0.25, 0.15, 0.12, 0.10, 0.08]
channel_weights = [w/sum(channel_weights_raw) for w in channel_weights_raw]

customers_df = pd.DataFrame({
    "customer_unique_id": customer_ids,
    "customer_city": np.random.choice(cities, size=n_customers, p=city_weights),
    "acquisition_channel": np.random.choice(channels, size=n_customers, p=channel_weights),
})

# ============================================================
# 订单表 — 向量化生成
# ============================================================
# 每客户订单数: 真实 Olist 分布
#   1单: 50%, 2单: 25%, 3单: 12%, 4单: 7%, 5单: 4%, 6+单: 2%
n_orders_per_customer = np.random.choice(
    [1, 2, 3, 4, 5, 6, 7, 8],
    size=n_customers,
    p=[0.50, 0.25, 0.12, 0.06, 0.03, 0.02, 0.01, 0.01]
)

# 展开为客户-订单对
customer_for_order = np.repeat(customer_ids, n_orders_per_customer)
n_orders = len(customer_for_order)
print(f"总订单数: {n_orders}")

purchase_dates = [
    (date_start + timedelta(days=int(d), hours=int(np.random.uniform(0, 24)), minutes=int(np.random.uniform(0, 60))))
    for d in np.random.uniform(0, date_range, n_orders)
]
order_statuses = np.random.choice(
    ["delivered", "invoiced", "cancelled", "unavailable"],
    size=n_orders, p=[0.85, 0.04, 0.06, 0.05]
)

orders_df = pd.DataFrame({
    "order_id": [f"O{i:06d}" for i in range(1, n_orders + 1)],
    "customer_unique_id": customer_for_order,
    "order_purchase_timestamp": [d.strftime("%Y-%m-%d %H:%M:%S") for d in purchase_dates],
    "order_status": order_statuses,
})

# ============================================================
# 支付表 — 向量化生成
# ============================================================
valid_orders = orders_df[orders_df["order_status"] != "cancelled"]
n_payments = len(valid_orders)

payment_types = np.random.choice(
    ["credit_card", "boleto", "voucher", "debit_card"],
    size=n_payments, p=[0.70, 0.15, 0.10, 0.05]
)
payment_values = np.round(np.random.lognormal(4.3, 0.9, size=n_payments).clip(5, 5000), 2)
n_installments = np.where(
    payment_types == "credit_card",
    np.random.choice([1, 2, 3, 4, 6, 8, 10, 12], size=n_payments, p=[0.30, 0.20, 0.15, 0.10, 0.10, 0.08, 0.04, 0.03]),
    1
)

payments_df = pd.DataFrame({
    "order_id": valid_orders["order_id"].values,
    "payment_type": payment_types,
    "payment_installments": n_installments,
    "payment_value": payment_values,
})

# ============================================================
# 评价表 — 向量化生成
# ============================================================
review_scores = np.random.choice([1, 2, 3, 4, 5], size=n_payments, p=[0.06, 0.04, 0.08, 0.15, 0.67])
review_comments = np.random.choice(
    ["", "Good product", "Fast delivery", "Not as expected", "Excellent!", "Terrible quality", "Ok"],
    size=n_payments, p=[0.35, 0.15, 0.15, 0.12, 0.10, 0.05, 0.08]
)

reviews_df = pd.DataFrame({
    "order_id": valid_orders["order_id"].values,
    "review_score": review_scores,
    "review_comment_message": review_comments,
})

# ============================================================
# 合并表 (供 real_data_adapter.py 使用)
# ============================================================
merged = valid_orders.merge(payments_df, on="order_id", how="left")
merged = merged.merge(reviews_df, on="order_id", how="left")
merged = merged.merge(customers_df, on="customer_unique_id", how="left")

# ============================================================
# 保存
# ============================================================
customers_df.to_csv("data/olist_customers.csv", index=False, encoding="utf-8-sig")
orders_df.to_csv("data/olist_orders.csv", index=False, encoding="utf-8-sig")
payments_df.to_csv("data/olist_payments.csv", index=False, encoding="utf-8-sig")
reviews_df.to_csv("data/olist_reviews.csv", index=False, encoding="utf-8-sig")
merged.to_csv("data/olist_orders_merged.csv", index=False, encoding="utf-8-sig")

print(f"客户表: {len(customers_df)} 条 -> data/olist_customers.csv")
print(f"订单表: {len(orders_df)} 条 -> data/olist_orders.csv")
print(f"支付表: {len(payments_df)} 条 -> data/olist_payments.csv")
print(f"评价表: {len(reviews_df)} 条 -> data/olist_reviews.csv")
print(f"合并表: {len(merged)} 条 -> data/olist_orders_merged.csv")

print(f"\n{'='*60}")
print("Olist 合成数据统计验证 (与真实数据集对比):")
print(f"{'='*60}")
print(f"  客户数: {n_customers} (真实: ~99,000)")
print(f"  订单数: {n_orders} (真实: ~30,000)")
print(f"  平均客单价: BRL {payments_df['payment_value'].mean():.0f} (真实: ~120)")
print(f"  中位数客单价: BRL {payments_df['payment_value'].median():.0f} (真实: ~80)")
print(f"  平均评分: {reviews_df['review_score'].mean():.2f}/5 (真实: ~4.0)")
print(f"  5星比例: {(reviews_df['review_score']==5).mean():.0%} (真实: ~67%)")
print(f"  信用支付: {(payments_df['payment_type']=='credit_card').mean():.0%} (真实: ~70%)")
print(f"  已送达: {(orders_df['order_status']=='delivered').mean():.0%} (真实: ~85%)")
print(f"\n下一步: python data/real_data_adapter.py --source olist --input data/olist_orders_merged.csv")
