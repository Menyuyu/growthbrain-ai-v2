"""
Cohort 分析 Agent
按注册周 × 渠道 / 角色维度拆解转化率，识别"拉新质量下降"的根因。

核心功能：
- 队列分析：同周注册的用户在不同渠道的转化差异
- 维度下钻：定位拉低整体转化率的群体
- 趋势对比：本周 vs 上周的转化率变化

对应面试 Case 1：拉新活动导致转化率下降
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional


class CohortAgent:
    """Cohort 队列分析 Agent"""

    # 漏斗阶段顺序（用于计算转化率）
    FUNNEL_ORDER = ["已注册", "已浏览", "首次设计", "尝试高清渲染", "已活跃", "已付费"]

    def analyze(self, df: pd.DataFrame) -> dict:
        """
        执行 Cohort 分析

        输入：用户数据 DataFrame（含 signup_date, channel, user_role, funnel_stage）
        输出：cohort 转化率表、质量预警、维度下钻结果
        """
        if df is None or df.empty:
            return self._empty_result()

        # 确保有 signup_date
        if "signup_date" not in df.columns:
            # 如果没有 signup_date，用 days_since_signup 模拟
            if "days_since_signup" in df.columns:
                ref_date = datetime(2026, 4, 22)
                df = df.copy()
                df["signup_date"] = df["days_since_signup"].apply(
                    lambda d: (ref_date - pd.Timedelta(days=int(d))).strftime("%Y-%m-%d")
                )
            else:
                return self._empty_result()

        # 解析注册日期
        df = df.copy()
        df["signup_date"] = pd.to_datetime(df["signup_date"])

        # 计算注册周（以周一为起始）
        df["signup_week"] = df["signup_date"].dt.isocalendar().week.astype(int)
        df["signup_week_label"] = df["signup_date"].dt.to_period("W").apply(lambda r: r.start_time).dt.strftime("%m-%d")

        # 计算 funnel level（已注册=0, 已付费=5）
        stage_level = {s: i for i, s in enumerate(self.FUNNEL_ORDER)}
        df["funnel_level"] = df["funnel_stage"].map(stage_level).fillna(0).astype(int)

        # 1. Cohort × 渠道 转化率热力图数据
        cohort_channel = self._cohort_by_channel(df)

        # 2. Cohort × 角色 转化率热力图数据
        cohort_role = self._cohort_by_role(df)

        # 3. 质量预警：哪些 cohort 的转化率显著低于基线
        quality_alert = self._detect_quality_drop(df)

        # 4. 维度下钻：拉低整体转化率的 Top 群体
        drag_analysis = self._find_conversion_drags(df)

        # 5. 周环比趋势
        weekly_trend = self._weekly_trend(df)

        return {
            "cohort_channel": cohort_channel,    # 注册周 × 渠道 转化率
            "cohort_role": cohort_role,           # 注册周 × 角色 转化率
            "quality_alert": quality_alert,       # 质量预警
            "drag_analysis": drag_analysis,       # 维度下钻
            "weekly_trend": weekly_trend,         # 周环比趋势
        }

    def _cohort_by_channel(self, df: pd.DataFrame) -> dict:
        """注册周 × 渠道 转化率"""
        channels = sorted(df["channel"].unique().tolist())
        weeks = sorted(df["signup_week"].unique().tolist())

        result = {}
        for ch in channels:
            ch_data = df[df["channel"] == ch]
            week_rates = {}
            for w in weeks:
                w_data = ch_data[ch_data["signup_week"] == w]
                n_reg = len(w_data)
                if n_reg == 0:
                    continue
                n_paid = len(w_data[w_data["funnel_level"] >= 5])
                week_rates[w] = {
                    "registered": n_reg,
                    "paid": n_paid,
                    "conversion_rate": round(n_paid / n_reg * 100, 1) if n_reg > 0 else 0,
                }
            result[ch] = week_rates

        return result

    def _cohort_by_role(self, df: pd.DataFrame) -> dict:
        """注册周 × 角色 转化率"""
        roles = ["设计师", "业主"]
        weeks = sorted(df["signup_week"].unique().tolist())

        result = {}
        for role in roles:
            role_data = df[df["user_role"] == role]
            week_rates = {}
            for w in weeks:
                w_data = role_data[role_data["signup_week"] == w]
                n_reg = len(w_data)
                if n_reg == 0:
                    continue
                n_paid = len(w_data[w_data["funnel_level"] >= 5])
                week_rates[w] = {
                    "registered": n_reg,
                    "paid": n_paid,
                    "conversion_rate": round(n_paid / n_reg * 100, 1) if n_reg > 0 else 0,
                }
            result[role] = week_rates

        return result

    def _detect_quality_drop(self, df: pd.DataFrame) -> list:
        """检测哪些 cohort 的转化率低于整体基线"""
        overall_paid = len(df[df["funnel_level"] >= 5])
        overall_reg = len(df)
        baseline_rate = overall_paid / overall_reg * 100 if overall_reg > 0 else 0

        alerts = []

        # 按渠道检测
        for ch in df["channel"].unique():
            ch_data = df[df["channel"] == ch]
            ch_rate = len(ch_data[ch_data["funnel_level"] >= 5]) / len(ch_data) * 100
            if ch_rate < baseline_rate * 0.7:  # 低于基线 70% 视为预警
                alerts.append({
                    "type": "渠道",
                    "name": ch,
                    "conversion_rate": round(ch_rate, 1),
                    "baseline": round(baseline_rate, 1),
                    "gap": round(ch_rate - baseline_rate, 1),
                    "user_count": len(ch_data),
                })

        # 按角色检测
        for role in df["user_role"].unique():
            role_data = df[df["user_role"] == role]
            role_rate = len(role_data[role_data["funnel_level"] >= 5]) / len(role_data) * 100
            if role_rate < baseline_rate * 0.7:
                alerts.append({
                    "type": "角色",
                    "name": role,
                    "conversion_rate": round(role_rate, 1),
                    "baseline": round(baseline_rate, 1),
                    "gap": round(role_rate - baseline_rate, 1),
                    "user_count": len(role_data),
                })

        return alerts

    def _find_conversion_drags(self, df: pd.DataFrame) -> dict:
        """找到拉低整体转化率的 Top 群体"""
        overall_paid = len(df[df["funnel_level"] >= 5])
        overall_reg = len(df)
        overall_rate = overall_paid / overall_reg * 100 if overall_reg > 0 else 0

        # 按渠道 × 角色组合分析
        combos = []
        for ch in df["channel"].unique():
            for role in df["user_role"].unique():
                combo_data = df[(df["channel"] == ch) & (df["user_role"] == role)]
                n_reg = len(combo_data)
                if n_reg == 0:
                    continue
                n_paid = len(combo_data[combo_data["funnel_level"] >= 5])
                rate = n_paid / n_reg * 100
                weight = n_reg / overall_reg * 100
                # 拖拽贡献 = 权重 × (该群体率 - 整体率)
                drag = weight * (rate - overall_rate) / 100
                combos.append({
                    "channel": ch,
                    "user_role": role,
                    "registered": n_reg,
                    "paid": n_paid,
                    "conversion_rate": round(rate, 1),
                    "weight_pct": round(weight, 1),
                    "drag_contribution": round(drag, 2),
                })

        # 按拖拽贡献排序（负值越大=拉低越多）
        combos.sort(key=lambda x: x["drag_contribution"])

        return {
            "overall_rate": round(overall_rate, 1),
            "top_drags": combos[:5],   # 拉低最多的 5 个群体
            "top_contributors": sorted(combos, key=lambda x: -x["drag_contribution"])[:5],  # 贡献最多的
        }

    def _weekly_trend(self, df: pd.DataFrame) -> list:
        """注册周转化率趋势"""
        weeks = sorted(df["signup_week"].unique().tolist())
        trend = []
        for w in weeks:
            w_data = df[df["signup_week"] == w]
            n_reg = len(w_data)
            n_paid = len(w_data[w_data["funnel_level"] >= 5])
            n_activated = len(w_data[w_data["funnel_level"] >= 2])  # 首次设计
            trend.append({
                "week": w,
                "registered": n_reg,
                "activated": n_activated,
                "paid": n_paid,
                "activation_rate": round(n_activated / n_reg * 100, 1) if n_reg > 0 else 0,
                "conversion_rate": round(n_paid / n_reg * 100, 1) if n_reg > 0 else 0,
            })
        return trend

    def _empty_result(self) -> dict:
        return {
            "cohort_channel": {},
            "cohort_role": {},
            "quality_alert": [],
            "drag_analysis": {"overall_rate": 0, "top_drags": [], "top_contributors": []},
            "weekly_trend": [],
        }
