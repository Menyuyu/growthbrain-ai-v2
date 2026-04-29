"""
生成酷家乐 AI 设计工具用户模拟数据
覆盖完整的用户生命周期行为，重点模拟 AI 功能发现与转化的业务场景。

v2.1 — 业务场景对齐版
核心改动：
  - 新增 user_role（设计师/业主），行为模式差异化
  - 渠道差异注入（设计师社群 vs 自然搜索等）
  - 关键行为断层（设计完成但未渲染、渲染被质量卡住等）
  - 新增渲染卡点字段（render_attempts, render_blocked_count, export_watermark_seen）
  - 时间维度体现"注册3天黄金窗口"

漏斗阶段: 已注册 → 已浏览 → 首次设计 → 尝试高清渲染 → 已活跃 → 已付费
核心瓶颈: 首次设计 → 尝试高清渲染，转化率 18%（行业基准 28%）
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

np.random.seed(42)

n_users = 1500
today = datetime(2026, 4, 22)

# 用户ID
user_ids = [f"U{i:04d}" for i in range(1, n_users + 1)]

# 注册日期（过去90天内）
signup_dates = [today - timedelta(days=int(d)) for d in np.random.uniform(1, 90, n_users)]

# 渠道（酷家乐真实渠道分布）
channels = np.random.choice(
    ["设计师社群", "自然搜索", "付费广告", "老客推荐", "社交媒体", "直接访问"],
    size=n_users, p=[0.25, 0.25, 0.20, 0.15, 0.10, 0.05]
)


# ============================================================
# 用户角色分层（设计师 60% / 业主 40%，受渠道影响）
# ============================================================
CHANNEL_DESIGNER_RATIO = {
    "设计师社群": 0.75,   # 75% 设计师
    "自然搜索": 0.40,   # 40% 设计师（业主偏多）
    "付费广告": 0.55,   # 混合
    "老客推荐": 0.60,   # 设计师偏多
    "社交媒体": 0.30,   # 业主为主
    "直接访问": 0.50,   # 混合（回头客）
}

user_roles = []
for ch in channels:
    ratio = CHANNEL_DESIGNER_RATIO[ch]
    user_roles.append("设计师" if np.random.random() < ratio else "业主")

user_roles = np.array(user_roles)

# 会员类型（受角色影响：设计师更可能付费）
def generate_plan_type(role):
    if role == "设计师":
        return np.random.choice(
            ["免费版", "基础会员", "高级会员", "专业会员"],
            p=[0.45, 0.30, 0.18, 0.07]
        )
    else:  # 业主
        return np.random.choice(
            ["免费版", "基础会员", "高级会员", "专业会员"],
            p=[0.70, 0.18, 0.10, 0.02]
        )

plan_types = np.array([generate_plan_type(r) for r in user_roles])


# ============================================================
# 漏斗阶段生成（受角色 + 会员类型联合影响）
# ============================================================
STAGE_PROBS = {
    # (role, plan_type) -> probabilities for stages
    ("设计师", "免费版"):   [0.05, 0.10, 0.35, 0.15, 0.25, 0.10],
    ("设计师", "基础会员"): [0.01, 0.03, 0.10, 0.16, 0.30, 0.40],
    ("设计师", "高级会员"): [0.01, 0.02, 0.05, 0.08, 0.27, 0.57],
    ("设计师", "专业会员"): [0.00, 0.01, 0.04, 0.05, 0.20, 0.70],
    ("业主", "免费版"):     [0.12, 0.18, 0.42, 0.06, 0.12, 0.10],
    ("业主", "基础会员"):   [0.03, 0.08, 0.18, 0.12, 0.25, 0.34],
    ("业主", "高级会员"):   [0.02, 0.03, 0.08, 0.10, 0.32, 0.45],
    ("业主", "专业会员"):   [0.01, 0.02, 0.05, 0.05, 0.22, 0.65],
}

STAGES = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]

def get_stage_level(stage):
    order = {"已注册": 0, "已浏览": 1, "首次设计": 2, "尝试高清渲染": 3, "已活跃": 4, "已付费": 5}
    return order.get(stage, 0)

funnel_stages = []
for role, plan in zip(user_roles, plan_types):
    probs = STAGE_PROBS[(role, plan)]
    funnel_stages.append(np.random.choice(STAGES, p=probs))


# ============================================================
# 设计数量（核心：设计师 >> 业主）
# ============================================================
def generate_design_count(stage, role, plan):
    level = get_stage_level(stage)
    if level == 0:
        return 0
    elif level == 1:
        return np.random.randint(0, 2)

    if role == "设计师":
        # 设计师接项目，设计数高
        if level == 2:
            return np.random.randint(1, 8)
        elif level == 3:
            return np.random.randint(5, 20)
        elif level == 4:
            return np.random.randint(10, 40)
        else:  # 已付费
            return np.random.randint(20, 80)
    else:  # 业主
        # 业主自己家装修，设计数低
        if level == 2:
            return np.random.randint(1, 4)
        elif level == 3:
            return np.random.randint(2, 8)
        elif level == 4:
            return np.random.randint(3, 15)
        else:  # 已付费
            return np.random.randint(5, 25)

design_counts = [generate_design_count(s, r, p) for s, r, p in zip(funnel_stages, user_roles, plan_types)]


# ============================================================
# AI 渲染次数（设计师高频，业主低频）
# ============================================================
def generate_ai_render_count(stage, design_count, role, plan):
    level = get_stage_level(stage)
    if level <= 2:
        return 0
    elif level == 3:
        # 刚用过AI渲染，设计师会多试几次
        if role == "设计师":
            return np.random.randint(2, 6)
        else:
            return np.random.randint(1, 3)
    elif level == 4:
        # 已活跃用户
        if role == "设计师":
            return min(design_count, max(2, int(design_count * np.random.uniform(0.3, 0.7))))
        else:
            return min(design_count, max(1, int(design_count * np.random.uniform(0.1, 0.3))))
    else:  # 已付费
        if role == "设计师":
            return min(design_count, max(5, int(design_count * np.random.uniform(0.5, 0.9))))
        else:
            return min(design_count, max(2, int(design_count * np.random.uniform(0.2, 0.5))))

ai_render_counts = [
    generate_ai_render_count(s, d, r, p)
    for s, d, r, p in zip(funnel_stages, design_counts, user_roles, plan_types)
]


# ============================================================
# 渲染尝试总次数（含失败/被拦截）
# ============================================================
def generate_render_attempts(ai_render_count, plan, stage):
    level = get_stage_level(stage)
    if level <= 2:
        return 0
    if plan == "免费版":
        # 免费版用户会多次尝试但被限制
        return ai_render_count + np.random.randint(1, 5)
    else:
        return ai_render_count + np.random.randint(0, 2)

render_attempts_list = [
    generate_render_attempts(a, p, s)
    for a, p, s in zip(ai_render_counts, plan_types, funnel_stages)
]


# ============================================================
# 渲染被拦截次数（质量/配额限制）
# ============================================================
def generate_render_blocked(stage, role, plan, design_count, ai_render_count):
    level = get_stage_level(stage)
    if level <= 2 or plan in ["高级会员", "专业会员"]:
        return 0
    if plan == "基础会员":
        # 基础会员有308次/月额度，一般不会被卡，偶尔被高清质量卡
        if np.random.random() < 0.15:
            return np.random.randint(1, 3)
        return 0
    else:  # 免费版
        # 免费版1K低清+水印，核心卡点
        if role == "设计师" and design_count >= 3:
            # 设计师且活跃，高概率被卡
            return np.random.randint(3, 12)
        elif role == "设计师" and design_count >= 1:
            return np.random.randint(1, 6)
        elif design_count >= 3:
            return np.random.randint(2, 8)
        elif np.random.random() < 0.4:
            return np.random.randint(1, 3)
        return 0

render_blocked_list = [
    generate_render_blocked(s, r, p, d, a)
    for s, r, p, d, a in zip(funnel_stages, user_roles, plan_types, design_counts, ai_render_counts)
]


# ============================================================
# AI 风格迁移 / 灯光优化 / 模板使用
# ============================================================
def generate_ai_style_count(stage, ai_render, role):
    level = get_stage_level(stage)
    if level <= 2:
        return 0
    if role == "设计师":
        return max(0, int(ai_render * np.random.uniform(0.15, 0.5)))
    else:
        return max(0, int(ai_render * np.random.uniform(0.05, 0.25)))

ai_style_counts = [generate_ai_style_count(s, a, r) for s, a, r in zip(funnel_stages, ai_render_counts, user_roles)]


def generate_ai_lighting_count(stage, ai_render, role):
    level = get_stage_level(stage)
    if level <= 2:
        return 0
    if role == "设计师":
        return max(0, int(ai_render * np.random.uniform(0.10, 0.35)))
    else:
        return max(0, int(ai_render * np.random.uniform(0.03, 0.15)))

ai_lighting_counts = [generate_ai_lighting_count(s, a, r) for s, a, r in zip(funnel_stages, ai_render_counts, user_roles)]


def generate_template_usage(stage, design_count, role):
    level = get_stage_level(stage)
    if level <= 1:
        return 0
    if role == "设计师":
        return max(0, int(design_count * np.random.uniform(0.1, 0.4)))
    else:
        return max(0, int(design_count * np.random.uniform(0.3, 0.7)))

template_usages = [generate_template_usage(s, d, r) for s, d, r in zip(funnel_stages, design_counts, user_roles)]


# ============================================================
# 导出次数（免费版有明确上限 ≤3，且会看到水印）
# ============================================================
def generate_export_count(stage, design_count, plan, role):
    level = get_stage_level(stage)
    if level <= 1:
        return 0
    if plan in ["高级会员", "专业会员"]:
        return max(0, int(design_count * np.random.uniform(0.4, 0.9)))
    elif plan == "基础会员":
        return max(0, int(design_count * np.random.uniform(0.3, 0.7)))
    else:  # 免费版
        return min(3, max(0, int(design_count * np.random.uniform(0.2, 0.5))))

export_counts = [
    generate_export_count(s, d, p, r)
    for s, d, p, r in zip(funnel_stages, design_counts, plan_types, user_roles)
]


# ============================================================
# 是否看到过水印导出
# ============================================================
def generate_watermark_seen(export_count, plan, design_count):
    if plan != "免费版":
        return False
    if export_count >= 1 and design_count >= 1:
        return True
    return np.random.random() < 0.15  # 少量可能通过其他方式看到

export_watermark_seen = [
    generate_watermark_seen(e, p, d)
    for e, p, d in zip(export_counts, plan_types, design_counts)
]


# ============================================================
# 分享次数 / 会话数 / 时长 / 功能数
# ============================================================
share_counts = [max(0, int(d * np.random.uniform(0.05, 0.25))) for d in design_counts]
session_counts = [max(1, int(d * np.random.uniform(0.5, 1.5))) if d > 0 else 0 for d in design_counts]
session_durations = [round(np.random.uniform(5, 60), 1) if sc > 0 else 0 for sc in session_counts]
features_used = [min(20, max(1, int(dc * np.random.uniform(0.3, 1.5)))) for dc in design_counts]


# ============================================================
# 最近活跃天数（体现"注册3天内是黄金窗口"）
# ============================================================
def generate_recency(stage, role, plan, signup_date):
    level = get_stage_level(stage)
    if level <= 1:
        # 未使用用户：业主更极端（要么近期刚注册，要么早就忘了）
        if role == "业主":
            return np.random.choice([np.random.randint(60, 90), np.random.randint(1, 7)], p=[0.7, 0.3])
        else:
            return np.random.randint(30, 90)
    elif level == 2:
        # 首次设计：如果注册3天内完成，是黄金窗口
        days_since_signup = (today - signup_date).days
        if np.random.random() < 0.4:  # 40%用户在3天内完成首设
            return max(0, days_since_signup - np.random.randint(1, 4))
        else:
            return np.random.randint(7, 45)
    elif level == 3:
        return np.random.randint(3, 21)
    else:
        return np.random.randint(0, 10)

recency = [generate_recency(s, r, p, sd) for s, r, p, sd in zip(funnel_stages, user_roles, plan_types, signup_dates)]


# ============================================================
# 注册后完成第一个设计的天数
# ============================================================
def generate_first_design_days(stage, signup_date, role):
    level = get_stage_level(stage)
    if level <= 1:
        return ""  # 未使用
    days_since_signup = (today - signup_date).days
    if level == 2:
        # 首设完成时间：设计师更快
        if role == "设计师":
            first_day = np.random.randint(0, min(7, days_since_signup))
        else:
            first_day = np.random.randint(0, min(14, days_since_signup))
    elif level == 3:
        if role == "设计师":
            first_day = np.random.randint(0, min(5, days_since_signup))
        else:
            first_day = np.random.randint(0, min(10, days_since_signup))
    else:
        if role == "设计师":
            first_day = np.random.randint(0, min(3, days_since_signup))
        else:
            first_day = np.random.randint(0, min(7, days_since_signup))
    return str(first_day)

first_design_days = [
    generate_first_design_days(s, sd, r)
    for s, sd, r in zip(funnel_stages, signup_dates, user_roles)
]


# ============================================================
# AI功能发现
# ============================================================
def generate_discovered_ai(stage, design_count, role):
    level = get_stage_level(stage)
    if level <= 1:
        return False
    if level == 2:
        # 首次设计阶段，部分用户还没发现AI
        if design_count >= 3 and np.random.random() < 0.35:
            return True
        return False
    elif level == 3:
        return True  # 体验过渲染的必然发现了
    else:
        return np.random.choice([True, False], p=[0.95, 0.05])

discovered_ai = [
    generate_discovered_ai(s, d, r)
    for s, d, r in zip(funnel_stages, design_counts, user_roles)
]


# 首次AI交互日期
def generate_first_ai_date(stage, signup_date, today, first_design_days_str):
    level = get_stage_level(stage)
    if level <= 2:
        return ""
    if first_design_days_str:
        try:
            first_design_day = int(first_design_days_str)
            days_after = first_design_day + np.random.randint(0, 5)
        except ValueError:
            days_after = np.random.randint(1, 10)
    else:
        days_after = np.random.randint(1, 10)

    ai_date = signup_date + timedelta(days=days_after)
    return ai_date.strftime("%Y-%m-%d") if ai_date <= today else today.strftime("%Y-%m-%d")

first_ai_dates = [
    generate_first_ai_date(s, sd, today, fd)
    for s, sd, fd in zip(funnel_stages, signup_dates, first_design_days)
]


# AI功能满意度
def generate_ai_satisfaction(stage, role, plan):
    level = get_stage_level(stage)
    if level <= 2:
        return 0
    # 设计师对质量要求更高，免费版满意度更低
    if plan == "免费版":
        if role == "设计师":
            return np.random.choice([1, 2, 3, 4, 5], p=[0.10, 0.20, 0.35, 0.25, 0.10])
        else:
            return np.random.choice([1, 2, 3, 4, 5], p=[0.05, 0.10, 0.30, 0.35, 0.20])
    else:
        return np.random.choice([1, 2, 3, 4, 5], p=[0.02, 0.05, 0.18, 0.40, 0.35])

ai_satisfactions = [
    generate_ai_satisfaction(s, r, p)
    for s, r, p in zip(funnel_stages, user_roles, plan_types)
]


# 试用起止日期
def generate_trial_dates(plan, signup_date):
    if plan == "基础会员":
        start = signup_date + timedelta(days=np.random.randint(1, 7))
        end = start + timedelta(days=7)
        return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")
    return "", ""

trial_start_list, trial_end_list = [], []
for p, sd in zip(plan_types, signup_dates):
    s, e = generate_trial_dates(p, sd)
    trial_start_list.append(s)
    trial_end_list.append(e)


# 付费墙交互
def generate_paywall_interaction(stage, plan, role):
    level = get_stage_level(stage)
    if level <= 2 or plan in ["高级会员", "专业会员"]:
        return 0, 0
    if plan == "基础会员":
        # 基础会员已付费，偶尔看到高级/专业推荐
        seen = np.random.randint(0, 3)
        clicked = np.random.randint(0, max(1, int(seen * 0.2)))
        return seen, clicked
    else:  # 免费版
        if role == "设计师":
            seen = np.random.randint(2, 10)
            clicked = np.random.randint(0, max(1, int(seen * 0.5)))
        else:
            seen = np.random.randint(1, 6)
            clicked = np.random.randint(0, max(1, int(seen * 0.25)))
        return seen, clicked

paywall_interactions = [
    generate_paywall_interaction(s, p, r)
    for s, p, r in zip(funnel_stages, plan_types, user_roles)
]
paywall_seen = [x[0] for x in paywall_interactions]
paywall_clicked = [x[1] for x in paywall_interactions]


# AI功能搜索次数（截流信号）
def generate_ai_feature_search(stage, design_count, discovered_ai, role):
    level = get_stage_level(stage)
    if level <= 1:
        return 0
    if discovered_ai:
        return 0
    # 未发现的"设计活跃"用户会主动搜索
    if level >= 2 and design_count >= 3 and np.random.random() < 0.18:
        return np.random.randint(1, 4)
    return 0

ai_feature_search_counts = [
    generate_ai_feature_search(s, d, disc, r)
    for s, d, disc, r in zip(funnel_stages, design_counts, discovered_ai, user_roles)
]


# 风格切换次数
def generate_style_switch_count(stage, design_count, role):
    level = get_stage_level(stage)
    if level <= 1:
        return 0
    if role == "设计师" and design_count >= 5 and np.random.random() < 0.25:
        return np.random.randint(5, 15)
    elif design_count >= 3 and np.random.random() < 0.15:
        return np.random.randint(2, 8)
    return np.random.randint(0, 3)

style_switch_counts = [
    generate_style_switch_count(s, d, r)
    for s, d, r in zip(funnel_stages, design_counts, user_roles)
]


# 总消费金额
def generate_monetary(stage, plan):
    level = get_stage_level(stage)
    if level < 5:
        return 0.0
    if plan == "基础会员":
        return round(np.random.uniform(48, 120), 2)
    elif plan == "高级会员":
        return round(np.random.uniform(79, 198), 2)
    else:
        return round(np.random.uniform(200, 750), 2)

monetary = [generate_monetary(s, p) for s, p in zip(funnel_stages, plan_types)]


# ============================================================
# 构建 DataFrame
# ============================================================
days_since_signup = [(today - sd).days for sd in signup_dates]
has_completed_core = [dc > 0 for dc in design_counts]
email_opened = np.random.choice([True, False], size=n_users, p=[0.32, 0.68])

def calculate_churn_risk(recency_days, stage, design_count, role):
    level = get_stage_level(stage)
    score = (5 - level) * 15
    score += min(recency_days, 60) * 0.5
    if design_count == 0:
        score += 20
    # 业主流失风险更高（一次性需求）
    if role == "业主" and level <= 3:
        score += 10
    return min(100, max(0, int(score)))

churn_risks = [
    calculate_churn_risk(r, s, d, role)
    for r, s, d, role in zip(recency, funnel_stages, design_counts, user_roles)
]

df = pd.DataFrame({
    "user_id": user_ids,
    "signup_date": [d.strftime("%Y-%m-%d") for d in signup_dates],
    "channel": channels,
    "user_role": user_roles,
    "plan_type": plan_types,
    "funnel_stage": funnel_stages,
    "recency_days": recency,
    "frequency_sessions": session_counts,
    "monetary_spent": monetary,
    "design_count": design_counts,
    "ai_render_count": ai_render_counts,
    "ai_style_transfer_count": ai_style_counts,
    "ai_lighting_count": ai_lighting_counts,
    "template_usage_count": template_usages,
    "export_count": export_counts,
    "share_count": share_counts,
    "avg_session_duration": session_durations,
    "features_used": features_used,
    "trial_start_date": trial_start_list,
    "trial_end_date": trial_end_list,
    "discovered_ai_feature": discovered_ai,
    "first_ai_interaction_date": first_ai_dates,
    "ai_feature_satisfaction": ai_satisfactions,
    "paywall_seen_count": paywall_seen,
    "paywall_clicked_count": paywall_clicked,
    "pro_feature_blocked_count": render_blocked_list,
    "ai_feature_search_count": ai_feature_search_counts,
    "style_switch_count": style_switch_counts,
    "days_since_signup": days_since_signup,
    "has_completed_core_action": has_completed_core,
    "email_opened_last_campaign": email_opened,
    "churn_risk_score": churn_risks,
    # --- 新增字段 v2.1 ---
    "render_attempts": render_attempts_list,
    "render_blocked_count": render_blocked_list,
    "export_watermark_seen": export_watermark_seen,
    "first_design_days": first_design_days,
})

# 保存
df.to_csv("data/mock_users_kujiale.csv", index=False, encoding="utf-8-sig")
print(f"已生成 {len(df)} 条酷家乐用户数据 -> data/mock_users_kujiale.csv")
print(f"\n用户角色分布:")
print(df["user_role"].value_counts())
print(f"\n角色 × 会员类型:")
print(pd.crosstab(df["user_role"], df["plan_type"]))
print(f"\n漏斗分布:")
print(df["funnel_stage"].value_counts().sort_index())
print(f"\n渠道分布:")
print(df["channel"].value_counts())
print(f"\nAI功能发现率: {df['discovered_ai_feature'].mean():.1%}")
print(f"\n设计师 design_count 中位数: {df[df['user_role']=='设计师']['design_count'].median()}")
print(f"业主 design_count 中位数: {df[df['user_role']=='业主']['design_count'].median()}")
print(f"\n免费版设计师 export_count>=3 比例: {df[(df['user_role']=='设计师') & (df['plan_type']=='免费版') & (df['export_count']>=3)].shape[0] / df[(df['user_role']=='设计师') & (df['plan_type']=='免费版')].shape[0]:.1%}")
print(f"\ndesign_count>=10 的免费版用户中 watermark_seen 比例: {df[(df['design_count']>=10) & (df['plan_type']=='免费版') & (df['export_watermark_seen']==True)].shape[0] / df[(df['design_count']>=10) & (df['plan_type']=='免费版')].shape[0]:.1%}")
print(f"\n新增字段: render_attempts, render_blocked_count, export_watermark_seen, first_design_days")
