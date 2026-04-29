"""
真实数据适配器 — 将外部真实数据集映射为 GrowthBrain 统一 schema

用途:
  当你拿到真实的用户行为数据后, 用这个脚本转换成 GrowthBrain 可识别的格式,
  然后直接跑 CohortAgent / LTVAgent / FunnelAgent 等分析模块。

支持的数据源:
  1. Olist Brazilian E-Commerce (Kaggle)
  2. UCI Online Retail
  3. 任意 CSV (需指定字段映射)

使用:
  python data/real_data_adapter.py --source olist --input ./olist_customers.csv
  python data/real_data_adapter.py --source retail --input ./Online_Retail.csv
  python data/real_data_adapter.py --source custom --input ./my_data.csv --mapping config.json
"""

import argparse
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional


# ============================================================
# GrowthBrain 统一 schema 定义
# ============================================================
GROWTHBRAIN_COLUMNS = [
    "user_id",                 # 唯一用户标识
    "signup_date",             # 注册日期
    "days_since_signup",       # 距今天数
    "channel",                 # 来源渠道
    "user_role",               # 用户角色
    "plan_type",               # 会员类型
    "funnel_stage",            # 漏斗阶段
    "recency_days",            # 距最近活跃天数
    "frequency_sessions",      # 会话次数
    "monetary_spent",          # 总消费金额
    "design_count",            # 核心行为次数 (设计/购买)
    "ai_render_count",         # AI 使用次数 (可映射为高级功能使用)
    "render_blocked_count",    # 被限制/卡住次数
    "discovered_ai_feature",   # 是否使用过高级功能
    "churn_risk_score",        # 流失风险分 (0-100)
    # 可选字段
    "ai_style_transfer_count",
    "ai_lighting_count",
    "template_usage_count",
    "export_count",
    "share_count",
    "avg_session_duration",
    "features_used",
    "export_watermark_seen",
    "first_design_days",
    "render_attempts",
    "paywall_seen_count",
    "paywall_clicked_count",
    "ai_feature_search_count",
    "style_switch_count",
]

FUNNEL_STAGES = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]


def adapt_olist(df_olist: pd.DataFrame, ref_date: Optional[datetime] = None) -> pd.DataFrame:
    """
    Olist Brazilian E-Commerce → GrowthBrain schema

    Olist 字段:
      - customer_unique_id: 用户唯一标识
      - customer_city, customer_state: 城市/州 → 映射为 channel
      - order_purchase_timestamp: 购买时间 → 推断漏斗阶段
      - order_status: 订单状态 → 判断活跃度
      - review_score: 评价分数 → 满意度
      - payment_value: 支付金额 → monetary
      - order_count: 购买次数 → design_count
    """
    if ref_date is None:
        ref_date = datetime.now()

    df = df_olist.copy()

    # 用户维度聚合 (只聚合有订单的用户)
    user_orders = df.groupby("customer_unique_id").agg(
        first_purchase=("order_purchase_timestamp", "min"),
        last_purchase=("order_purchase_timestamp", "max"),
        order_count=("order_id", "nunique"),
        total_spent=("payment_value", "sum"),
        avg_review=("review_score", "mean"),
    ).reset_index()

    # 渠道映射
    cities = df.groupby("customer_unique_id")["customer_city"].first()
    user_orders["channel"] = user_orders["customer_unique_id"].map(cities).apply(
        lambda c: np.random.choice(["自然搜索", "付费广告", "老客推荐"])
    )

    # 计算字段 — 使用数据自身的最大日期作为 ref_date
    # (否则 recency_days 会非常大, 因为 Olist 数据是 2017-2018 年的)
    data_max_date = pd.to_datetime(df["order_purchase_timestamp"]).max()
    # ref_date 为 None 时使用数据日期, 否则用传入的值
    ref_dt = pd.Timestamp(ref_date) if ref_date else data_max_date + pd.Timedelta(days=30)

    user_orders["signup_date"] = pd.to_datetime(user_orders["first_purchase"]).dt.strftime("%Y-%m-%d")
    user_orders["days_since_signup"] = (ref_dt - pd.to_datetime(user_orders["first_purchase"])).dt.days
    user_orders["recency_days"] = (ref_dt - pd.to_datetime(user_orders["last_purchase"])).dt.days.clip(0, 365)

    # 漏斗阶段映射 — 基于订单数 (Olist 电商场景: 下单=核心行为)
    def map_funnel(row):
        oc = row["order_count"]
        if oc == 0:
            return "已注册"
        elif oc == 1:
            return "首次设计"  # 首次购买
        elif oc == 2:
            return "尝试高清渲染"  # 二次购买
        elif oc <= 4:
            return "已活跃"  # 重复购买
        else:
            return "已付费"  # 忠实客户

    user_orders["funnel_stage"] = user_orders.apply(map_funnel, axis=1)

    # 会员类型映射 — 基于累计消费 (Olist 均值 ~112 BRL/单)
    # 映射到酷家乐定价: 免费版 ¥0, 基础 ¥60/月, 高级 ¥99/月, 专业 ¥250/月
    def map_plan(spent):
        if spent < 60:
            return "基础会员"
        elif spent < 200:
            return "高级会员"
        else:
            return "专业会员"

    user_orders["plan_type"] = user_orders["total_spent"].apply(map_plan)

    # 用户角色
    user_orders["user_role"] = "设计师"

    # 生成"已注册但未购买"的模拟用户 (占 ~10%)
    n_registered = max(1, int(len(user_orders) * 0.12))
    registered_ids = [f"REG{i:05d}" for i in range(n_registered)]
    registered_signups = ref_dt - pd.to_timedelta(np.random.randint(30, 180, n_registered), unit='D')
    registered_df = pd.DataFrame({
        "customer_unique_id": registered_ids,
        "signup_date": registered_signups.strftime("%Y-%m-%d"),
        "days_since_signup": np.random.randint(30, 180, n_registered),
        "recency_days": np.random.randint(60, 180, n_registered),
        "channel": np.random.choice(["自然搜索", "付费广告", "社交媒体", "直接访问"], size=n_registered, p=[0.3, 0.3, 0.25, 0.15]),
        "user_role": "设计师",
        "plan_type": "免费版",
        "funnel_stage": "已注册",
        "order_count": 0,
        "total_spent": 0.0,
        "avg_review": 0.0,
    })

    # 生成"已浏览但未购买"的模拟用户 (占 ~15%)
    n_browsed = max(1, int(len(user_orders) * 0.15))
    browsed_ids = [f"BRW{i:05d}" for i in range(n_browsed)]
    browsed_signups = ref_dt - pd.to_timedelta(np.random.randint(14, 90, n_browsed), unit='D')
    browsed_df = pd.DataFrame({
        "customer_unique_id": browsed_ids,
        "signup_date": browsed_signups.strftime("%Y-%m-%d"),
        "days_since_signup": np.random.randint(14, 90, n_browsed),
        "recency_days": np.random.randint(30, 90, n_browsed),
        "channel": np.random.choice(["自然搜索", "付费广告", "社交媒体"], size=n_browsed, p=[0.4, 0.3, 0.3]),
        "user_role": "设计师",
        "plan_type": "免费版",
        "funnel_stage": "已浏览",
        "order_count": 0,
        "total_spent": 0.0,
        "avg_review": 0.0,
    })

    # 合并
    user_agg = pd.concat([user_orders, registered_df, browsed_df], ignore_index=True)

    # AI 功能发现 (有 ≥2 次购买的视为"发现")
    user_agg["discovered_ai_feature"] = user_agg["order_count"] >= 2
    user_agg["ai_render_count"] = user_agg["order_count"].clip(0, 20)
    user_agg["design_count"] = user_agg["order_count"]
    user_agg["avg_review"] = user_agg["avg_review"].fillna(0)

    # 流失风险
    user_agg["churn_risk_score"] = (
        user_agg["recency_days"].clip(0, 180) * 0.4
        + (180 - user_agg["order_count"] * 30).clip(0, 60) * 0.3
        + (5 - user_agg["avg_review"].clip(1, 5)) * 5
    ).clip(0, 100).astype(int)

    # 构建 GrowthBrain DataFrame
    result = pd.DataFrame({
        "user_id": user_agg["customer_unique_id"].str[:8],
        "signup_date": user_agg["signup_date"],
        "days_since_signup": user_agg["days_since_signup"],
        "channel": user_agg["channel"],
        "user_role": user_agg["user_role"],
        "plan_type": user_agg["plan_type"],
        "funnel_stage": user_agg["funnel_stage"],
        "recency_days": user_agg["recency_days"],
        "frequency_sessions": user_agg["order_count"] * 3,
        "monetary_spent": user_agg["total_spent"].round(2),
        "design_count": user_agg["design_count"],
        "ai_render_count": user_agg["ai_render_count"],
        "render_blocked_count": 0,
        "discovered_ai_feature": user_agg["discovered_ai_feature"],
        "churn_risk_score": user_agg["churn_risk_score"],
        "ai_style_transfer_count": 0,
        "ai_lighting_count": 0,
        "template_usage_count": 0,
        "export_count": 0,
        "share_count": 0,
        "avg_session_duration": 30.0,
        "features_used": user_agg["order_count"].clip(0, 20),
        "export_watermark_seen": False,
        "first_design_days": "0",
        "render_attempts": user_agg["order_count"],
        "paywall_seen_count": 0,
        "paywall_clicked_count": 0,
        "ai_feature_search_count": 0,
        "style_switch_count": 0,
    })

    return result


def adapt_retail(df_retail: pd.DataFrame, ref_date: Optional[datetime] = None) -> pd.DataFrame:
    """
    UCI Online Retail → GrowthBrain schema

    UCI Retail 字段:
      - InvoiceNo: 订单号
      - StockCode: 商品编码
      - Description: 商品描述
      - Quantity: 数量
      - InvoiceDate: 购买日期
      - UnitPrice: 单价
      - CustomerID: 用户 ID
      - Country: 国家 → channel
    """
    if ref_date is None:
        ref_date = datetime.now()

    df = df_retail.copy()
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])

    # 清理数据
    df = df.dropna(subset=["CustomerID"])
    df["CustomerID"] = df["CustomerID"].astype(int)
    df = df[df["Quantity"] > 0]

    # 用户维度聚合
    user_agg = df.groupby("CustomerID").agg(
        first_purchase=("InvoiceDate", "min"),
        last_purchase=("InvoiceDate", "max"),
        order_count=("InvoiceNo", "nunique"),
        total_items=("Quantity", "sum"),
        total_spent=("UnitPrice", lambda x: (x * df.loc[x.index, "Quantity"]).sum()),
        countries=("Country", lambda x: x.mode().iloc[0] if len(x) > 0 else "Unknown"),
        avg_items=("Quantity", "mean"),
    ).reset_index()

    # 计算字段
    user_agg["signup_date"] = user_agg["first_purchase"].dt.strftime("%Y-%m-%d")
    user_agg["days_since_signup"] = (ref_date - user_agg["first_purchase"]).dt.days
    user_agg["recency_days"] = (ref_date - user_agg["last_purchase"]).dt.days.clip(0, 365)

    # 漏斗阶段
    def map_funnel(row):
        if row["order_count"] <= 1:
            return "首次设计"
        elif row["order_count"] <= 3:
            return "尝试高清渲染"
        elif row["order_count"] <= 6:
            return "已活跃"
        else:
            return "已付费"

    user_agg["funnel_stage"] = user_agg.apply(map_funnel, axis=1)

    # 会员类型
    def map_plan(spent):
        if spent < 50:
            return "免费版"
        elif spent < 200:
            return "基础会员"
        elif spent < 500:
            return "高级会员"
        else:
            return "专业会员"

    user_agg["plan_type"] = user_agg["total_spent"].apply(map_plan)

    # 渠道 (国家映射)
    country_to_channel = {
        "United Kingdom": "直接访问",
        "France": "自然搜索",
        "Germany": "付费广告",
        "Spain": "设计师社群",
        "Netherlands": "老客推荐",
    }
    user_agg["channel"] = user_agg["countries"].map(country_to_channel).fillna("社交媒体")

    user_agg["user_role"] = "设计师"
    user_agg["discovered_ai_feature"] = user_agg["order_count"] >= 2
    user_agg["ai_render_count"] = user_agg["order_count"].clip(0, 20)
    user_agg["design_count"] = user_agg["order_count"]

    # 流失风险
    user_agg["churn_risk_score"] = (
        user_agg["recency_days"].clip(0, 180) * 0.5
        + (180 - user_agg["order_count"] * 20).clip(0, 60) * 0.3
    ).clip(0, 100).astype(int)

    result = pd.DataFrame({
        "user_id": user_agg["CustomerID"].apply(lambda x: f"U{x:06d}"),
        "signup_date": user_agg["signup_date"],
        "days_since_signup": user_agg["days_since_signup"],
        "channel": user_agg["channel"],
        "user_role": user_agg["user_role"],
        "plan_type": user_agg["plan_type"],
        "funnel_stage": user_agg["funnel_stage"],
        "recency_days": user_agg["recency_days"],
        "frequency_sessions": user_agg["order_count"] * 2,
        "monetary_spent": user_agg["total_spent"].round(2),
        "design_count": user_agg["design_count"],
        "ai_render_count": user_agg["ai_render_count"],
        "render_blocked_count": 0,
        "discovered_ai_feature": user_agg["discovered_ai_feature"],
        "churn_risk_score": user_agg["churn_risk_score"],
        "ai_style_transfer_count": 0,
        "ai_lighting_count": 0,
        "template_usage_count": 0,
        "export_count": 0,
        "share_count": 0,
        "avg_session_duration": 25.0,
        "features_used": user_agg["order_count"].clip(1, 20),
        "export_watermark_seen": False,
        "first_design_days": "0",
        "render_attempts": user_agg["order_count"],
        "paywall_seen_count": 0,
        "paywall_clicked_count": 0,
        "ai_feature_search_count": 0,
        "style_switch_count": 0,
    })

    return result


def adapt_custom(df_custom: pd.DataFrame, mapping: dict) -> pd.DataFrame:
    """
    自定义 CSV → GrowthBrain schema

    mapping: {
      "user_id_col": "customer_id",
      "date_col": "signup_date",
      "channel_col": "source",
      "revenue_col": "total_revenue",
      "activity_col": "purchase_count",
      ...
    }
    """
    df = df_custom.copy()

    # 重命名字段
    rename_map = {v: k for k, v in mapping.items()}
    df = df.rename(columns=rename_map)

    # 确保有必需字段
    required = ["user_id", "signup_date"]
    for col in required:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}. Add mapping for it.")

    df["signup_date"] = pd.to_datetime(df["signup_date"])
    df["days_since_signup"] = (datetime.now() - df["signup_date"]).dt.days
    df["recency_days"] = df.get("recency_days", df["days_since_signup"]).astype(int)

    # 默认值填充
    defaults = {
        "channel": "未知",
        "user_role": "用户",
        "plan_type": "免费版",
        "funnel_stage": "已注册",
        "frequency_sessions": 1,
        "monetary_spent": 0.0,
        "design_count": 0,
        "ai_render_count": 0,
        "render_blocked_count": 0,
        "discovered_ai_feature": False,
        "churn_risk_score": 50,
        "ai_style_transfer_count": 0,
        "ai_lighting_count": 0,
        "template_usage_count": 0,
        "export_count": 0,
        "share_count": 0,
        "avg_session_duration": 30.0,
        "features_used": 1,
        "export_watermark_seen": False,
        "first_design_days": "0",
        "render_attempts": 0,
        "paywall_seen_count": 0,
        "paywall_clicked_count": 0,
        "ai_feature_search_count": 0,
        "style_switch_count": 0,
    }

    for col, default in defaults.items():
        if col not in df.columns:
            df[col] = default

    # 自动推断漏斗阶段 (如果有 monetary_spent 和 design_count)
    if "monetary_spent" in df.columns and "design_count" in df.columns:
        def infer_funnel(row):
            if row["monetary_spent"] > 0 and row["design_count"] >= 5:
                return "已付费"
            elif row["design_count"] >= 3:
                return "已活跃"
            elif row["design_count"] >= 2:
                return "尝试高清渲染"
            elif row["design_count"] >= 1:
                return "首次设计"
            elif row.get("frequency_sessions", 0) > 0:
                return "已浏览"
            else:
                return "已注册"
        df["funnel_stage"] = df.apply(infer_funnel, axis=1)

    return df[GROWTHBRAIN_COLUMNS]


def main():
    parser = argparse.ArgumentParser(description="真实数据适配器")
    parser.add_argument("--source", choices=["olist", "retail", "custom"], required=True)
    parser.add_argument("--input", required=True, help="输入文件路径 (CSV/Excel)")
    parser.add_argument("--output", default="data/real_users_adapted.csv", help="输出文件路径")
    parser.add_argument("--mapping", default=None, help="自定义字段映射 JSON 文件")

    args = parser.parse_args()

    # 读取数据
    if args.input.endswith(".xlsx"):
        df = pd.read_excel(args.input)
    else:
        # 尝试不同编码
        for enc in ["utf-8", "utf-8-sig", "latin1", "cp1252"]:
            try:
                df = pd.read_csv(args.input, encoding=enc)
                break
            except UnicodeDecodeError:
                continue

    print(f"读取数据: {args.input}")
    print(f"  行数: {len(df)}, 列数: {len(df.columns)}")
    print(f"  列名: {df.columns.tolist()[:10]}...")

    # 转换
    if args.source == "olist":
        result = adapt_olist(df)
    elif args.source == "retail":
        result = adapt_retail(df)
    elif args.source == "custom":
        mapping = {}
        if args.mapping:
            import json
            with open(args.mapping) as f:
                mapping = json.load(f)
        result = adapt_custom(df, mapping)

    # 保存
    result.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"\n转换完成: {args.output}")
    print(f"  用户数: {len(result)}")
    print(f"  漏斗分布: {dict(result['funnel_stage'].value_counts())}")
    print(f"  会员分布: {dict(result['plan_type'].value_counts())}")
    print(f"\n下一步: 将 {args.output} 加载到 GrowthBrain dashboard 即可运行分析")


if __name__ == "__main__":
    main()
