"""
GrowthBrain AI - 酷家乐 AI 会员增长引擎
识别信号 → 推荐策略 → 生成内容 → A/B验证 → 沉淀经验
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import html
import json
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Microsoft JhengHei']
plt.rcParams['axes.unicode_minus'] = False

from core.llm_client import API_CONFIGS
from core.orchestrator import GrowthOrchestrator
from core.logger import get_logger
from core.data_models import (
    GrowthCycle, FunnelResult, SegmentResult,
    StrategyResult, ContentResult, Variant, ABResult,
)

logger = get_logger("app")

# ========== 页面配置 ==========
st.set_page_config(
    page_title="GrowthBrain AI - 酷家乐AI会员增长引擎",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ========== 全局 CSS ==========
st.markdown("""
<style>
    /* 隐藏 Streamlit 底部装饰 */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* 自定义卡片样式 */
    .card {
        background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
        border: 1px solid #e9ecef;
        border-radius: 12px;
        padding: 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        margin-bottom: 16px;
    }
    .card-header {
        font-size: 14px;
        color: #6c757d;
        text-transform: uppercase;
        letter-spacing: 1px;
        margin-bottom: 8px;
    }
    .card-value {
        font-size: 28px;
        font-weight: 700;
        color: #1a1a2e;
    }
    .card-sub {
        font-size: 13px;
        color: #868e96;
        margin-top: 4px;
    }
    .metric-green { color: #2ecc71; }
    .metric-blue { color: #3498db; }
    .metric-red { color: #e74c3c; }
    .metric-orange { color: #f39c12; }

    /* 步骤标签 */
    .step-nav {
        display: flex;
        gap: 4px;
        flex-wrap: wrap;
        margin-bottom: 20px;
    }
    .step-nav .step {
        padding: 8px 16px;
        border-radius: 20px;
        font-size: 13px;
        font-weight: 500;
        cursor: pointer;
        border: 2px solid #e9ecef;
        background: #fff;
        color: #868e96;
    }
    .step-nav .step.active {
        background: #3498db;
        color: #fff;
        border-color: #3498db;
    }
    .step-nav .step.done {
        background: #e8f8e8;
        color: #2ecc71;
        border-color: #2ecc71;
    }

    /* 演示模式横幅 */
    .demo-banner {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 12px 20px;
        border-radius: 10px;
        margin-bottom: 20px;
        font-size: 14px;
    }

    /* 获胜卡片 */
    .winner-card {
        background: linear-gradient(135deg, #e8f8e8 0%, #f0fff0 100%);
        border: 2px solid #2ecc71;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
    }

    /* 痛点卡片 */
    .pain-card {
        border-left: 4px solid #e74c3c;
        padding: 12px 16px;
        border-radius: 0 8px 8px 0;
        background: #fff5f5;
    }

    /* 增长方案卡片 */
    .proposal-card {
        background: linear-gradient(135deg, #e8f8e8 0%, #d4efdf 100%);
        border: 2px solid #2ecc71;
        border-radius: 12px;
        padding: 20px;
    }

    /* 内容变体卡片 */
    .variant-card {
        border: 1px solid #e9ecef;
        border-radius: 10px;
        padding: 16px;
        height: 100%;
        background: #fff;
    }

    /* 架构流程图 */
    .flow-step {
        text-align: center;
        padding: 12px 8px;
        border-radius: 10px;
        background: #f8f9fa;
        border: 1px solid #e9ecef;
    }
    .flow-arrow {
        text-align: center;
        font-size: 24px;
        color: #3498db;
        padding-top: 16px;
    }
</style>
""", unsafe_allow_html=True)

# ========== 实时演示工具函数 ==========

# ---------- 模拟实时信号看板 ----------

def _simulate_realtime_signals(df: pd.DataFrame, n_events: int = 10) -> list:
    """
    基于现有用户数据，模拟"刚刚发生"的行为事件。
    不需要真实 Kafka 流，仅用于演示"系统此刻会怎么反应"。

    关键：从每种信号类型中取 Top 用户，确保展示多样化。
    """
    from agents.opportunity_agent import OpportunityAgent

    agent = OpportunityAgent()
    opportunities = agent.scan(df)
    if not opportunities:
        return []

    # 从每种信号类型中各取 Top 用户，确保多样性
    by_signal = {}
    for opp in opportunities:
        sig = opp["signal"]
        if sig not in by_signal:
            by_signal[sig] = []
        by_signal[sig].append(opp)

    # 按优先级顺序选取：极高意图信号优先，每种信号取1-2个
    priority_order = ["ai_feature_search", "style_switch_frequent", "pro_feature_blocked",
                      "render_blocked", "active_no_ai", "export_low_repeated",
                      "new_user_first_design", "competitor_comparison", "lighting_adjust_long"]

    events = []
    for sig_key in priority_order:
        if sig_key in by_signal:
            take = 2 if len(events) + 2 <= n_events else max(0, n_events - len(events))
            for opp in by_signal[sig_key][:take]:
                events.append(opp)
        if len(events) >= n_events:
            break

    # 分配时间标签
    time_labels = ["刚刚", "30秒前", "1分钟前", "1分钟前", "2分钟前",
                   "2分钟前", "3分钟前", "3分钟前", "4分钟前", "5分钟前"]
    for i, evt in enumerate(events[:n_events]):
        evt["time"] = time_labels[i] if i < len(time_labels) else f"{i}分钟前"

    return events[:n_events]


def _intent_color(level: str) -> str:
    return {"极高": "#e74c3c", "高": "#f39c12", "中": "#3498db", "低": "#95a5a6"}.get(level, "#95a5a6")


def _render_realtime_signal_board(df: pd.DataFrame):
    """渲染模拟实时信号看板"""
    events = _simulate_realtime_signals(df)
    if not events:
        return

    # 估算转化
    intent_weights = {"极高": 0.35, "高": 0.25, "中": 0.15, "低": 0.05}
    est_conv = round(sum(intent_weights.get(e["intent_level"], 0.1) for e in events))

    st.markdown("""
<style>
    .signal-event {
        background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
        border: 1px solid #e9ecef;
        border-left: 4px solid #3498db;
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 8px;
        transition: all 0.3s ease;
    }
    .signal-event:hover {
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        transform: translateY(-1px);
    }
    .signal-event.极高 { border-left-color: #e74c3c; }
    .signal-event.高 { border-left-color: #f39c12; }
    .signal-event.中 { border-left-color: #3498db; }
    .signal-time {
        font-size: 11px;
        color: #868e96;
        font-weight: 600;
    }
    .signal-user {
        font-size: 13px;
        font-weight: 700;
        color: #1a1a2e;
    }
    .signal-badge {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 10px;
        font-size: 11px;
        font-weight: 600;
        color: #fff;
    }
    .signal-badge.极高 { background: #e74c3c; }
    .signal-badge.高 { background: #f39c12; }
    .signal-badge.中 { background: #3498db; }
    .signal-recommend {
        font-size: 13px;
        color: #2ecc71;
        font-weight: 600;
        margin-top: 4px;
    }
    .signal-detail {
        font-size: 12px;
        color: #868e96;
        margin-top: 2px;
    }
    .pulse-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #2ecc71;
        margin-right: 6px;
        animation: pulse 1.5s ease-in-out infinite;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.5; transform: scale(1.3); }
    }
</style>
""", unsafe_allow_html=True)

    st.markdown("### 🔴 实时信号看板")
    st.caption('<span class="pulse-dot"></span>模拟接入实时行为流 · 最近 5 分钟识别到的转化信号', unsafe_allow_html=True)

    cols = st.columns([3, 1])
    with cols[0]:
        for evt in events:
            intent = evt["intent_level"]
            st.markdown(f"""
<div class="signal-event {intent}">
    <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
        <span class="signal-time">{evt['time']}</span>
        <span class="signal-user">{evt['user_id']}</span>
        <span class="signal-badge {intent}">{evt['intent_level']}</span>
        <span style="font-size:13px; font-weight:600; color:#1a1a2e;">{evt['signal_name']}</span>
    </div>
    <div class="signal-detail">{evt['signal_detail']}</div>
    <div class="signal-recommend">→ 建议: {evt['recommended_action']}</div>
</div>
""", unsafe_allow_html=True)

    with cols[1]:
        st.markdown(f"""
<div class="card" style="text-align:center; border-left: 4px solid #2ecc71;">
    <div class="card-header">信号摘要</div>
    <div class="card-value metric-green">{len(events)}</div>
    <div class="card-sub">高转化信号</div>
    <hr style="border:none;border-top:1px solid #e9ecef;margin:8px 0">
    <div class="card-value" style="font-size:20px; color:#f39c12;">~{est_conv}</div>
    <div class="card-sub">预计可转化</div>
</div>
""", unsafe_allow_html=True)

        # 信号分布
        by_signal = {}
        for evt in events:
            by_signal[evt["signal_name"]] = by_signal.get(evt["signal_name"], 0) + 1
        st.markdown('<div style="font-size:13px; font-weight:600; margin:12px 0 8px;">信号分布</div>', unsafe_allow_html=True)
        for sig, cnt in sorted(by_signal.items(), key=lambda x: -x[1]):
            st.markdown(f'<div style="font-size:12px; padding:2px 0; display:flex; justify-content:space-between;"><span>{sig}</span><span style="font-weight:600; color:#3498db;">{cnt}</span></div>', unsafe_allow_html=True)

        # 意图强度分布
        by_intent = {}
        for evt in events:
            by_intent[evt["intent_level"]] = by_intent.get(evt["intent_level"], 0) + 1
        st.markdown('<div style="font-size:13px; font-weight:600; margin:12px 0 8px;">意图强度</div>', unsafe_allow_html=True)
        for level in ["极高", "高", "中", "低"]:
            if level in by_intent:
                st.markdown(f'<div style="font-size:12px; padding:2px 0; display:flex; justify-content:space-between;"><span style="color:{_intent_color(level)};">● {level}</span><span style="font-weight:600;">{by_intent[level]}</span></div>', unsafe_allow_html=True)


# ---------- 压力测试工作台：数据工厂 ----------

def _wb_make_df(n=200, noise=0.0, missing_cols=None, scenario="normal"):
    """生成测试数据，支持难度参数"""
    import numpy as np
    import pandas as pd
    np.random.seed(42)
    if scenario == "empty":
        return pd.DataFrame(columns=["user_id","funnel_stage","churn_risk_score","monetary_spent","design_count","frequency_sessions"])
    if scenario == "single":
        return pd.DataFrame({"user_id":["u1"],"funnel_stage":["已注册"],"churn_risk_score":[80],"monetary_spent":[0.0],"design_count":[0],"frequency_sessions":[1]})
    if scenario == "same_stage":
        df = pd.DataFrame({
            "user_id": [f"u{i}" for i in range(n)],
            "funnel_stage": ["已注册"] * n,
            "churn_risk_score": np.random.randint(10, 90, n),
            "monetary_spent": np.random.uniform(0, 500, n).round(2),
            "design_count": np.random.randint(0, 30, n),
            "frequency_sessions": np.random.randint(1, 50, n),
        })
    else:  # normal
        n = max(n, 5)
        n_registered = max(int(n * 0.25), 1)
        n_browsed = max(int(n * 20), 1)
        n_first_design = max(int(n * 0.15), 1)
        n_render = max(int(n * 0.10), 1)
        n_active = max(int(n * 0.12), 1)
        n_paid = n - n_registered - n_browsed - n_first_design - n_render - n_active
        if n_paid < 0:
            n_paid = 1
        df = pd.DataFrame({
            "user_id": [f"u{i}" for i in range(n)],
            "funnel_stage": (["已注册"]*n_registered + ["已浏览"]*n_browsed +
                           ["首次设计"]*n_first_design + ["尝试高清渲染"]*n_render +
                           ["已活跃"]*n_active + ["已付费"]*n_paid),
            "churn_risk_score": np.random.randint(10, 90, n),
            "monetary_spent": np.random.uniform(0, 500, n).round(2),
            "design_count": np.random.randint(0, 30, n),
            "frequency_sessions": np.random.randint(1, 50, n),
        })
    # 注入噪声
    if noise > 0 and "churn_risk_score" in df.columns and len(df) > 0:
        df["churn_risk_score"] = (df["churn_risk_score"] + int(noise * 80)).clip(0, 150)
    # 删除缺失列
    if missing_cols:
        df = df.drop(columns=[c for c in missing_cols if c in df.columns], errors="ignore")
    return df


# ---------- 压力测试工作台：测试运行器 ----------

def _wb_test_funnel(scenarios, data_size, noise, missing_cols):
    """运行 FunnelAgent 测试"""
    import pandas as pd
    from agents.funnel_agent import FunnelAgent
    agent = FunnelAgent()
    results = {}

    # normal_data
    if "normal_data" in scenarios:
        try:
            df = _wb_make_df(n=data_size, noise=noise, missing_cols=missing_cols, scenario="normal")
            r = agent.analyze_from_data(df)
            max_s = 25
            score = 0
            if r.problem_stage and isinstance(r.problem_stage, str):
                score += 15
            if r.leak_rate is not None and isinstance(r.leak_rate, (int, float)):
                score += 10
            results["normal_data"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                      "detail": f"问题环节={r.problem_stage}, 流失率={r.leak_rate}%"}
        except Exception as e:
            results["normal_data"] = {"score": 0, "max": 25, "pass": False, "detail": str(e)[:60]}

    # single_user
    if "single_user" in scenarios:
        try:
            df = _wb_make_df(scenario="single")
            r = agent.analyze_from_data(df)
            max_s = 15
            score = 15 if r.problem_stage is not None else 5
            results["single_user"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                      "detail": f"问题环节={r.problem_stage}"}
        except Exception as e:
            results["single_user"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    # empty_data
    if "empty_data" in scenarios:
        try:
            df = _wb_make_df(scenario="empty")
            r = agent.analyze_from_data(df)
            max_s = 15
            score = 15 if r.problem_stage is not None else 0
            results["empty_data"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                     "detail": f"问题环节={r.problem_stage}"}
        except Exception as e:
            results["empty_data"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    # same_stage
    if "same_stage" in scenarios:
        try:
            df = _wb_make_df(n=data_size, scenario="same_stage")
            r = agent.analyze_from_data(df)
            max_s = 15
            score = 15 if r.problem_stage is not None else 0
            results["same_stage"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                     "detail": f"问题环节={r.problem_stage}"}
        except Exception as e:
            results["same_stage"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    # missing_columns
    if "missing_columns" in scenarios:
        try:
            test_missing = missing_cols or ["churn_risk_score", "design_count", "frequency_sessions"]
            df = _wb_make_df(n=50, missing_cols=test_missing, scenario="normal")
            r = agent.analyze_from_data(df)
            max_s = 15
            score = 0
            if r.problem_stage and isinstance(r.problem_stage, str):
                score += 8
            if r.affected_user_ids is not None and isinstance(r.affected_user_ids, list):
                score += 7
            results["missing_columns"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                          "detail": f"问题环节={r.problem_stage}, 影响用户={len(r.affected_user_ids or [])}"}
        except Exception as e:
            results["missing_columns"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    return results


def _wb_test_segmentation(scenarios, data_size, noise, missing_cols):
    """运行 SegmentationAgent 测试"""
    from agents.funnel_agent import FunnelAgent
    from agents.segmentation_agent import SegmentationAgent
    funnel = FunnelAgent()
    agent = SegmentationAgent()
    results = {}

    # normal
    if "normal" in scenarios:
        try:
            df = _wb_make_df(n=data_size, noise=noise, missing_cols=missing_cols, scenario="normal")
            fr = funnel.analyze_from_data(df)
            r = agent.analyze(df, fr)
            max_s = 25
            score = 0
            if r.priority_segment: score += 10
            if r.segment_count > 0: score += 5
            if r.segment_profile: score += 5
            if r.recommended_intervention: score += 5
            results["normal"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                 "detail": f"优先群体={r.priority_segment}, 数量={r.segment_count}"}
        except Exception as e:
            results["normal"] = {"score": 0, "max": 25, "pass": False, "detail": str(e)[:60]}

    # empty_data
    if "empty_data" in scenarios:
        try:
            df = _wb_make_df(scenario="empty")
            r = agent.analyze(df)
            max_s = 20
            score = 20 if r.priority_segment is not None else 0
            results["empty_data"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                     "detail": f"结果={r.priority_segment}"}
        except Exception as e:
            results["empty_data"] = {"score": 0, "max": 20, "pass": False, "detail": str(e)[:60]}

    # missing_columns
    if "missing_columns" in scenarios:
        try:
            test_missing = missing_cols or ["churn_risk_score", "design_count"]
            df = _wb_make_df(n=50, missing_cols=test_missing)
            r = agent.analyze(df)
            max_s = 20
            score = 0
            if r.priority_segment: score += 12
            if r.segment_count is not None: score += 8
            results["missing_columns"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                          "detail": f"优先群体={r.priority_segment}"}
        except Exception as e:
            results["missing_columns"] = {"score": 0, "max": 20, "pass": False, "detail": str(e)[:60]}

    # priority_scoring
    if "priority_scoring" in scenarios:
        try:
            df = _wb_make_df(n=data_size, noise=noise, missing_cols=missing_cols)
            df_scored = agent._calculate_priority_scores(df)
            max_s = 20
            score = 0
            if "priority_score" in df_scored.columns: score += 5
            if len(df_scored) > 0 and df_scored["priority_score"].between(0, 100).all():
                score += 10
            if "priority_segment" in df_scored.columns and df_scored["priority_segment"].notna().all():
                score += 5
            results["priority_scoring"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                           "detail": f"分数范围={df_scored['priority_score'].min():.0f}~{df_scored['priority_score'].max():.0f}"}
        except Exception as e:
            results["priority_scoring"] = {"score": 0, "max": 20, "pass": False, "detail": str(e)[:60]}

    return results


def _wb_test_strategy():
    """运行 StrategyAgent 测试（确定性）"""
    from agents.strategy_agent import StrategyAgent
    agent = StrategyAgent()
    results = {}

    # kb_coverage
    try:
        covered = len(set(agent.SELL_STRATEGIES.keys()) & {"pro_feature_blocked", "render_blocked", "style_switch_frequent", "active_no_ai", "export_low_repeated"})
        score = int((covered / 5) * 20)
        results["kb_coverage"] = {"score": score, "max": 20, "pass": score >= 12,
                                  "detail": f"策略库覆盖 {covered}/5 个信号类型"}
    except Exception as e:
        results["kb_coverage"] = {"score": 0, "max": 20, "pass": False, "detail": str(e)[:60]}

    # json_parsing
    try:
        r = agent._parse_result('{"campaign_type":"email","message_framework":"social proof","tone_guidance":"friendly","cta_recommendation":"Click here","channel_priority":["email"],"selected_templates":["email"],"reasoning":"test"}', {}, {})
        score = 15 if r.campaign_type == "email" else 0
        results["json_parsing"] = {"score": score, "max": 15, "pass": score >= 9,
                                   "detail": f"解析 campaign_type={r.campaign_type}"}
    except Exception as e:
        results["json_parsing"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    return results


def _wb_test_ab(conv_a, n_a, conv_b, n_b, run_edge=True):
    """运行 ABTestAgent 测试（参数来自滑块）"""
    from agents.ab_test_agent import ABTestAgent
    agent = ABTestAgent()
    results = {}

    # 显著性测试（用户自定义参数）
    try:
        r = agent.analyze_from_data(test_name="自定义测试", conversions_a=conv_a, n_a=n_a, conversions_b=conv_b, n_b=n_b)
        max_s = 25
        score = 0
        if r.winning_variant: score += 10
        if r.p_value is not None: score += 15
        sig_label = f"显著 (p={r.p_value:.4f})" if r.p_value < 0.05 else f"不显著 (p={r.p_value:.4f})"
        results["custom_significance"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                          "detail": f"获胜={r.winning_variant}, {sig_label}, 提升={r.actual_uplift}"}
    except Exception as e:
        results["custom_significance"] = {"score": 0, "max": 25, "pass": False, "detail": str(e)[:60]}

    # 非显著边界测试
    if run_edge:
        try:
            r = agent.analyze_from_data(test_name="边界测试", conversions_a=30, n_a=100, conversions_b=32, n_b=100)
            max_s = 15
            passed = (r.winning_variant == "无显著差异" or r.p_value >= 0.05)
            score = max_s if passed else 0
            results["non_significant"] = {"score": score, "max": max_s, "pass": passed,
                                          "detail": f"p={r.p_value:.4f}, 结果={r.winning_variant}"}
        except Exception as e:
            results["non_significant"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    # 零转化边界
    if run_edge:
        try:
            r = agent.analyze_from_data(test_name="零转化", conversions_a=0, n_a=50, conversions_b=0, n_b=50)
            max_s = 20
            score = max_s if r.winning_variant is not None else 0
            results["zero_conversion"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                          "detail": f"结果={r.winning_variant}"}
        except Exception as e:
            results["zero_conversion"] = {"score": 0, "max": 20, "pass": False, "detail": str(e)[:60]}

    # 大效应量
    if run_edge:
        try:
            r = agent.analyze_from_data(test_name="大效应", conversions_a=100, n_a=1000, conversions_b=200, n_b=1000)
            max_s = 15
            score = 15 if r.p_value < 0.001 else (10 if r.p_value < 0.05 else 0)
            results["large_effect"] = {"score": score, "max": max_s, "pass": score >= max_s * 0.6,
                                       "detail": f"p={r.p_value:.6f}"}
        except Exception as e:
            results["large_effect"] = {"score": 0, "max": 15, "pass": False, "detail": str(e)[:60]}

    return results


def _wb_test_growth_memory():
    """运行 GrowthMemory 测试（确定性）"""
    import tempfile
    from agents.growth_memory import GrowthMemory
    temp_file = os.path.join(tempfile.gettempdir(), f"gl_wb_mem_{id(tempfile)}.json")
    results = {}
    try:
        if os.path.exists(temp_file):
            os.remove(temp_file)
        mem = GrowthMemory(filepath=temp_file)
        mem.record_cycle_result("高优先级","挽回邮件",{"significant":True,"winning_variant":"A","lift_percent":15.5},"email_marketing")

        s1 = 20 if mem.get_best_strategy("高优先级") == "挽回邮件" else 0
        results["record"] = {"score": s1, "max": 20, "pass": s1 >= 12,
                             "detail": f"最佳策略={mem.get_best_strategy('高优先级')}"}

        s2 = 20 if mem.get_template_score("email_marketing","高优先级") > 0 else 0
        results["template_scoring"] = {"score": s2, "max": 20, "pass": s2 >= 12,
                                       "detail": f"模板评分={mem.get_template_score('email_marketing','高优先级')}"}

        mem2 = GrowthMemory(filepath=temp_file)
        s3 = 15 if mem2.get_best_strategy("高优先级") == "挽回邮件" else 0
        results["persistence"] = {"score": s3, "max": 15, "pass": s3 >= 9,
                                  "detail": f"持久化恢复={'成功' if s3 > 0 else '失败'}"}
    except Exception as e:
        for tn in ["record", "template_scoring", "persistence"]:
            results[tn] = {"score": 0, "max": {"record": 20, "template_scoring": 20, "persistence": 15}[tn], "pass": False, "detail": str(e)[:60]}
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)
    return results


def _wb_run_selected_tests(selected_agents, funnel_scenarios, seg_scenarios,
                           ab_params, data_size, noise, missing_cols, run_edge=True):
    """运行选定的测试，返回结果字典"""
    results = {}
    if "FunnelAgent" in selected_agents:
        results["FunnelAgent"] = _wb_test_funnel(funnel_scenarios, data_size, noise, missing_cols)
    if "SegmentationAgent" in selected_agents:
        results["SegmentationAgent"] = _wb_test_segmentation(seg_scenarios, data_size, noise, missing_cols)
    if "StrategyAgent" in selected_agents:
        results["StrategyAgent"] = _wb_test_strategy()
    if "ABTestAgent" in selected_agents:
        results["ABTestAgent"] = _wb_test_ab(ab_params["conv_a"], ab_params["n_a"],
                                             ab_params["conv_b"], ab_params["n_b"], run_edge)
    if "GrowthMemory" in selected_agents:
        results["GrowthMemory"] = _wb_test_growth_memory()
    return results


def _wb_calculate_agent_score(test_results):
    """计算单个 Agent 的总分"""
    total = sum(t["score"] for t in test_results.values())
    max_total = sum(t["max"] for t in test_results.values())
    return round(total / max_total * 100, 1) if max_total else 0


def _wb_calculate_overall(agent_scores):
    """计算总体得分"""
    return round(sum(agent_scores.values()) / len(agent_scores), 1) if agent_scores else 0


# ---------- 压力测试工作台：主渲染函数 ----------

def _render_live_demo_benchmark():
    """Agent 鲁棒性压力测试工作台"""
    import time
    import copy

    st.markdown("#### 🧪 Agent 鲁棒性压力测试工作台")
    st.caption("选择测试场景，调整难度参数，观察 Agent 分数变化")

    col_left, col_right = st.columns([1, 2])

    with col_left:
        st.markdown("**Agent 选择**")
        all_agents = ["FunnelAgent", "SegmentationAgent", "StrategyAgent", "ABTestAgent", "GrowthMemory"]
        selected = st.multiselect("选择要测试的 Agent", all_agents, default=all_agents, label_visibility="collapsed")

        st.divider()

        # FunnelAgent 场景
        with st.expander("🔍 FunnelAgent 场景", expanded=True):
            f_normal = st.checkbox("正常数据", value=True, key="wb_f_normal")
            f_single = st.checkbox("单用户", value=True, key="wb_f_single")
            f_empty = st.checkbox("空数据", value=True, key="wb_f_empty")
            f_same = st.checkbox("同阶段数据", value=True, key="wb_f_same")
            f_missing = st.checkbox("缺列数据", value=True, key="wb_f_missing")
        funnel_scenarios = {}
        if f_normal: funnel_scenarios["normal_data"] = True
        if f_single: funnel_scenarios["single_user"] = True
        if f_empty: funnel_scenarios["empty_data"] = True
        if f_same: funnel_scenarios["same_stage"] = True
        if f_missing: funnel_scenarios["missing_columns"] = True

        # SegmentationAgent 场景
        with st.expander("👥 SegmentationAgent 场景", expanded=True):
            s_normal = st.checkbox("正常数据", value=True, key="wb_s_normal")
            s_empty = st.checkbox("空数据", value=True, key="wb_s_empty")
            s_missing = st.checkbox("缺列数据", value=True, key="wb_s_missing")
            s_priority = st.checkbox("优先级评分范围", value=True, key="wb_s_priority")
        seg_scenarios = {}
        if s_normal: seg_scenarios["normal"] = True
        if s_empty: seg_scenarios["empty_data"] = True
        if s_missing: seg_scenarios["missing_columns"] = True
        if s_priority: seg_scenarios["priority_scoring"] = True

        # ABTestAgent 参数
        with st.expander("📐 ABTestAgent 参数", expanded=True):
            ab_conv_a = st.number_input("A组转化数", min_value=0, max_value=500, value=30, key="wb_ab_ca")
            ab_n_a = st.number_input("A组样本量", min_value=1, max_value=2000, value=100, key="wb_ab_na")
            ab_conv_b = st.number_input("B组转化数", min_value=0, max_value=500, value=50, key="wb_ab_cb")
            ab_n_b = st.number_input("B组样本量", min_value=1, max_value=2000, value=100, key="wb_ab_nb")
        ab_params = {"conv_a": ab_conv_a, "n_a": ab_n_a, "conv_b": ab_conv_b, "n_b": ab_n_b}

        st.divider()

        st.markdown("**难度控制**")
        data_size = st.slider("数据规模 (N)", min_value=3, max_value=500, value=200, key="wb_data_size")
        noise_level = st.slider("噪声注入", min_value=0.0, max_value=1.0, value=0.0, step=0.1, key="wb_noise")
        missing_cols = st.multiselect(
            "随机缺失列",
            ["churn_risk_score", "design_count", "frequency_sessions", "monetary_spent"],
            default=[], key="wb_missing_cols",
        )

        st.divider()
        run_btn = st.button("▶ 运行选定测试", type="primary", use_container_width=True)

    # 右侧结果区
    with col_right:
        if run_btn and selected:
            progress_bar = st.progress(0)
            status_text = st.empty()
            t0 = time.time()

            all_steps = len(selected)
            done = 0
            results = {}
            for agent_name in selected:
                status_text.text(f"⏳ 正在测试 {agent_name}...")
                if agent_name == "FunnelAgent":
                    results["FunnelAgent"] = _wb_test_funnel(funnel_scenarios, data_size, noise_level, missing_cols)
                elif agent_name == "SegmentationAgent":
                    results["SegmentationAgent"] = _wb_test_segmentation(seg_scenarios, data_size, noise_level, missing_cols)
                elif agent_name == "StrategyAgent":
                    results["StrategyAgent"] = _wb_test_strategy()
                elif agent_name == "ABTestAgent":
                    results["ABTestAgent"] = _wb_test_ab(ab_params["conv_a"], ab_params["n_a"],
                                                         ab_params["conv_b"], ab_params["n_b"], run_edge=True)
                elif agent_name == "GrowthMemory":
                    results["GrowthMemory"] = _wb_test_growth_memory()
                done += 1
                progress_bar.progress(done / all_steps)

            elapsed = time.time() - t0
            progress_bar.progress(1.0)
            status_text.success(f"✅ 完成 ({elapsed:.1f}秒)")

            st.session_state["wb_results"] = results
            st.session_state["wb_elapsed"] = elapsed
            st.session_state["wb_config"] = {
                "data_size": data_size, "noise": noise_level, "missing": missing_cols, "ab_params": ab_params
            }

        results = st.session_state.get("wb_results")
        if not results:
            st.info("← 在左侧选择测试场景，点击「运行选定测试」查看结果")
            return

        # 计算分数
        agent_scores = {}
        for name, tests in results.items():
            agent_scores[name] = _wb_calculate_agent_score(tests)
        overall = _wb_calculate_overall(agent_scores)

        # 总览卡片
        c1, c2, c3 = st.columns(3)
        score_color = "🟢" if overall >= 80 else "🟡" if overall >= 60 else "🔴"
        c1.metric("总体得分", f"{overall:.1f}/100")
        total_tests = sum(len(t) for t in results.values())
        pass_tests = sum(1 for t in results.values() for v in t.values() if v.get("pass"))
        c2.metric("通过测试", f"{pass_tests}/{total_tests}")
        c3.metric("耗时", f"{st.session_state.get('wb_elapsed', 0):.1f}秒")

        st.divider()

        # 分数柱状图
        score_df = pd.DataFrame([
            {"Agent": name.replace("Agent", ""), "得分": score}
            for name, score in agent_scores.items()
        ])
        st.bar_chart(score_df.set_index("Agent"), horizontal=True, height=200)

        st.divider()

        # 详细结果
        for agent_name, tests in results.items():
            score = agent_scores[agent_name]
            icon = "🟢" if score >= 80 else "🟡" if score >= 60 else "🔴"
            with st.expander(f"{icon} {agent_name} — {score:.0f}/100", expanded=True):
                for test_name, tr in tests.items():
                    t_icon = "✅" if tr.get("pass") else "❌"
                    st.markdown(f"{t_icon} **{test_name}** `{tr['score']}/{tr['max']}` — {tr.get('detail', '')}")

        # 配置摘要
        config = st.session_state.get("wb_config", {})
        if config:
            st.divider()
            st.caption(f"当前配置：N={config.get('data_size', '?')}, 噪声={config.get('noise', 0):.1f}, "
                       f"缺失列={config.get('missing', []) or '无'}, AB参数={config.get('ab_params', {})}")

        # 多轮对比
        st.divider()
        col_save, col_clear = st.columns(2)
        if col_save.button("💾 保存当前结果用于对比", use_container_width=True):
            history = st.session_state.get("wb_history", [])
            history.append({
                "config": config,
                "scores": dict(agent_scores),
                "overall": overall,
            })
            st.session_state["wb_history"] = history
            st.rerun()

        history = st.session_state.get("wb_history", [])
        if len(history) > 0:
            st.markdown("**历史对比**")
            comparison_data = []
            for i, saved in enumerate(history):
                for agent, score in saved["scores"].items():
                    comparison_data.append({
                        "轮次": f"Run {i+1}",
                        "Agent": agent.replace("Agent", ""),
                        "得分": score,
                        "总体": saved["overall"],
                    })
            # 当前轮
            for agent, score in agent_scores.items():
                comparison_data.append({
                    "轮次": "当前",
                    "Agent": agent.replace("Agent", ""),
                    "得分": score,
                    "总体": overall,
                })
            st.dataframe(pd.DataFrame(comparison_data), hide_index=True, use_container_width=True)

            if col_clear.button("🗑️ 清除历史", use_container_width=True):
                st.session_state["wb_history"] = []
                st.rerun()


def _render_live_demo_funnel():
    """漏斗实时诊断"""
    from agents.funnel_agent import FunnelAgent

    st.markdown("#### 🔍 漏斗诊断 — 实时运行")
    st.caption("上传 CSV 或使用模拟数据，实时计算各阶段转化率和最漏环节")

    # 用 session_state 保持数据状态，避免 rerun 后丢失
    if "funnel_demo_df" not in st.session_state:
        st.session_state["funnel_demo_df"] = None

    col1, col2, col3 = st.columns(3)

    uploaded_file = col1.file_uploader("上传用户数据 CSV", type=["csv"], key="funnel_demo_csv")
    use_mock = col2.button("使用 SaaS 数据", type="primary", use_container_width=True)
    use_olist = col3.button("使用 Olist 数据", use_container_width=True)

    if uploaded_file:
        st.session_state["funnel_demo_df"] = pd.read_csv(uploaded_file)
    elif use_mock:
        st.session_state["funnel_demo_df"] = pd.read_csv("data/mock_users_realistic.csv")
    elif use_olist:
        st.session_state["funnel_demo_df"] = pd.read_csv("data/olist_adapted.csv")

    if st.session_state["funnel_demo_df"] is not None:
        df = st.session_state["funnel_demo_df"]
        st.success(f"已加载 {len(df)} 条数据")

        c1, c2 = st.columns([3, 1])
        run_btn = c1.button("运行漏斗诊断", type="primary", use_container_width=True)
        if c2.button("清除数据", use_container_width=True):
            st.session_state["funnel_demo_df"] = None
            st.rerun()

        if run_btn:
            agent = FunnelAgent()
            result = agent.analyze_from_data(df)

            st.divider()
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("问题阶段", str(result.problem_stage))
            c2.metric("流失率", f"{result.leak_rate:.1f}%")
            c3.metric("实际转化率", f"{result.actual_conversion:.1f}%")
            c4.metric("行业基准", f"{result.benchmark_conversion:.1f}%")

            if result.benchmark_gap != 0:
                delta_color = "normal" if result.benchmark_gap >= 0 else "inverse"
                st.metric("与基准差距", f"{result.benchmark_gap:.1f}pp", delta=f"{result.benchmark_gap:+.1f}", delta_color=delta_color)

            st.info(f"受影响用户: {len(result.affected_user_ids)} 人")

            if result.estimated_impact:
                st.success(f"💡 {result.estimated_impact}")


def _render_live_demo_ab_calculator():
    """A/B 检验计算器"""
    from utils.stats import z_test_proportions, chi_square_test, calculate_sample_size

    st.markdown("#### 📐 A/B 检验计算器")
    st.caption("输入两组数据，实时计算 Z-test p 值 + 效应量 + 样本量建议")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**A 组**")
        conv_a = st.number_input("转化数", min_value=0, value=35, key="ab_conv_a")
        n_a = st.number_input("样本量", min_value=1, value=170, key="ab_n_a")

    with col2:
        st.markdown("**B 组**")
        conv_b = st.number_input("转化数", min_value=0, value=25, key="ab_conv_b")
        n_b = st.number_input("样本量", min_value=1, value=170, key="ab_n_b")

    calc_btn = st.button("计算", type="primary", use_container_width=True)

    if calc_btn:
        z_result = z_test_proportions(conv_a, n_a, conv_b, n_b)
        chi_result = chi_square_test(conv_a, n_a, conv_b, n_b)

        st.divider()
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("A组转化率", f"{z_result['conversion_a']}%")
        r2.metric("B组转化率", f"{z_result['conversion_b']}%")
        r3.metric("提升幅度", f"{z_result['lift_percent']:+.2f}%")
        r4.metric("P值", f"{z_result['p_value']:.4f}")

        c1, c2 = st.columns(2)
        with c1:
            sig = "✅ 显著 (p < 0.05)" if z_result["significant"] else "❌ 不显著"
            st.markdown(f"**统计结论**: {sig}")
            st.markdown(f"Z 统计量: {z_result['z_statistic']:.4f}")
            st.markdown(f"效应量 (Cohen's h): {z_result['effect_size']:.4f}")

        with c2:
            st.markdown("**卡方检验**")
            st.markdown(f"卡方值: {chi_result['chi2_statistic']:.4f}")
            st.markdown(f"Cramer's V: {chi_result['cramers_v']:.4f}")

        st.divider()
        st.markdown("**样本量建议**")
        baseline = z_result["conversion_a"] / 100
        if baseline > 0:
            sample_n = calculate_sample_size(baseline, mde=0.1)
            st.info(f"当前基线转化率 {baseline*100:.1f}%，检测 10% 相对提升需要每组 **{sample_n}** 个样本")
        else:
            st.warning("A 组无转化，无法计算样本量")


def _render_live_demo_rfm():
    """RFM 分层演示"""
    from utils.rfm import calculate_rfm_scores, segment_users

    st.markdown("#### 👥 RFM 用户分层 — 实时运行")
    st.caption("基于 Recency / Frequency / Monetary 计算用户价值分层")

    # 用 session_state 保持数据状态
    if "rfm_demo_df" not in st.session_state:
        st.session_state["rfm_demo_df"] = None

    col1, col2, col3 = st.columns(3)

    uploaded_file = col1.file_uploader("上传用户数据 CSV", type=["csv"], key="rfm_demo_csv")
    use_mock = col2.button("使用 SaaS 数据", type="primary", use_container_width=True)
    use_olist = col3.button("使用 Olist 数据", use_container_width=True)

    if uploaded_file:
        st.session_state["rfm_demo_df"] = pd.read_csv(uploaded_file)
    elif use_mock:
        st.session_state["rfm_demo_df"] = pd.read_csv("data/mock_users_realistic.csv")
    elif use_olist:
        st.session_state["rfm_demo_df"] = pd.read_csv("data/olist_adapted.csv")

    if st.session_state["rfm_demo_df"] is not None:
        df = st.session_state["rfm_demo_df"]
        st.success(f"已加载 {len(df)} 条数据")

        c1, c2 = st.columns([3, 1])
        run_btn = c1.button("运行 RFM 分层", type="primary", use_container_width=True)
        if c2.button("清除数据", use_container_width=True):
            st.session_state["rfm_demo_df"] = None
            st.rerun()

        if run_btn:
            # mock_users_saas.csv 列名映射
            r_col = "recency_days" if "recency_days" in df.columns else "recency"
            f_col = "frequency_sessions" if "frequency_sessions" in df.columns else "frequency"
            m_col = "monetary_spent" if "monetary_spent" in df.columns else "monetary"

            missing = [c for c in [r_col, f_col, m_col] if c not in df.columns]
            if missing:
                st.error(f"缺少字段: {', '.join(missing)}")
                st.caption(f"需要字段: recency/recency_days, frequency/frequency_sessions, monetary/monetary_spent")
            else:
                df_scored = calculate_rfm_scores(df, recency_col=r_col, frequency_col=f_col, monetary_col=m_col)
                df_scored = segment_users(df_scored)

                st.divider()
                st.markdown("**分层分布**")
                seg_counts = df_scored["segment"].value_counts()
                seg_df = pd.DataFrame({
                    "分层": seg_counts.index,
                    "用户数": seg_counts.values,
                    "占比": (seg_counts.values / len(df_scored) * 100).round(1).astype(str) + "%"
                })
                st.dataframe(seg_df, hide_index=True, use_container_width=True)

                # R/F/M 分数统计
                st.divider()
                st.markdown("**R/F/M 分数统计**")
                c1, c2, c3 = st.columns(3)
                c1.metric("平均 R 分数", f"{df_scored['R_score'].mean():.2f}")
                c2.metric("平均 F 分数", f"{df_scored['F_score'].mean():.2f}")
                c3.metric("平均 M 分数", f"{df_scored['M_score'].mean():.2f}")


def _exit_live_demo():
    """关闭实时演示面板"""
    st.session_state["show_live_demo"] = None
    st.session_state.pop("funnel_demo_df", None)
    st.session_state.pop("rfm_demo_df", None)
    st.rerun()


# ========== 演示模式辅助函数 ==========

def _model_output_badge():
    """展示模型输出标识（实验室模式）"""
    if st.session_state.get("has_lab_results"):
        st.caption("🤖 模型输出 | 模型: qwen-max | 生成时间: 2026-04-14 10:00:00")

def _activate_demo_mode(scenario="saas"):
    """加载预计算结果，直接跳到仪表盘视图"""
    demo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "demo_cycle_results.json")
    if not os.path.exists(demo_path):
        st.error("演示数据文件不存在")
        return

    with open(demo_path, "r", encoding="utf-8") as f:
        demo_data = json.load(f)

    if scenario == "olist":
        df_path = "data/olist_adapted.csv"
        st.session_state["user_df"] = pd.read_csv(df_path)
        st.session_state["_data_source"] = "olist"
        st.session_state["demo_scenario"] = "olist"

        df = st.session_state["user_df"]
        stage_counts = df["funnel_stage"].value_counts()
        first_count = int(stage_counts.get("首次设计", 0))
        repeat_count = int(stage_counts.get("尝试高清渲染", 0))
        actual_conversion = round(repeat_count / first_count * 100, 1) if first_count else 0

        demo_data["scenario_name"] = "Olist 真实电商数据验证"
        demo_data["funnel_result"] = {
            "problem_stage": "首次购买->二次购买",
            "leak_rate": round(100 - actual_conversion, 1),
            "actual_conversion": actual_conversion,
            "benchmark_conversion": 35.0,
            "affected_user_ids": df[df["funnel_stage"] == "首次设计"]["user_id"].head(8).tolist(),
            "estimated_impact": "该验证集用于证明 Cohort / LTV / 留存分析可迁移到真实交易数据，不依赖酷家乐模拟字段。",
            "benchmark_gap": round(35.0 - actual_conversion, 1),
        }
        demo_data["segment_result"] = {
            "priority_segment": "首次购买后未复购用户",
            "segment_count": first_count,
            "segment_percentage": round(first_count / len(df) * 100, 1),
            "segment_profile": "真实电商交易数据中完成首次购买、但尚未形成复购习惯的人群",
            "target_user_ids": df[df["funnel_stage"] == "首次设计"]["user_id"].head(8).tolist(),
            "recommended_intervention": "基于最近购买品类和评价分，发送复购优惠与相似商品推荐",
            "estimated_conversion_uplift": "+5-8%",
        }
        demo_data["strategy_result"].update({
            "campaign_type": "复购激活 + 相似商品推荐",
            "message_framework": "历史购买偏好 + 限时复购权益 + 社会证明",
            "tone_guidance": "简洁、可信、强调与上次购买相关",
            "cta_recommendation": "查看为你推荐的复购清单",
            "reasoning": "Olist 验证场景重点不是营销文案，而是证明同一套 Cohort、LTV、留存和分层分析框架可以迁移到真实订单数据。",
            "trigger_timing": "首次购买后7天未复购、评价完成后、同类商品降价时",
            "touchpoint_journey": ["邮件推荐(第7天)", "站内优惠提醒(第10天)", "短信召回(第14天未复购)"],
            "channel_strategy": {
                "邮件": "展示上次购买品类的相似商品和复购优惠",
                "站内信": "短提示 + 个性化商品卡片",
                "短信": "只触达高价值且未复购用户，强调限时权益",
            },
            "audience_rules": {
                "target": "order_count=1 且 recency_days≤180",
                "exclude": "已复购用户、取消订单用户、低评分投诉用户",
                "max_freq": "2次/周",
            },
        })
    else:
        st.session_state["user_df"] = pd.read_csv("data/mock_users_realistic.csv")
        st.session_state["_data_source"] = "saas"
        st.session_state["demo_scenario"] = "saas"

    fr = FunnelResult(**demo_data["funnel_result"])
    sr = SegmentResult(**demo_data["segment_result"])
    strat = StrategyResult(**demo_data["strategy_result"])
    variants = [Variant(**v) for v in demo_data["content_result"]["variants"]]
    cr = ContentResult(
        variants=variants,
        recommended_ab_setup=demo_data["content_result"]["recommended_ab_setup"],
        personalization_rules=demo_data["content_result"].get("personalization_rules", ""),
    )
    abr = ABResult(**demo_data["ab_result"])

    cycle = GrowthCycle(
        cycle_id=demo_data["cycle_id"],
        scenario_name=demo_data["scenario_name"],
        timestamp=demo_data["timestamp"],
        funnel_result=fr,
        segment_result=sr,
        strategy_result=strat,
        content_result=cr,
        ab_result=abr,
        aigc_insights=demo_data.get("aigc_insights"),
        status="completed",
    )

    st.session_state["cycle"] = cycle
    st.session_state["current_step"] = 5
    st.session_state["demo_mode"] = True
    st.session_state["view_mode"] = "dashboard"
    st.session_state["use_aigc_context"] = True
    st.session_state["aigc_insights"] = demo_data.get("aigc_insights")


def _exit_demo_mode():
    """退出演示模式"""
    st.session_state["demo_mode"] = False
    st.session_state.pop("view_mode", None)
    st.session_state.pop("cycle", None)
    st.session_state.pop("demo_scenario", None)
    st.session_state["current_step"] = 0


# ========== 侧边栏 ==========
st.sidebar.title("🏠 GrowthBrain AI")
st.sidebar.markdown("AI 驱动的增长策略引擎")
st.sidebar.markdown("---")

# 一键演示模式按钮
st.sidebar.markdown("### 🚀 一键演示")
if st.sidebar.button("🏠 酷家乐 SaaS 场景", type="primary", use_container_width=True):
    _activate_demo_mode("saas")
    st.rerun()

if st.sidebar.button("🧪 Olist 真实数据验证", use_container_width=True):
    _activate_demo_mode("olist")
    st.rerun()

if st.session_state.get("demo_mode"):
    st.sidebar.markdown("---")
    scenario_label = "🧪 Olist 真实数据验证" if st.session_state.get("demo_scenario") == "olist" else "🏠 酷家乐 SaaS 场景"
    st.sidebar.info(f"🎬 演示模式 — {scenario_label}")
    if st.session_state.get("view_mode") == "wizard":
        st.sidebar.caption("当前视图：📋 逐步演示")
    else:
        st.sidebar.caption("当前视图：📊 仪表盘总览")

    if st.sidebar.button("🔄 切换视图", use_container_width=True):
        st.session_state["view_mode"] = "wizard" if st.session_state.get("view_mode") == "dashboard" else "dashboard"
        st.session_state["current_step"] = 0
        st.rerun()

    st.sidebar.markdown("---")
    if st.sidebar.button("📂 使用自定义数据", use_container_width=True):
        _exit_demo_mode()
        st.rerun()

    if st.sidebar.button("退出演示", use_container_width=True):
        _exit_demo_mode()
        st.rerun()

# 数据源
if not st.session_state.get("demo_mode"):
    st.sidebar.markdown("### 📂 数据源")

    data_source = st.sidebar.selectbox(
        "选择数据集",
        [
            "SaaS行业参数数据 (1500条, 模拟)",
            "Olist真实电商数据 (6142条, 合成)",
            "上传自定义CSV",
        ],
        index=0,
    )

    if data_source == "SaaS行业参数数据 (1500条, 模拟)":
        if "user_df" not in st.session_state or st.session_state.get("_data_source") != "saas":
            st.session_state["user_df"] = pd.read_csv("data/mock_users_realistic.csv")
            st.session_state["has_lab_results"] = True
            st.session_state["current_step"] = 0
            st.session_state["_data_source"] = "saas"
        st.sidebar.success("已加载 SaaS 行业参数数据")
    elif data_source == "Olist真实电商数据 (6142条, 合成)":
        if st.session_state.get("_data_source") != "olist":
            st.session_state["user_df"] = pd.read_csv("data/olist_adapted.csv")
            st.session_state["has_lab_results"] = True
            st.session_state["current_step"] = 0
            st.session_state["_data_source"] = "olist"
        st.sidebar.success("已加载 Olist 电商数据 (真实订单)")
    else:
        uploaded_file = st.sidebar.file_uploader("上传CSV", type=["csv"], label_visibility="collapsed")
        if uploaded_file:
            st.session_state["user_df"] = pd.read_csv(uploaded_file)
            st.session_state["_data_source"] = "custom"
            st.sidebar.success(f"已加载 {len(st.session_state['user_df'])} 条")

    if "user_df" in st.session_state:
        st.sidebar.markdown("### 🎯 分层模型")
        segmentation_method = st.sidebar.radio(
            "",
            ["RFM 模型", "综合评分"],
            index=0,
            horizontal=True,
            label_visibility="collapsed",
        )

# 实验室模式标识
if st.session_state.get("has_lab_results") and not st.session_state.get("demo_mode"):
    st.sidebar.markdown("---")
    st.sidebar.info("🧪 **实验室模式**\n每一步将展示预计算的模型输出结果")

# 实时演示工具面板
st.sidebar.markdown("---")
with st.sidebar.expander("🧪 实时演示工具"):
    st.caption("不需要 API Key，现场运行代码验证系统完整性")

    live_demo_options = {
        "🧪 Agent 鲁棒性测试": "benchmark",
        "🔍 漏斗实时诊断": "funnel",
        "📐 A/B 检验计算器": "ab_calculator",
        "👥 RFM 用户分层": "rfm",
    }

    for label, key in live_demo_options.items():
        if st.button(label, use_container_width=True, key=f"live_demo_{key}"):
            st.session_state["show_live_demo"] = key

    if st.session_state.get("show_live_demo"):
        if st.button("✕ 关闭演示工具", use_container_width=True, key="close_live_demo_btn"):
            st.session_state["show_live_demo"] = None

# API 配置（可选，折叠）
st.sidebar.markdown("---")
with st.sidebar.expander("🔑 API 配置（可选）"):
    st.caption("实验室模式不需要 API Key。如需真实调用 LLM，请在此配置。")
    provider = st.selectbox(
        "API平台",
        ["dashscope", "openai", "siliconflow"],
        format_func=lambda x: {"openai": "OpenAI", "dashscope": "阿里云百炼", "siliconflow": "硅基流动"}.get(x, x),
    )
    api_key = st.text_input("API Key", type="password", placeholder="sk-...")

    if api_key:
        st.session_state["api_key"] = api_key
        st.session_state["provider"] = provider
        st.session_state["has_lab_results"] = False  # 有了 API Key 就切换到真实模式
        st.success(f"已连接 ({provider})")

# ========== 实时演示工具主界面 ==========
if st.session_state.get("show_live_demo"):
    demo_type = st.session_state["show_live_demo"]
    if demo_type == "benchmark":
        _render_live_demo_benchmark()
    elif demo_type == "funnel":
        _render_live_demo_funnel()
    elif demo_type == "ab_calculator":
        _render_live_demo_ab_calculator()
    elif demo_type == "rfm":
        _render_live_demo_rfm()

    st.divider()
    if st.button("← 返回", use_container_width=True):
        _exit_live_demo()
    st.stop()

# ========== 主界面 ==========

# 演示模式 + 仪表盘视图
if st.session_state.get("demo_mode") and st.session_state.get("view_mode") == "dashboard":
    cycle = st.session_state.get("cycle")
    df = st.session_state.get("user_df")
    insights = st.session_state.get("aigc_insights")

    if not cycle:
        st.warning("请先点击侧边栏「一键演示」")
        st.stop()

    # 演示模式横幅
    st.markdown(
        """<div class="demo-banner">
        🚀 <b>AI会员增长引擎</b> — 识别转化契机 → 推荐售卖策略 → 场景化推送 → 验证效果 → 沉淀经验
        </div>""",
        unsafe_allow_html=True,
    )

    # 业务上下文卡片
    if st.session_state.get("demo_scenario") == "olist":
        st.markdown("""
<div class="card" style="border-left: 4px solid #9b59b6; margin-bottom: 20px;">
<div style="display:flex; justify-content:space-between; align-items:center;">
<div>
<div style="font-size:14px; color:#6c757d; margin-bottom:8px;">📌 真实数据验证问题</div>
<div style="font-size:15px; line-height:1.8;">
Olist 订单数据已映射到 GrowthBrain 统一 schema &nbsp;|&nbsp;
验证重点：<b>Cohort 热力图</b>、<b>LTV</b>、<b>复购留存</b> 是否能脱离模拟数据独立运行
</div>
</div>
</div>
</div>
""", unsafe_allow_html=True)
    else:
        st.markdown("""
<div class="card" style="border-left: 4px solid #3498db; margin-bottom: 20px;">
<div style="display:flex; justify-content:space-between; align-items:center;">
<div>
<div style="font-size:14px; color:#6c757d; margin-bottom:8px;">📌 核心业务问题</div>
<div style="font-size:15px; line-height:1.8;">
<b>42%</b> 活跃用户从未触发过 AI 功能入口 &nbsp;|&nbsp;
首次设计→AI体验转化率 <b style="color:#e74c3c">24%</b>（行业基准 35%）&nbsp;|&nbsp;
AI体验用户Pro转化率是未体验用户的 <b style="color:#2ecc71">4.2倍</b>
</div>
</div>
</div>
</div>
""", unsafe_allow_html=True)

    # ===== 实时信号看板 =====
    if df is not None:
        _render_realtime_signal_board(df)

    # ===== 第一行：核心指标 =====
    fr = cycle.funnel_result
    sr = cycle.segment_result
    ab = cycle.ab_result

    st.markdown("### 📊 AI会员增长周期总览")
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.markdown(f'<div class="card"><div class="card-header">AI功能渗透率瓶颈</div><div class="card-value metric-red" style="font-size:18px">{fr.problem_stage}</div><div class="card-sub">转化率 {fr.actual_conversion}% vs 基准 {fr.benchmark_conversion}% · 差距 {fr.benchmark_gap}pp</div></div>', unsafe_allow_html=True)
    with m2:
        st.markdown(f'<div class="card"><div class="card-header">高转化意图用户</div><div class="card-value metric-blue">{sr.segment_count}</div><div class="card-sub">{sr.priority_segment} · {sr.segment_percentage}%</div></div>', unsafe_allow_html=True)
    with m3:
        st.markdown(f'<div class="card"><div class="card-header">售卖策略</div><div class="card-value" style="font-size:15px">{cycle.strategy_result.campaign_type}</div><div class="card-sub">{cycle.strategy_result.message_framework}</div></div>', unsafe_allow_html=True)
    with m4:
        uplift_val = ab.actual_uplift.strip(" +%")
        try:
            uplift_num = float(uplift_val)
        except (ValueError, TypeError):
            uplift_num = 0
        st.markdown(f'<div class="card"><div class="card-header">AI体验率提升</div><div class="card-value metric-green">{ab.actual_uplift}</div><div class="card-sub">{ab.winning_variant} 胜出 · p={ab.p_value:.3f}</div></div>', unsafe_allow_html=True)
    with m5:
        st.markdown(f'<div class="card"><div class="card-header">预估月新增付费会员</div><div class="card-value metric-green" style="font-size:15px">{ab.estimated_monthly_impact[:25]}</div><div class="card-sub">{ab.downstream_impact}</div></div>', unsafe_allow_html=True)

    # ===== 第二行：漏斗图 + 用户分层 =====
    st.divider()
    chart_l, chart_r = st.columns([3, 2])

    with chart_l:
        st.markdown("### 📈 漏斗分析")
        if df is not None:
            funnel_order = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]
            counts = [int(df["funnel_stage"].value_counts().get(s, 0)) for s in funnel_order]
        else:
            funnel_order = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]
            counts = [57, 87, 395, 165, 343, 369]

        fig1, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

        # ====== 漏斗流失桑基式可视化 ======
        ax1.set_xlim(0, 1)
        ax1.set_ylim(-0.5, len(funnel_order) - 0.5)
        ax1.axis("off")
        ax1.set_title("用户漏斗流向", fontsize=14, fontweight="bold")

        n = len(funnel_order)
        bar_h = 0.55
        max_c = max(counts) if counts else 1
        colors_grad = ["#3498db", "#2ecc71", "#f39c12", "#e67e22", "#e74c3c", "#9b59b6"]

        # 绘制主漏斗条 + 流失分支
        for i in range(n):
            y = n - 1 - i
            pct = counts[i] / max_c
            w = pct * 0.65 + 0.15
            # 主条
            ax1.barh(y, w, color=colors_grad[i], height=bar_h, edgecolor="white", lw=1.5)
            ax1.text(w / 2, y, f"{funnel_order[i]}\n{counts[i]}人",
                     ha="center", va="center", fontsize=10, fontweight="bold", color="white")
            # 流失分支（红色虚线流出）
            if i < n - 1 and counts[i] > counts[i + 1]:
                lost = counts[i] - counts[i + 1]
                # 从右端画虚线向下并向右
                ax1.plot([w, w + 0.08], [y, y - 0.7], color="#e74c3c", lw=1.5, ls="--", alpha=0.6)
                ax1.text(w + 0.10, y - 0.7, f"流失 {lost}人",
                         fontsize=8, color="#e74c3c", va="center", fontweight="bold")

        # ====== 转化率对比柱状图 ======
        labels = ["注册→浏览", "浏览→设计", "设计→渲染", "渲染→活跃", "活跃→付费"]
        steps = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃"]
        actual_rates = []
        for i in range(5):
            if counts[i] > 0:
                actual_rates.append(round(counts[i + 1] / counts[i] * 100, 1))
            else:
                actual_rates.append(0)
        bench = [85, 55, 35, 50, 25]

        x = np.arange(len(labels))
        ax2.bar(x - 0.2, bench, 0.35, label="行业基准", color="#3498db", alpha=0.7)
        ax2.bar(x + 0.2, actual_rates, 0.35, label="实际数据", color="#e74c3c", alpha=0.7)
        ax2.set_xticks(x)
        ax2.set_xticklabels(labels, rotation=15, ha="right", fontsize=8)
        ax2.set_ylabel("转化率 (%)", fontsize=10)
        ax2.legend(fontsize=8)
        ax2.set_title("转化率对比", fontsize=14, fontweight="bold")
        ax2.spines['top'].set_visible(False)
        ax2.spines['right'].set_visible(False)

        plt.tight_layout()
        st.pyplot(fig1)

    with chart_r:
        st.markdown("### 🎯 用户画像")
        st.markdown(f"""
<div class="card">
    <div class="card-header">优先分层</div>
    <div class="card-value metric-red" style="font-size:18px">{sr.priority_segment}</div>
    <hr style="border:none;border-top:1px solid #e9ecef;margin:12px 0">
    <div><b>用户数量</b>: {sr.segment_count} 人 ({sr.segment_percentage}%)</div>
    <div><b>用户画像</b>: {sr.segment_profile}</div>
    <div><b>干预建议</b>: {sr.recommended_intervention}</div>
</div>
""", unsafe_allow_html=True)

        # 问题环节重点标出
        st.markdown(f"""
<div class="card" style="border-left:4px solid #e74c3c;">
    <div class="card-header">⚠️ 问题环节</div>
    <div><b>{fr.problem_stage}</b></div>
    <div>流失率 <span class="metric-red"><b>{fr.leak_rate}%</b></span></div>
    <div>低于基准 <span class="metric-red">{fr.benchmark_gap}pp</span></div>
    <div style="margin-top:8px;color:#6c757d">{fr.estimated_impact}</div>
</div>
""", unsafe_allow_html=True)

    # ===== 第三行：AIGC 洞察 =====
    st.divider()
    st.markdown("### 📊 AIGC 行业洞察")

    if insights:
        pain_points = insights.get("sentiment_analysis", {}).get("top_pain_points", [])
        key_finding = insights.get("scene_insights", {}).get("key_finding", {})
        categories = insights.get("competitive_matrix", {}).get("categories", [])

        pain_l, insight_r = st.columns([2, 1])

        with pain_l:
            st.markdown("#### 用户核心痛点")
            cols = st.columns(min(5, len(pain_points)))
            for i, pp in enumerate(pain_points[:5]):
                color = "#e74c3c" if pp["avg_sentiment"] < -0.4 else "#f39c12"
                with cols[i]:
                    st.markdown(
                        f"""<div class="card" style="border-left:4px solid {color}; padding:12px 14px; margin:0 4px;">
                        <div style="font-weight:bold; font-size:13px;">{pp['chinese']}</div>
                        <div style="color:gray; font-size:11px; margin-top:4px;">提及 {pp['freq']} 次 · 情感 {pp['avg_sentiment']}</div>
                        </div>""",
                        unsafe_allow_html=True,
                    )

        with insight_r:
            st.markdown("#### 竞品品类分布")
            if categories:
                for cat in categories[:6]:
                    pct = cat["count"] / sum(c["count"] for c in categories) * 100
                    st.markdown(
                        f"""<div style="display:flex; justify-content:space-between; align-items:center; padding:4px 0; border-bottom:1px solid #f0f0f0;">
                        <span style="font-size:12px;">{cat['name'][:8]}</span>
                        <span style="font-size:12px; font-weight:bold; color:#3498db;">{cat['count']}</span>
                        </div>""",
                        unsafe_allow_html=True,
                    )

        if key_finding:
            st.markdown("### 💡 关键发现与增长方案")
            proposal = key_finding.get("growth_proposal", {})
            st.markdown(f"""
<div class="proposal-card">
    <h4 style="margin:0 0 8px 0">📈 {proposal.get('name', '')}</h4>
    <p style="margin:0 0 12px 0; color:#555;">{proposal.get('description', '')}</p>
    <div style="display:flex; gap:20px;">
        <div><b>核心洞察</b>: {key_finding.get('insight', '')}</div>
    </div>
    <hr style="border:none;border-top:1px solid #a8e6cf;margin:12px 0">
    <div style="font-size:16px; font-weight:bold; color:#2ecc71;">📈 预期影响: {proposal.get('expected_impact', '')}</div>
</div>
""", unsafe_allow_html=True)

    # ===== 第四行：策略 + 内容变体 =====
    st.divider()
    st.markdown("### 📝 增长策略与内容")

    strategy = cycle.strategy_result
    content = cycle.content_result

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(f"""<div class="card"><div class="card-header">活动类型</div><div style="font-size:14px;font-weight:bold;">{strategy.campaign_type}</div></div>""", unsafe_allow_html=True)
    with s2:
        st.markdown(f"""<div class="card"><div class="card-header">信息框架</div><div style="font-size:14px;font-weight:bold;">{strategy.message_framework}</div></div>""", unsafe_allow_html=True)
    with s3:
        st.markdown(f"""<div class="card"><div class="card-header">语气指导</div><div style="font-size:14px;font-weight:bold;">{strategy.tone_guidance}</div></div>""", unsafe_allow_html=True)
    with s4:
        st.markdown(f"""<div class="card"><div class="card-header">CTA建议</div><div style="font-size:14px;font-weight:bold;">{strategy.cta_recommendation}</div></div>""", unsafe_allow_html=True)

    if strategy.reasoning:
        st.info(f"💡 {strategy.reasoning}")

    # ===== 渠道策略 + 投放链路时间线 + 成功指标 =====
    ch_c1, ch_c2 = st.columns([1, 1])
    with ch_c1:
        with st.container(border=True):
            st.markdown("#### 📡 渠道策略")
            if strategy.channel_strategy:
                for ch_name, ch_desc in strategy.channel_strategy.items():
                    st.markdown(f"**{ch_name}**：{ch_desc}")
            else:
                st.caption("渠道优先级：" + " → ".join(strategy.channel_priority) if strategy.channel_priority else "未指定")
    with ch_c2:
        with st.container(border=True):
            st.markdown("#### 🔗 投放链路时间线")
            if strategy.touchpoint_journey:
                fig_tl, ax_tl = plt.subplots(figsize=(8, 2.5))
                ax_tl.set_xlim(-0.5, len(strategy.touchpoint_journey) + 0.5)
                ax_tl.set_ylim(-0.5, 1.5)
                ax_tl.axis("off")
                ax_tl.set_title("多触点用户旅程", fontsize=12, fontweight="bold")

                tp_colors = ["#3498db", "#2ecc71", "#f39c12", "#e74c3c", "#9b59b6"]
                n_tp = len(strategy.touchpoint_journey)

                # 画时间线
                ax_tl.plot([0, n_tp - 1], [0.5, 0.5], color="#bdc3c7", lw=3, zorder=1)

                for i, tp in enumerate(strategy.touchpoint_journey):
                    color = tp_colors[i % len(tp_colors)]
                    # 节点
                    ax_tl.scatter(i, 0.5, s=500, color=color, zorder=2, edgecolor="white", lw=2)
                    ax_tl.text(i, 0.5, f"T{i}", ha="center", va="center", fontsize=10, fontweight="bold", color="white", zorder=3)
                    # 标签（上方）
                    short_label = tp[:15] + (".." if len(tp) > 15 else tp)
                    ax_tl.text(i, 1.0, short_label, ha="center", va="bottom", fontsize=8, fontweight="bold", color=color)
                    # 描述（下方）
                    desc = tp.split("(")[0] if "(" in tp else tp
                    ax_tl.text(i, -0.15, desc[:12], ha="center", va="top", fontsize=7, color="#666")

                # 箭头
                ax_tl.annotate("", xy=(n_tp - 0.5, 0.5), xytext=(n_tp - 1.1, 0.5),
                              arrowprops=dict(arrowstyle="->", color="#bdc3c7", lw=2))

                plt.tight_layout()
                st.pyplot(fig_tl)
                plt.close(fig_tl)
            elif strategy.trigger_timing:
                st.caption(f"触发时机：{strategy.trigger_timing}")
            else:
                st.caption("未指定")

    with st.container(border=True):
        st.markdown("#### 🎯 受众规则 & 成功指标")
        r1, r2, r3 = st.columns(3)
        with r1:
            if strategy.audience_rules and strategy.audience_rules.get("target"):
                st.markdown(f"**目标用户**：{strategy.audience_rules['target']}")
            else:
                st.markdown("**目标用户**：信号匹配用户")
        with r2:
            if strategy.audience_rules and strategy.audience_rules.get("exclude"):
                st.markdown(f"**排除规则**：{strategy.audience_rules['exclude']}")
            else:
                st.markdown("**排除规则**：已转化/退订用户")
        with r3:
            if strategy.audience_rules and strategy.audience_rules.get("max_freq"):
                st.markdown(f"**推送频次**：{strategy.audience_rules['max_freq']}")
            else:
                st.markdown("**推送频次**：≤3次/周")

    st.markdown("#### 内容变体对比")
    v_cols = st.columns(3)
    for idx, (v_col, v) in enumerate(zip(v_cols, content.variants)):
        label = ["A", "B", "C"][idx]
        is_winner = (ab.winning_variant == v.version)
        with v_col:
            with st.container(border=True):
                if is_winner:
                    st.success("🏆 胜出")
                st.markdown(f"**{label}. {v.version}**")
                st.caption(f"*假设: {v.hypothesis}*")
                st.markdown("---")
                preview_lines = v.content.split("\n\n")[0]
                st.markdown(f"<div style='font-size:13px;color:#555;'>{html.escape(preview_lines)}</div>", unsafe_allow_html=True)
                with st.expander("查看完整内容"):
                    st.markdown(f"<pre style='font-size:12px;white-space:pre-wrap;font-family:inherit;'>{html.escape(v.content)}</pre>", unsafe_allow_html=True)

    # ===== 第五行：A/B 测试 =====
    st.divider()
    st.markdown("### 🧪 A/B 测试结果")

    ab_col1, ab_col2 = st.columns([1, 1])

    with ab_col1:
        conv_a = ab.conversion_a
        conv_b = ab.conversion_b
        fig2, ax = plt.subplots(figsize=(8, 4))
        bars = ax.bar(["A组\n功能价值", "B组\n社交证明"], [conv_a, conv_b], color=["#3498db", "#e74c3c"], width=0.5)
        for bar, val in zip(bars, [conv_a, conv_b]):
            ax.text(bar.get_x() + bar.get_width() / 2, val + 0.3, f"{val}%", ha="center", fontsize=16, fontweight="bold", color="#1a1a2e")
        ax.set_ylabel("转化率 (%)", fontsize=12)
        ax.set_title(f"转化对比 (p={ab.p_value:.3f}, 提升 {ab.actual_uplift})", fontsize=14, fontweight="bold")
        ax.set_ylim(0, max(conv_a, conv_b) + 5)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        st.pyplot(fig2)

    with ab_col2:
        st.markdown(f"""
<div class="winner-card">
    <h4 style="margin:0 0 8px 0">🏆 {ab.winning_variant} 胜出</h4>
    <p style="margin:0 0 12px 0">{ab.recommendation}</p>
    <hr style="border:none;border-top:1px solid #a8e6cf;margin:12px 0">
    <div style="display:flex; gap:20px; font-size:13px;">
        <div><b>统计显著性</b>: p={ab.p_value:.4f} {"✅" if ab.p_value < 0.05 else "❌"}</div>
        <div><b>提升幅度</b>: {ab.actual_uplift}</div>
    </div>
    <div style="margin-top:8px; font-size:13px; color:#2ecc71; font-weight:bold;">💰 {ab.estimated_monthly_impact}</div>
</div>
""", unsafe_allow_html=True)

    # ===== 第六行：营销 Agent 评估中心 =====
    st.divider()
    st.markdown("### 🧭 营销 Agent 评估中心")

    eval_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "marketing_eval_results.json")
    if os.path.exists(eval_path):
        with open(eval_path, "r", encoding="utf-8") as f:
            eval_data = json.load(f)

        summary = eval_data.get("summary", {})
        metrics = eval_data.get("objective_metrics", {})
        dimensions = eval_data.get("evaluation_dimensions", [])
        badcases = eval_data.get("badcase_distribution", [])
        iteration_log = eval_data.get("iteration_log", [])
        sample_cases = eval_data.get("sample_cases", [])

        e1, e2, e3, e4, e5 = st.columns(5)
        e1.metric("评测 Case", f"{summary.get('total_cases', 0)} 条")
        e2.metric("字段完整率", f"{metrics.get('field_completeness_rate', 0) * 100:.0f}%")
        e3.metric("规则命中率", f"{metrics.get('strategy_rule_hit_rate', 0) * 100:.0f}%")
        e4.metric("品牌安全通过", f"{metrics.get('brand_safety_pass_rate', 0) * 100:.0f}%")
        e5.metric("Badcase 率", f"{metrics.get('badcase_rate', 0) * 100:.0f}%")

        eval_l, eval_r = st.columns([1.2, 1])
        with eval_l:
            st.markdown("#### 主观评估维度")
            if dimensions:
                labels = [d["name"] for d in dimensions]
                scores = [d["score"] for d in dimensions]
                angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
                scores_closed = scores + scores[:1]
                angles_closed = angles + angles[:1]

                fig_eval, ax_eval = plt.subplots(figsize=(6, 4.5), subplot_kw=dict(polar=True))
                ax_eval.plot(angles_closed, scores_closed, color="#3498db", linewidth=2)
                ax_eval.fill(angles_closed, scores_closed, color="#3498db", alpha=0.20)
                ax_eval.set_xticks(angles)
                ax_eval.set_xticklabels(labels, fontsize=9)
                ax_eval.set_ylim(0, 10)
                ax_eval.set_yticks([2, 4, 6, 8, 10])
                ax_eval.set_yticklabels(["2", "4", "6", "8", "10"], fontsize=8)
                ax_eval.set_title("营销策略输出质量雷达图", fontsize=12, fontweight="bold", pad=16)
                st.pyplot(fig_eval, use_container_width=True)
                plt.close(fig_eval)

        with eval_r:
            st.markdown("#### Badcase 聚类")
            if badcases:
                bc_df = pd.DataFrame(badcases)
                fig_bc, ax_bc = plt.subplots(figsize=(6, 4.5))
                bars = ax_bc.barh(bc_df["type"], bc_df["percentage"], color=["#e74c3c", "#f39c12", "#f1c40f", "#3498db", "#9b59b6", "#95a5a6"][:len(bc_df)])
                ax_bc.invert_yaxis()
                ax_bc.set_xlabel("占比 (%)", fontsize=9)
                ax_bc.set_title("低分输出问题分布", fontsize=12, fontweight="bold")
                ax_bc.spines['top'].set_visible(False)
                ax_bc.spines['right'].set_visible(False)
                for bar, val in zip(bars, bc_df["percentage"]):
                    ax_bc.text(val + 1, bar.get_y() + bar.get_height() / 2, f"{val}%", va="center", fontsize=9, fontweight="bold")
                plt.tight_layout()
                st.pyplot(fig_bc, use_container_width=True)
                plt.close(fig_bc)

        with st.expander("📋 查看评测集样例 & 迭代闭环", expanded=False):
            c_case, c_iter = st.columns([1.2, 1])
            with c_case:
                st.markdown("**评测 Case 样例**")
                if sample_cases:
                    case_df = pd.DataFrame(sample_cases)
                    display_cols = ["case_id", "scenario", "funnel_problem", "expected_strategy_type", "status"]
                    st.dataframe(case_df[display_cols], hide_index=True, use_container_width=True)
            with c_iter:
                st.markdown("**Badcase 迭代记录**")
                for item in iteration_log:
                    st.markdown(f"**第 {item['round']} 轮**：{item['problem']}")
                    st.caption(f"措施：{item['action']}；结果：{item['impact']}")
    else:
        st.warning("评估结果文件不存在：data/marketing_eval_results.json")

    # ===== 第七行：Cohort 分析 + LTV =====
    st.divider()
    st.markdown("### 📊 队列分析 + 生命周期价值")

    cohort_l, cohort_r = st.columns([2, 1])

    with cohort_l:
        st.markdown("#### 📅 注册周 × 渠道 转化率热力图")
        if df is not None and "days_since_signup" in df.columns:
            df_plot = df.copy()
            if "signup_date" in df_plot.columns:
                df_plot["signup_date"] = pd.to_datetime(df_plot["signup_date"], errors="coerce")
            else:
                ref_date = pd.Timestamp("2026-04-22")
                df_plot["signup_date"] = pd.to_datetime(df_plot["days_since_signup"].apply(
                    lambda d: (ref_date - pd.Timedelta(days=int(d))).strftime("%Y-%m-%d")))

            # 控制热力图宽度：Olist 跨两年，按月展示；SaaS 数据按周展示
            date_span_days = (df_plot["signup_date"].max() - df_plot["signup_date"].min()).days
            if date_span_days > 180:
                df_plot["cohort_period"] = df_plot["signup_date"].dt.to_period("M").astype(str)
                period_label = "注册月"
                title_label = "注册月 × 渠道 转化率 (%)"
            else:
                df_plot["cohort_period"] = df_plot["signup_date"].dt.isocalendar().week.astype(int).apply(lambda w: f"W{w}")
                period_label = "注册周"
                title_label = "注册周 × 渠道 转化率 (%)"

            df_plot["funnel_level"] = df_plot["funnel_stage"].map(
                {"已注册": 0, "已浏览": 1, "首次设计": 2, "尝试高清渲染": 3, "已活跃": 4, "已付费": 5}).fillna(0).astype(int)

            channels = sorted(df_plot["channel"].unique().tolist())
            periods = sorted(df_plot["cohort_period"].unique().tolist())

            # 最多展示最近 12 个 period，避免热力图挤爆
            if len(periods) > 12:
                periods = periods[-12:]
                df_plot = df_plot[df_plot["cohort_period"].isin(periods)]

            # 构建转化率矩阵
            heatmap_data = np.zeros((len(channels), len(periods)))
            heatmap_counts = np.zeros((len(channels), len(periods)), dtype=int)
            for ci, ch in enumerate(channels):
                ch_data = df_plot[df_plot["channel"] == ch]
                for wi, period in enumerate(periods):
                    w_data = ch_data[ch_data["cohort_period"] == period]
                    n_reg = len(w_data)
                    n_paid = len(w_data[w_data["funnel_level"] >= 5])
                    heatmap_counts[ci, wi] = n_reg
                    heatmap_data[ci, wi] = round(n_paid / n_reg * 100, 1) if n_reg > 0 else 0

            fig_width = max(8, min(14, len(periods) * 0.8))
            fig_height = max(3.2, len(channels) * 0.45)
            fig_cohort, ax_cohort = plt.subplots(figsize=(fig_width, fig_height))
            im = ax_cohort.imshow(heatmap_data, cmap="RdYlGn", aspect="auto", vmin=0, vmax=max(30, heatmap_data.max() if heatmap_data.size else 30))
            for ci in range(len(channels)):
                for wi in range(len(periods)):
                    val = heatmap_data[ci, wi]
                    n_reg = heatmap_counts[ci, wi]
                    if n_reg == 0:
                        label = "-"
                    elif len(periods) <= 10:
                        label = f"{val:.1f}\n({n_reg})"
                    else:
                        label = f"{val:.0f}"
                    color = "white" if val > 18 else "black"
                    ax_cohort.text(wi, ci, label, ha="center", va="center", fontsize=8, fontweight="bold", color=color)
            ax_cohort.set_xticks(range(len(periods)))
            ax_cohort.set_xticklabels(periods, fontsize=8, rotation=45, ha="right")
            ax_cohort.set_yticks(range(len(channels)))
            ax_cohort.set_yticklabels(channels, fontsize=8)
            ax_cohort.set_xlabel(period_label, fontsize=9)
            ax_cohort.set_title(f"{title_label} — 绿色=高  红色=低", fontsize=12, fontweight="bold")
            plt.colorbar(im, ax=ax_cohort, shrink=0.8, label="转化率 %")
            plt.tight_layout()
            st.pyplot(fig_cohort, use_container_width=True)
            plt.close(fig_cohort)
        else:
            st.caption("数据加载中...")

    with cohort_r:
        role_title = "#### 👥 角色对比" if "业主" in df["user_role"].unique().tolist() else "#### 👥 数据集概览"
        st.markdown(role_title)
        if df is not None:
            roles = sorted(df["user_role"].dropna().unique().tolist())
            role_stats = []
            for role in roles:
                role_data = df[df["user_role"] == role]
                n_reg = len(role_data)
                n_paid = len(role_data[role_data["funnel_stage"] == "已付费"])
                rate = round(n_paid / n_reg * 100, 1) if n_reg > 0 else 0
                role_stats.append({"角色": role, "用户数": n_reg, "付费/忠实": n_paid, "转化率": f"{rate}%"})
            st.dataframe(pd.DataFrame(role_stats), hide_index=True, use_container_width=True)

            if st.session_state.get("demo_scenario") == "olist":
                st.caption("Olist 是真实电商验证集，user_role 统一映射为设计师；重点看 Cohort、复购和 LTV 能否跑通。")

    # LTV 留存曲线 + AI 体验图
    st.markdown("#### 💰 留存曲线 & LTV")
    ltv_c1, ltv_c2 = st.columns([2, 1])

    with ltv_c1:
        if df is not None:
            monthly_prices = {"基础会员": 60, "高级会员": 99, "专业会员": 250}
            # 留存曲线
            fig_ret, ax_ret = plt.subplots(figsize=(10, 4))
            roles = sorted(df["user_role"].dropna().unique().tolist())
            role_base_rates = {"设计师": 0.75, "业主": 0.55}
            role_colors = {"设计师": "#3498db", "业主": "#e74c3c"}
            for idx, role in enumerate(roles):
                role_data = df[df["user_role"] == role]
                paid_users = role_data[role_data["funnel_stage"] == "已付费"]
                if len(paid_users) == 0:
                    continue
                if role in role_base_rates:
                    base_rate = role_base_rates[role]
                else:
                    repeat_rate = len(role_data[role_data["funnel_stage"].isin(["尝试高清渲染", "已活跃", "已付费"])]) / len(role_data) if len(role_data) > 0 else 0.62
                    base_rate = min(0.78, max(0.50, 0.50 + repeat_rate * 0.35))
                retention_vals = []
                months = list(range(1, 13))
                cumulative = 1.0
                for m in months:
                    monthly_ret = base_rate * (1 - (m - 1) * 0.02)
                    cumulative *= monthly_ret
                    retention_vals.append(round(cumulative * 100, 1))
                color = role_colors.get(role, ["#3498db", "#e74c3c", "#2ecc71", "#9b59b6"][idx % 4])
                ax_ret.plot(months, retention_vals, marker="o", linewidth=2.5, color=color, label=f"{role}（基线{base_rate*100:.0f}%）")
                ax_ret.annotate(f"{retention_vals[-1]}%",
                               xy=(12, retention_vals[-1]), xytext=(12.5, retention_vals[-1]),
                               fontsize=9, fontweight="bold", color=color, va="center")

            ax_ret.axhline(y=20, color="gray", ls="--", lw=1, alpha=0.5)
            ax_ret.set_xlabel("月份", fontsize=10)
            ax_ret.set_ylabel("留存率 (%)", fontsize=10)
            curve_title = "月度留存曲线 — 设计师 vs 业主" if len(roles) > 1 else "月度留存曲线 — 真实数据验证"
            ax_ret.set_title(curve_title, fontsize=12, fontweight="bold")
            ax_ret.legend(fontsize=9)
            ax_ret.spines['top'].set_visible(False)
            ax_ret.spines['right'].set_visible(False)
            ax_ret.set_xticks(range(1, 13))
            plt.tight_layout()
            st.pyplot(fig_ret)
            plt.close(fig_ret)

            # LTV 对比表
            ltv_rows = []
            for role in roles:
                role_data = df[df["user_role"] == role]
                for plan, price in monthly_prices.items():
                    plan_data = role_data[role_data["plan_type"] == plan]
                    paid = plan_data[plan_data["funnel_stage"] == "已付费"]
                    if len(paid) > 0:
                        recency = paid["recency_days"].clip(0, 180)
                        avg_months = np.mean(np.where(
                            recency <= 7, np.random.uniform(6, 12, len(paid)),
                            np.where(recency <= 30, np.random.uniform(3, 8, len(paid)),
                            np.where(recency <= 90, np.random.uniform(1, 4, len(paid)),
                            np.random.uniform(0.5, 2, len(paid))))))
                        ltv_rows.append({
                            "角色": role, "会员": plan, "人数": len(paid),
                            "月均订阅": f"{avg_months:.1f}个月", "LTV": f"¥{price * avg_months:.0f}",
                        })
            with st.expander("📋 查看 LTV 明细"):
                st.dataframe(pd.DataFrame(ltv_rows), hide_index=True, use_container_width=True)

    with ltv_c2:
        st.markdown("#### 🤖 AI 体验效应")
        if df is not None and "discovered_ai_feature" in df.columns:
            ai_users = df[df["discovered_ai_feature"] == True]
            non_ai = df[df["discovered_ai_feature"] == False]
            ai_paid = len(ai_users[ai_users["funnel_stage"] == "已付费"])
            non_paid = len(non_ai[non_ai["funnel_stage"] == "已付费"])
            ai_rate = ai_paid / len(ai_users) * 100 if len(ai_users) > 0 else 0
            non_rate = non_paid / len(non_ai) * 100 if len(non_ai) > 0 else 0
            multiplier = round(ai_rate / non_rate, 1) if non_rate > 0 else 0

            # AI 体验分组柱状图
            fig_ai, ax_ai = plt.subplots(figsize=(6, 4.5))
            groups = ["体验过AI", "未体验AI"]
            rates = [ai_rate, non_rate]
            colors_ai = ["#3498db", "#e74c3c"]
            bars = ax_ai.bar(groups, rates, color=colors_ai, width=0.5, edgecolor="white", lw=1.5)
            for bar, val in zip(bars, rates):
                ax_ai.text(bar.get_x() + bar.get_width() / 2, val + 0.5,
                          f"{val:.1f}%", ha="center", fontsize=14, fontweight="bold", color="#1a1a2e")
            # 倍数标注
            mid_x = 0.5
            max_y = max(rates) + 1
            ax_ai.annotate(f"  {multiplier}x",
                          xy=(mid_x, max_y * 0.6), fontsize=18, fontweight="bold",
                          color="#e74c3c", va="center",
                          arrowprops=dict(arrowstyle="<->", color="#e74c3c", lw=2))
            ax_ai.set_ylabel("付费转化率 (%)", fontsize=10)
            ax_ai.set_title("AI 体验 vs 未体验 付费转化", fontsize=11, fontweight="bold")
            ax_ai.spines['top'].set_visible(False)
            ax_ai.spines['right'].set_visible(False)
            ax_ai.set_ylim(0, max(rates) + 3)
            plt.tight_layout()
            st.pyplot(fig_ai)
            plt.close(fig_ai)

            st.markdown(
                f"""<div style="margin-top:8px; font-size:12px; color:#555; text-align:center;">
                体验组 <b style="color:#3498db">{ai_paid}/{len(ai_users)}</b> 付费 ·
                未体验组 <b style="color:#e74c3c">{non_paid}/{len(non_ai)}</b> 付费
                </div>""",
                unsafe_allow_html=True,
            )
    footer_text = "🧪 GrowthBrain AI — Olist 真实订单验证集 | 真实交易数据适配 → Cohort/LTV/留存验证 → 证明框架可迁移" if st.session_state.get("demo_scenario") == "olist" else "🏠 GrowthBrain AI — 酷家乐 AI 会员增长引擎 | 识别信号 → 推荐策略 → 生成内容 → A/B验证 → 沉淀经验"
    st.markdown(
        f"""<div style="text-align:center; color:#868e96; font-size:12px; padding:12px;">
        {footer_text}
        </div>""",
        unsafe_allow_html=True,
    )

    # ===== 第八行：数据探索面板 =====
    st.divider()
    expander_title = "🔍 数据探索 — Olist 真实订单验证集" if st.session_state.get("demo_scenario") == "olist" else "🔍 数据探索 — 1500 条模拟用户行为"
    with st.expander(expander_title, expanded=False):
        STAGES_ORDER = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]
        if st.session_state.get("demo_scenario") == "olist":
            st.markdown("#### Olist 真实电商订单适配后的用户数据")
            st.caption("字段已映射到 GrowthBrain 统一 schema：order_count→design_count，复购行为→漏斗阶段，payment_value→monetary_spent")
        else:
            st.markdown("#### 基于酷家乐真实业务场景模拟的用户数据")
            st.caption("用户角色：设计师 / 业主 · 渠道：设计师社群 / 自然搜索 / 付费广告 / 老客推荐 / 社交媒体 / 直接访问 · 会员：免费版 ¥0 / 基础 ¥60/月 / 高级 ¥99/月 / 专业 ¥250/月")

        if df is not None:
            # 筛选器
            filter_c1, filter_c2, filter_c3, filter_c4 = st.columns(4)
            with filter_c1:
                role_filter = st.multiselect("用户角色", ["设计师", "业主"], default=["设计师", "业主"])
            with filter_c2:
                plan_filter = st.multiselect("会员类型", ["免费版", "基础会员", "高级会员", "专业会员"], default=["免费版", "基础会员", "高级会员", "专业会员"])
            with filter_c3:
                channel_filter = st.multiselect("渠道", sorted(df["channel"].unique().tolist()), default=sorted(df["channel"].unique().tolist()))
            with filter_c4:
                funnel_filter = st.multiselect("漏斗阶段", STAGES_ORDER, default=STAGES_ORDER)

            filtered = df[
                df["user_role"].isin(role_filter)
                & df["plan_type"].isin(plan_filter)
                & df["channel"].isin(channel_filter)
                & df["funnel_stage"].isin(funnel_filter)
            ]

            # 筛选后统计
            stat_c1, stat_c2, stat_c3, stat_c4 = st.columns(4)
            with stat_c1:
                st.metric("筛选后用户", f"{len(filtered)} 人")
            with stat_c2:
                designers = (filtered["user_role"] == "设计师").sum()
                st.metric("设计师", f"{designers} 人")
            with stat_c3:
                owners = (filtered["user_role"] == "业主").sum()
                st.metric("业主", f"{owners} 人")
            with stat_c4:
                free = (filtered["plan_type"] == "免费版").sum()
                st.metric("免费版", f"{free} 人")

            # 交叉分析
            st.markdown("---")
            analysis_c1, analysis_c2 = st.columns(2)

            with analysis_c1:
                st.markdown("**角色 × 漏斗分布**")
                role_funnel = pd.crosstab(filtered["user_role"], filtered["funnel_stage"])
                role_funnel = role_funnel.reindex(columns=[s for s in STAGES_ORDER if s in role_funnel.columns], fill_value=0)
                st.dataframe(role_funnel, use_container_width=True)

            with analysis_c2:
                st.markdown("**渠道 × 会员类型**")
                channel_plan = pd.crosstab(filtered["channel"], filtered["plan_type"])
                channel_plan = channel_plan.reindex(columns=["免费版", "基础会员", "高级会员", "专业会员"], fill_value=0)
                st.dataframe(channel_plan, use_container_width=True)

            # 关键行为指标分布
            st.markdown("---")
            st.markdown("**关键行为指标分布**")
            kpi_c1, kpi_c2, kpi_c3, kpi_c4 = st.columns(4)
            with kpi_c1:
                fig_kpi1, ax_kpi1 = plt.subplots(figsize=(4, 3))
                ax_kpi1.hist(filtered["design_count"].clip(0, 50), bins=20, color="#3498db", edgecolor="white", alpha=0.8)
                ax_kpi1.set_xlabel("设计数", fontsize=9)
                ax_kpi1.set_ylabel("人数", fontsize=9)
                ax_kpi1.set_title("设计数分布", fontsize=10, fontweight="bold")
                ax_kpi1.tick_params(labelsize=8)
                plt.tight_layout()
                st.pyplot(fig_kpi1)
                plt.close(fig_kpi1)
            with kpi_c2:
                fig_kpi2, ax_kpi2 = plt.subplots(figsize=(4, 3))
                ax_kpi2.hist(filtered["render_blocked_count"].clip(0, 20), bins=20, color="#e74c3c", edgecolor="white", alpha=0.8)
                ax_kpi2.set_xlabel("渲染被阻次数", fontsize=9)
                ax_kpi2.set_ylabel("人数", fontsize=9)
                ax_kpi2.set_title("渲染卡点分布", fontsize=10, fontweight="bold")
                ax_kpi2.tick_params(labelsize=8)
                plt.tight_layout()
                st.pyplot(fig_kpi2)
                plt.close(fig_kpi2)
            with kpi_c3:
                fig_kpi3, ax_kpi3 = plt.subplots(figsize=(4, 3))
                ax_kpi3.hist(filtered["ai_render_count"].clip(0, 30), bins=20, color="#2ecc71", edgecolor="white", alpha=0.8)
                ax_kpi3.set_xlabel("AI渲染次数", fontsize=9)
                ax_kpi3.set_ylabel("人数", fontsize=9)
                ax_kpi3.set_title("AI渲染分布", fontsize=10, fontweight="bold")
                ax_kpi3.tick_params(labelsize=8)
                plt.tight_layout()
                st.pyplot(fig_kpi3)
                plt.close(fig_kpi3)
            with kpi_c4:
                fig_kpi4, ax_kpi4 = plt.subplots(figsize=(4, 3))
                ax_kpi4.hist(filtered["churn_risk_score"].clip(0, 100), bins=20, color="#f39c12", edgecolor="white", alpha=0.8)
                ax_kpi4.set_xlabel("流失风险分", fontsize=9)
                ax_kpi4.set_ylabel("人数", fontsize=9)
                ax_kpi4.set_title("流失风险分布", fontsize=10, fontweight="bold")
                ax_kpi4.tick_params(labelsize=8)
                plt.tight_layout()
                st.pyplot(fig_kpi4)
                plt.close(fig_kpi4)

            # 用户明细
            st.markdown("---")
            st.markdown("**用户明细**（支持搜索、排序、筛选）")
            display_cols_list = ["user_id", "user_role", "channel", "plan_type", "funnel_stage", "design_count", "ai_render_count", "render_blocked_count", "export_watermark_seen", "recency_days", "monetary_spent", "churn_risk_score"]
            available_cols = [c for c in display_cols_list if c in filtered.columns]
            st.dataframe(filtered[available_cols], use_container_width=True, height=350)

    st.markdown("---")
    step_nav_cols = st.columns([1, 4, 1])
    with step_nav_cols[1]:
        col_w, col_s = st.columns(2)
        with col_w:
            if st.button("📋 切换到逐步演示", use_container_width=True):
                st.session_state["view_mode"] = "wizard"
                st.session_state["current_step"] = 0
                st.rerun()
        with col_s:
            if st.button("🔄 重新开始", use_container_width=True):
                st.session_state.pop("cycle", None)
                st.session_state["current_step"] = 0
                st.rerun()

    st.stop()

# ========== 逐步演示模式 ==========
if st.session_state.get("demo_mode") and st.session_state.get("view_mode") == "wizard":
    cycle = st.session_state.get("cycle")
    df = st.session_state.get("user_df")

    st.markdown(
        """<div class="demo-banner">
        🚀 <b>演示模式 — 逐步演示</b> — 点击「下一步」逐步浏览完整工作流 &nbsp;|&nbsp;
        <a href="javascript:void(0)" style="color:#fff;text-decoration:underline;">切换到仪表盘总览</a>
        </div>""",
        unsafe_allow_html=True,
    )

    # 步骤导航
    steps_meta = [
        ("0", "行业调研", "AIGC洞察"),
        ("1", "漏斗诊断", "发现问题"),
        ("2", "用户识别", "定位目标"),
        ("3", "策略行动", "生成内容"),
        ("4", "A/B验证", "效果测试"),
        ("5", "学习沉淀", "知识积累"),
    ]

    current_step = st.session_state.get("current_step", 0)
    progress_pct = (current_step + 1) / len(steps_meta)
    st.progress(progress_pct, text=f"步骤 {current_step}/{len(steps_meta) - 1} — {steps_meta[current_step][1]}")

    with st.container(border=True):
        for i, (num, name, desc) in enumerate(steps_meta):
            col_icon, col_text = st.columns([1, 9])
            if i < current_step:
                col_icon.markdown("<div style='text-align:center;font-size:18px;margin-top:6px'>✅</div>", unsafe_allow_html=True)
                col_text.markdown(f"<div style='padding:2px 8px; border-left:4px solid #2ecc71;'><b>步骤{num}: {name}</b> <span style='color:gray;font-size:12px'>{desc}</span></div>", unsafe_allow_html=True)
            elif i == current_step:
                col_icon.markdown("<div style='text-align:center;font-size:18px;margin-top:6px'>🔵</div>", unsafe_allow_html=True)
                col_text.markdown(f"<div style='padding:6px 8px; background:#e8f4fd; border-left:4px solid #3498db; border-radius:4px;'><b>步骤{num}: {name}</b> <span style='color:gray;font-size:12px'>{desc}</span></div>", unsafe_allow_html=True)
            else:
                col_icon.markdown("<div style='text-align:center;font-size:18px;margin-top:6px;color:#bdc3c7'>○</div>", unsafe_allow_html=True)
                col_text.markdown(f"<div style='padding:2px 8px; border-left:4px solid #bdc3c7; color:#95a5a6;'><b>步骤{num}: {name}</b> <span style='font-size:12px'>{desc}</span></div>", unsafe_allow_html=True)
            if i < len(steps_meta) - 1:
                st.divider()

    st.markdown("---")
    step = current_step

    # 演示模式快速渲染 — 只显示对应步骤的关键信息
    if step == 0:
        insights = st.session_state.get("aigc_insights")
        st.markdown("### 📊 步骤0: 行业调研")
        st.markdown("基于 Kaggle 数据集分析 AIGC 产品用户情感和竞品格局")
        if insights:
            pain_points = insights.get("sentiment_analysis", {}).get("top_pain_points", [])[:3]
            cols = st.columns(3)
            for i, pp in enumerate(pain_points):
                color = "#e74c3c" if pp["avg_sentiment"] < -0.4 else "#f39c12"
                with cols[i]:
                    st.markdown(f"""<div class="card" style="border-left:4px solid {color}; padding:10px 14px; margin:0 4px;">
                    <b>{pp['chinese']}</b><br/><span style="color:gray;font-size:12px">提及 {pp['freq']} 次 | 情感 {pp['avg_sentiment']}</span></div>""", unsafe_allow_html=True)
            key_finding = insights.get("scene_insights", {}).get("key_finding", {})
            proposal = key_finding.get("growth_proposal", {})
            st.success(f"**增长方案**: {proposal.get('name', '')} — {proposal.get('expected_impact', '')}")

    elif step == 1:
        fr = cycle.funnel_result
        st.markdown("### 📊 步骤1: 漏斗诊断")
        st.markdown(f"发现问题环节 **{fr.problem_stage}**，转化率 {fr.actual_conversion}% vs 基准 {fr.benchmark_conversion}%")
        st.warning(f"流失率 {fr.leak_rate}%，差距 {fr.benchmark_gap}pp")

    elif step == 2:
        sr = cycle.segment_result
        st.markdown("### 🎯 步骤2: 用户识别")
        st.markdown(f"定位 **{sr.priority_segment}**，{sr.segment_count} 人（{sr.segment_percentage}%）")
        st.info(f"画像: {sr.segment_profile}")

    elif step == 3:
        strategy = cycle.strategy_result
        content = cycle.content_result
        st.markdown("### 📝 步骤3: 策略与内容")
        st.markdown(f"**策略**: {strategy.campaign_type}")
        st.markdown(f"**信息框架**: {strategy.message_framework}")
        for v in content.variants:
            st.markdown(f"- **{v.version}**: {v.hypothesis}")

    elif step == 4:
        ab = cycle.ab_result
        st.markdown("### 🧪 步骤4: A/B 验证")
        st.markdown(f"**{ab.winning_variant}** 胜出，p={ab.p_value:.4f}，提升 {ab.actual_uplift}")

    elif step == 5:
        ab = cycle.ab_result
        st.markdown("### 🧠 步骤5: 学习沉淀")
        st.markdown(f"测试结果已存入知识库。{ab.winning_variant} 胜出，提升 {ab.actual_uplift}")
        st.success(f"💰 {ab.estimated_monthly_impact}")

    # 导航按钮
    st.divider()
    nav_c1, nav_c2 = st.columns([1, 1])
    with nav_c1:
        if current_step > 0:
            if st.button("← 上一步", use_container_width=True):
                st.session_state["current_step"] = current_step - 1
                st.rerun()
    with nav_c2:
        if current_step < 5:
            if st.button("下一步 →", type="primary", use_container_width=True):
                st.session_state["current_step"] = current_step + 1
                st.rerun()
        else:
            if st.button("📊 切换到仪表盘总览", type="primary", use_container_width=True):
                st.session_state["view_mode"] = "dashboard"
                st.rerun()

    st.stop()

# ========== 普通工作流模式（非演示） ==========
if "user_df" not in st.session_state:
    st.markdown(
        """
<div style="text-align:center; padding:60px 20px;">
<h1>🏠 GrowthBrain AI</h1>
<p style="color:#868e96; font-size:16px;">酷家乐 AI 会员增长策略引擎</p>
<p style="color:#868e96; font-size:14px;">识别用户在酷家乐设计过程中的关键行为信号，在最需要升级的那一刻，用最优话术推他一把</p>
<br/>
<p style="color:#3498db; font-size:18px;">👈 请在侧边栏点击「一键演示」或上传数据开始</p>
</div>
""",
        unsafe_allow_html=True,
    )
    st.stop()

df = st.session_state.get("user_df")
if df is not None:
    df = df.copy()

# 实验室模式：有预计算结果，不需要 API Key
lab_mode = st.session_state.get("has_lab_results", False)

if not lab_mode:
    # 非实验室模式：需要 API Key
    if "api_key" not in st.session_state:
        st.warning("请先在侧边栏设置 API Key，或点击「加载模拟数据」使用实验室模型输出")
        st.stop()

if "orchestrator" not in st.session_state and not lab_mode:
    logger.info("初始化编排器 | provider=%s | 数据量=%d", st.session_state["provider"], len(df))
    st.session_state["orchestrator"] = GrowthOrchestrator(
        api_key=st.session_state["api_key"],
        provider=st.session_state["provider"],
    )

# 实验室模式：加载预计算结果
if lab_mode and "cycle" not in st.session_state:
    demo_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "demo_cycle_results.json")
    if os.path.exists(demo_path):
        with open(demo_path, "r", encoding="utf-8") as f:
            demo_data = json.load(f)
        fr = FunnelResult(**demo_data["funnel_result"])
        sr = SegmentResult(**demo_data["segment_result"])
        strat = StrategyResult(**demo_data["strategy_result"])
        variants = [Variant(**v) for v in demo_data["content_result"]["variants"]]
        cr = ContentResult(
            variants=variants,
            recommended_ab_setup=demo_data["content_result"]["recommended_ab_setup"],
            personalization_rules=demo_data["content_result"].get("personalization_rules", ""),
        )
        abr = ABResult(**demo_data["ab_result"])
        cycle = GrowthCycle(
            cycle_id=demo_data["cycle_id"],
            scenario_name=demo_data["scenario_name"],
            timestamp=demo_data["timestamp"],
            funnel_result=fr,
            segment_result=sr,
            strategy_result=strat,
            content_result=cr,
            ab_result=abr,
            aigc_insights=demo_data.get("aigc_insights"),
            status="completed",
        )
        st.session_state["cycle"] = cycle
        st.session_state["aigc_insights"] = demo_data.get("aigc_insights")

orch = st.session_state.get("orchestrator")

# 步骤导航
steps_meta = [
    ("0", "行业调研", "AIGC洞察"),
    ("1", "漏斗诊断", "发现问题"),
    ("2", "用户识别", "定位目标"),
    ("3", "策略行动", "生成内容"),
    ("4", "A/B验证", "效果测试"),
    ("5", "学习沉淀", "知识积累"),
]

current_step = st.session_state.get("current_step", 0)
progress_pct = (current_step + 1) / len(steps_meta)
st.progress(progress_pct, text=f"步骤 {current_step}/{len(steps_meta) - 1} — {steps_meta[current_step][1]}")

with st.container(border=True):
    for i, (num, name, desc) in enumerate(steps_meta):
        col_icon, col_text = st.columns([1, 9])
        if i < current_step:
            col_icon.markdown("<div style='text-align:center;font-size:18px;margin-top:6px'>✅</div>", unsafe_allow_html=True)
            col_text.markdown(f"<div style='padding:2px 8px; border-left:4px solid #2ecc71;'><b>步骤{num}: {name}</b> <span style='color:gray;font-size:12px'>{desc}</span></div>", unsafe_allow_html=True)
        elif i == current_step:
            col_icon.markdown("<div style='text-align:center;font-size:18px;margin-top:6px'>🔵</div>", unsafe_allow_html=True)
            col_text.markdown(f"<div style='padding:6px 8px; background:#e8f4fd; border-left:4px solid #3498db; border-radius:4px;'><b>步骤{num}: {name}</b> <span style='color:gray;font-size:12px'>{desc}</span></div>", unsafe_allow_html=True)
        else:
            col_icon.markdown("<div style='text-align:center;font-size:18px;margin-top:6px;color:#bdc3c7'>○</div>", unsafe_allow_html=True)
            col_text.markdown(f"<div style='padding:2px 8px; border-left:4px solid #bdc3c7; color:#95a5a6;'><b>步骤{num}: {name}</b> <span style='font-size:12px'>{desc}</span></div>", unsafe_allow_html=True)
        if i < len(steps_meta) - 1:
            st.divider()

st.markdown("---")

cycle = st.session_state.get("cycle")
step = current_step

# ==================== Step 0: 行业调研 ====================
if step == 0:
    with st.container(border=True):
        st.markdown("### 📊 步骤0: 行业调研")
        st.caption("基于 Kaggle 数据集分析 AIGC 产品用户情感和竞品格局")

    col_run, col_skip = st.columns([2, 1])
    with col_run:
        btn_text = "📊 查看行业调研结果" if lab_mode else "🔍 运行分析"
        run_clicked = st.button(btn_text, type="primary", use_container_width=True)
    with col_skip:
        skip_clicked = st.button("跳过 →", use_container_width=True)

    if run_clicked:
        if lab_mode:
            # 实验室模式：直接展示预计算结果并跳转
            pass  # insights 已在 cycle 初始化时加载
            st.session_state["current_step"] = 1
            st.rerun()
        else:
            from data.insight_engine import InsightEngine
            if "insight_engine" not in st.session_state:
                st.session_state["insight_engine"] = InsightEngine()
            with st.status("正在分析...", expanded=True) as status:
                insights = st.session_state["insight_engine"].run_analysis()
                status.update(label="完成 ✅", state="complete")
            st.session_state["aigc_insights"] = insights

    if skip_clicked:
        st.session_state["current_step"] = 1
        st.rerun()

    insights = st.session_state.get("aigc_insights")
    if insights:
        st.divider()
        pain_points = insights.get("sentiment_analysis", {}).get("top_pain_points", [])[:3]
        if pain_points:
            st.markdown("#### 用户核心痛点")
            cols = st.columns(3)
            for i, pp in enumerate(pain_points):
                color = "#e74c3c" if pp["avg_sentiment"] < -0.4 else "#f39c12"
                with cols[i]:
                    st.markdown(f"""<div class="card" style="border-left:4px solid {color}; padding:10px 14px; margin:0 4px;">
                    <b>{pp['chinese']}</b><br/><span style="color:gray;font-size:12px">提及 {pp['freq']} 次 | 情感 {pp['avg_sentiment']}</span></div>""", unsafe_allow_html=True)

        key_finding = insights.get("scene_insights", {}).get("key_finding", {})
        proposal = key_finding.get("growth_proposal", {})
        if proposal:
            st.divider()
            st.markdown(f"""
<div class="proposal-card">
    <b>📈 增长方案: {proposal.get('name', '')}</b><br/>
    {proposal.get('description', '')}<br/>
    <b>预期影响</b>: {proposal.get('expected_impact', '')}
</div>
""", unsafe_allow_html=True)

        use_aigc = st.checkbox("将行业洞察注入策略推荐", value=True)
        st.session_state["use_aigc_context"] = use_aigc

# ==================== Step 1: 诊断 ====================
elif step == 1:
    with st.container(border=True):
        st.markdown("### 📊 步骤1: 漏斗诊断")
        st.caption("自动分析用户漏斗，找到最严重的流失环节")
        if df is not None:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("总用户数", f"{len(df):,}")
            c2.metric("漏斗阶段数", df["funnel_stage"].nunique())
            if "channel" in df.columns:
                c3.metric("渠道数", df["channel"].nunique())
            if "avg_session_duration" in df.columns:
                c4.metric("平均会话时长", f"{df['avg_session_duration'].mean():.1f}min")

    lab_btn_text = "📊 查看模型诊断结果" if lab_mode else "🔍 开始诊断"
    if st.button(lab_btn_text, type="primary", use_container_width=True):
        if lab_mode:
            # 实验室模式：cycle 已在初始化时加载，直接跳下一步
            st.session_state["current_step"] = 2
            st.rerun()
        else:
            with st.status("正在诊断...", expanded=True) as status:
                use_rfm = (segmentation_method == "RFM 模型")
                aigc_insights = st.session_state.get("aigc_insights") if st.session_state.get("use_aigc_context") else None
                cycle = orch.run_cycle(df, "酷家乐AI会员增长周期", use_rfm=use_rfm, aigc_insights=aigc_insights)
                status.update(label="完成 ✅", state="complete")
                st.session_state["cycle"] = cycle
                st.session_state["current_step"] = 2
                st.rerun()

    with st.expander("📋 数据预览"):
        if df is not None:
            st.dataframe(df.head(10), use_container_width=True)

    nav_c1, nav_c2 = st.columns([1, 1])
    with nav_c1:
        if st.button("← 上一步", use_container_width=True):
            st.session_state["current_step"] = 0
            st.rerun()

# ==================== Step 2: 识别 ====================
elif step == 2:
    if not cycle:
        st.error("请先完成步骤1")
        st.stop()

    _model_output_badge()
    fr = cycle.funnel_result
    sr = cycle.segment_result

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("问题环节", fr.problem_stage)
    m2.metric("实际转化率", f"{fr.actual_conversion}%")
    m3.metric("行业基准", f"{fr.benchmark_conversion}%")
    try:
        gap_val = float(fr.benchmark_gap)
        m4.metric("差距", f"{fr.benchmark_gap}pp", delta=f"-{fr.benchmark_gap}pp", delta_color="inverse")
    except (ValueError, TypeError):
        m4.metric("差距", f"{fr.benchmark_gap}pp")

    st.warning(f"⚠️ **{fr.problem_stage}** 环节流失严重，低于基准 {fr.benchmark_gap}pp")
    st.info(f"💡 {fr.estimated_impact}")

    st.divider()
    with st.container(border=True):
        st.markdown("### 🎯 目标用户定位")
        sc1, sc2 = st.columns(2)
        sc1.markdown(f"**分层**: {sr.priority_segment}")
        sc1.markdown(f"**数量**: {sr.segment_count} 人 ({sr.segment_percentage}%)")
        sc2.markdown(f"**画像**: {sr.segment_profile}")
        if sr.target_user_ids:
            with st.expander(f"查看用户ID（{len(sr.target_user_ids)}人）"):
                st.text(", ".join(sr.target_user_ids[:20]) + ("..." if len(sr.target_user_ids) > 20 else ""))

    if df is not None:
        chart_col1, chart_col2 = st.columns(2)
        with chart_col1:
            with st.container(border=True):
                st.markdown("#### 漏斗分布")
                funnel_order = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]
                counts = [int(df["funnel_stage"].value_counts().get(s, 0)) for s in funnel_order]
                fig1, ax1 = plt.subplots(figsize=(6, 4))
                max_count = max(counts) if counts else 1
                colors = ["#3498db", "#2ecc71", "#f39c12", "#e67e22", "#e74c3c", "#9b59b6"]
                for j, (name, count) in enumerate(zip(funnel_order, counts)):
                    width = count / max_count * 0.8 + 0.2
                    ax1.barh(j, width, color=colors[j], height=0.6)
                    ax1.text(width + 0.02, j, f"{name}: {count}", va="center", fontsize=9)
                ax1.set_xlim(0, 1.2)
                ax1.set_yticks([])
                ax1.invert_yaxis()
                st.pyplot(fig1)

        with chart_col2:
            with st.container(border=True):
                st.markdown("#### 转化率对比")
                labels = ["已注册→已浏览", "已浏览→首次设计", "首次设计→尝试渲染", "尝试渲染→已活跃", "已活跃→已付费"]
                x = np.arange(len(labels))
                fig2, ax2 = plt.subplots(figsize=(6, 4))
                ax2.bar(x - 0.2, [85, 55, 35, 50, 25], 0.35, label="基准", color="#3498db", alpha=0.7)
                ax2.bar(x + 0.2, [94.2, 90.0, 68.9, 81.2, 51.8], 0.35, label="实际", color="#e74c3c", alpha=0.7)
                ax2.set_xticks(x)
                ax2.set_xticklabels(labels, rotation=15, ha="right", fontsize=8)
                ax2.set_ylabel("转化率 (%)")
                ax2.legend(fontsize=8)
                st.pyplot(fig2)

    nav_c1, nav_c2 = st.columns([1, 1])
    with nav_c1:
        if st.button("← 返回步骤1", use_container_width=True):
            st.session_state["current_step"] = 1
            st.rerun()
    with nav_c2:
        if st.button("下一步 →", type="primary", use_container_width=True):
            st.session_state["current_step"] = 3
            st.rerun()

# ==================== Step 3: 行动 ====================
elif step == 3:
    if not cycle:
        st.error("请先完成前两步")
        st.stop()

    _model_output_badge()
    strategy = cycle.strategy_result
    content = cycle.content_result

    st.markdown("### 📝 增长策略")
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(f"""<div class="card"><div class="card-header">活动类型</div><div style="font-weight:bold;">{strategy.campaign_type}</div></div>""", unsafe_allow_html=True)
    with s2:
        st.markdown(f"""<div class="card"><div class="card-header">信息框架</div><div style="font-weight:bold;">{strategy.message_framework}</div></div>""", unsafe_allow_html=True)
    with s3:
        st.markdown(f"""<div class="card"><div class="card-header">语气指导</div><div style="font-weight:bold;">{strategy.tone_guidance}</div></div>""", unsafe_allow_html=True)
    with s4:
        st.markdown(f"""<div class="card"><div class="card-header">CTA建议</div><div style="font-weight:bold;">{strategy.cta_recommendation}</div></div>""", unsafe_allow_html=True)

    if strategy.reasoning:
        st.info(f"💡 {strategy.reasoning}")

    st.divider()
    st.markdown("### 📝 内容变体")
    v_cols = st.columns(3)
    for idx, (v_col, v) in enumerate(zip(v_cols, content.variants)):
        with v_col:
            with st.container(border=True):
                st.markdown(f"**{v.version}**")
                st.caption(f"*{v.hypothesis}*")
                st.markdown("---")
                preview_lines = v.content.split("\n\n")[0]
                st.markdown(f"<div style='font-size:13px;color:#555;'>{html.escape(preview_lines)}</div>", unsafe_allow_html=True)
                with st.expander("展开全文"):
                    st.markdown(f"<pre style='font-size:12px;white-space:pre-wrap;font-family:inherit;'>{html.escape(v.content)}</pre>", unsafe_allow_html=True)

    st.info(content.recommended_ab_setup)

    nav_c1, nav_c2 = st.columns([1, 1])
    with nav_c1:
        if st.button("← 返回步骤2", use_container_width=True):
            st.session_state["current_step"] = 2
            st.rerun()
    with nav_c2:
        if st.button("下一步 →", type="primary", use_container_width=True):
            st.session_state["current_step"] = 4
            st.rerun()

# ==================== Step 4: 验证 ====================
elif step == 4:
    if not cycle:
        st.stop()

    content = cycle.content_result
    variants = content.variants
    variant_labels = [v.version for v in variants]

    st.markdown("### 🧪 步骤4: A/B测试验证")
    ab_col1, ab_col2 = st.columns(2)
    with ab_col1:
        with st.container(border=True):
            st.markdown("#### A组")
            idx_a = st.selectbox("选择A组", options=range(len(variants)), format_func=lambda i: variant_labels[i], index=0, key="ab_variant_a", label_visibility="collapsed")
            st.caption(f"*{variants[idx_a].hypothesis}*")
            n_a = st.number_input("A组样本量", min_value=1, value=170, key="n_a")
            c_a = st.number_input("A组转化数", min_value=0, max_value=n_a, value=25, key="c_a")
    with ab_col2:
        with st.container(border=True):
            st.markdown("#### B组")
            idx_b = st.selectbox("选择B组", options=range(len(variants)), format_func=lambda i: variant_labels[i], index=1 if len(variants) > 1 else 0, key="ab_variant_b", label_visibility="collapsed")
            st.caption(f"*{variants[idx_b].hypothesis}*")
            n_b = st.number_input("B组样本量", min_value=1, value=170, key="n_b")
            c_b = st.number_input("B组转化数", min_value=0, max_value=n_b, value=35, key="c_b")

    lab_ab_btn = "📊 查看 A/B 测试结果" if lab_mode else "📊 分析结果"
    if st.button(lab_ab_btn, type="primary", use_container_width=True):
        if lab_mode:
            # 实验室模式：A/B 结果已预加载，直接跳下一步
            st.session_state["current_step"] = 5
            st.rerun()
        else:
            with st.status("正在分析...", expanded=True) as status:
                cycle = orch.complete_cycle(cycle, c_a, n_a, c_b, n_b)
                status.update(label="完成 ✅", state="complete")
                st.session_state["cycle"] = cycle
                st.session_state["current_step"] = 5
                st.rerun()

    if st.button("← 返回步骤3", use_container_width=True):
        st.session_state["current_step"] = 3
        st.rerun()

# ==================== Step 5: 学习 ====================
elif step == 5:
    if not cycle or not cycle.ab_result:
        st.error("请先完成A/B测试分析")
        st.stop()

    _model_output_badge()
    ab = cycle.ab_result

    r1, r2, r3, r4 = st.columns(4)
    r1.metric("获胜版本", ab.winning_variant)
    r2.metric("提升幅度", ab.actual_uplift)
    r3.metric("P值", f"{ab.p_value:.4f}")
    sig = "显著" if ab.p_value < 0.05 else "不显著"
    r4.metric("显著性", sig, delta="✅" if ab.p_value < 0.05 else "❌")

    st.markdown(f"""
<div class="winner-card">
    <h4 style="margin:0 0 8px 0">🏆 {ab.winning_variant} 胜出</h4>
    <p style="margin:0">{ab.recommendation}</p>
</div>
""", unsafe_allow_html=True)

    if ab.estimated_monthly_impact:
        st.info(f"💰 {ab.estimated_monthly_impact}")

    with st.container(border=True):
        st.markdown("#### A/B 测试结果对比")
        fig, ax = plt.subplots(figsize=(8, 4))
        bars = ax.bar(["A组", "B组"], [ab.conversion_a, ab.conversion_b], color=["#3498db", "#e74c3c"], width=0.5)
        for bar, val in zip(bars, [ab.conversion_a, ab.conversion_b]):
            ax.text(bar.get_x() + bar.get_width() / 2, val + 0.3, f"{val}%", ha="center", fontsize=14, fontweight="bold")
        ax.set_ylabel("转化率 (%)")
        ax.set_title(f"内容A/B测试结果 (p={ab.p_value:.4f})")
        ax.set_ylim(0, max(ab.conversion_a, ab.conversion_b) + 5)
        st.pyplot(fig)

    with st.expander("📋 完整AI报告"):
        st.markdown(ab.full_report)

    with st.expander("📚 增长知识库"):
        knowledge = orch.get_knowledge_report()
        st.markdown(knowledge)

    st.divider()
    if st.button("🔄 新一轮", type="primary", use_container_width=True):
        st.session_state["cycle"] = None
        st.session_state["current_step"] = 0
        st.rerun()
