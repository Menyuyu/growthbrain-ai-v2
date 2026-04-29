"""
转化契机识别 Agent
扫描用户行为信号，识别高转化意图用户，推荐推送动作。

借鉴 YouMind 截流策略：在用户已经在找 AI 功能的那一刻拦截。

核心思路：不是事后看报表，而是在用户操作链路中实时捕捉转化契机。
"""

import pandas as pd


class OpportunityAgent:
    """转化契机识别 Agent"""

    # 两类信号源
    SIGNALS = {
        # A. 转化契机信号（内部行为）
        "pro_feature_blocked": {
            "name": "高清渲染被限制",
            "desc": "用户尝试高清渲染但被免费版1K/带水印限制",
            "intent_level": "高",
            "recommended_action": "推送基础会员 ¥60/月 = 每天2元，308次高清渲染",
            "timing": "用户完成渲染操作后推送",
        },
        "render_blocked": {
            "name": "卡渲染质量",
            "desc": "反复使用低清渲染但不满意效果",
            "intent_level": "高",
            "recommended_action": "推送3次免费高清渲染体验",
            "timing": "用户完成渲染操作后推送",
        },
        "style_switch_frequent": {
            "name": "卡风格",
            "desc": "短时间内频繁切换风格但不满意",
            "intent_level": "高",
            "recommended_action": "推送AI风格迁移一键换风格",
            "timing": "用户切换风格第3次时推送",
        },
        "lighting_adjust_long": {
            "name": "卡灯光",
            "desc": "手动调整灯光耗时过长",
            "intent_level": "中",
            "recommended_action": "推送AI灯光优化30秒匹配最佳方案",
            "timing": "用户调整灯光超过30分钟时推送",
        },
        "active_no_ai": {
            "name": "活跃未触达AI",
            "desc": "完成多个设计但从未体验AI功能",
            "intent_level": "中",
            "recommended_action": "引导首次AI体验，赠送1次免费渲染",
            "timing": "用户完成设计并保存后推送",
        },
        "export_low_repeated": {
            "name": "导出面积/质量受限",
            "desc": "反复导出低清图或面积超限（免费版≤60m²）",
            "intent_level": "中",
            "recommended_action": "推送高级会员 ¥99/月，不限面积导出",
            "timing": "用户导出低清图时推送",
        },

        # B. 截流信号（借鉴 YouMind 策略）
        "ai_feature_search": {
            "name": "搜索AI关键词",
            "desc": "用户主动搜索AI渲染/AI风格等关键词",
            "intent_level": "极高",
            "recommended_action": "直接引导体验，搜到了就让他试",
            "timing": "搜索结果页立即展示体验入口",
        },
        "new_user_first_design": {
            "name": "新用户首次设计完成",
            "desc": "新用户完成第一个设计并保存",
            "intent_level": "中",
            "recommended_action": "截流引导AI体验，展示产品差异化",
            "timing": "设计保存成功后弹窗",
        },
        "competitor_comparison": {
            "name": "竞品对比页访问",
            "desc": "用户访问酷家乐vs三维家等对比内容",
            "intent_level": "中",
            "recommended_action": "展示AI差异化优势",
            "timing": "浏览对比页后推送",
        },
    }

    def __init__(self):
        self.signal_results = []

    def scan(self, df: pd.DataFrame) -> list:
        """
        扫描用户画像 + 行为汇总数据，识别高转化意图用户。

        适配 Level 1（用户画像）+ Level 2（行为汇总）数据，
        不需要实时事件流也能跑。

        Args:
            df: 用户数据 DataFrame（需包含 mock_users_kujiale.csv 中的字段）

        Returns:
            list[dict]: 高转化意图用户列表
        """
        opportunities = []
        seen_user_ids = set()

        def add_opp(uid, signal_key, detail, score_override=None):
            if uid in seen_user_ids:
                return
            seen_user_ids.add(uid)
            sig = self.SIGNALS[signal_key]
            opportunities.append({
                "user_id": uid,
                "signal": signal_key,
                "signal_name": sig["name"],
                "signal_detail": detail,
                "intent_level": sig["intent_level"],
                "intent_score": score_override if score_override else min(0.95, 0.5 + (1 if sig["intent_level"] == "极高" else 0.5) * 0.3),
                "recommended_action": sig["recommended_action"],
                "timing": sig["timing"],
                "user_profile": self._build_profile(df[df["user_id"] == uid].iloc[0]),
            })

        # ===== 规则1: 搜索AI关键词（截流信号，意图最高） =====
        if "ai_feature_search_count" in df.columns:
            search_users = df[df["ai_feature_search_count"] >= 1]
            for _, row in search_users.iterrows():
                add_opp(
                    row["user_id"], "ai_feature_search",
                    f'主动搜索AI功能{int(row["ai_feature_search_count"])}次但未使用，有强烈转化意图',
                    score_override=min(0.95, 0.75 + int(row["ai_feature_search_count"]) * 0.05),
                )

        # ===== 规则2: 频繁切换风格（截流信号） =====
        if "style_switch_count" in df.columns:
            style_users = df[df["style_switch_count"] >= 4]
            for _, row in style_users.iterrows():
                add_opp(
                    row["user_id"], "style_switch_frequent",
                    f'手动切换风格{int(row["style_switch_count"])}次但不满意，适合AI一键换风格',
                    score_override=min(0.85, 0.55 + int(row["style_switch_count"]) * 0.03),
                )

        # ===== 规则3: 高清渲染被限制（强转化信号） =====
        if "pro_feature_blocked_count" in df.columns:
            blocked = df[df["pro_feature_blocked_count"] >= 2]
            for _, row in blocked.iterrows():
                add_opp(
                    row["user_id"], "pro_feature_blocked",
                    f'高清渲染被限制{int(row["pro_feature_blocked_count"])}次，免费版仅支持1K低清',
                    score_override=min(0.90, 0.60 + int(row["pro_feature_blocked_count"]) * 0.05),
                )

        # ===== 规则4: 卡渲染（完成多个设计但未用AI渲染） =====
        if "ai_render_count" in df.columns and "design_count" in df.columns:
            render_blocked = df[
                (df["ai_render_count"] == 0)
                & (df["design_count"] >= 3)
                & (df["export_count"] >= 2)
            ]
            for _, row in render_blocked.iterrows():
                add_opp(
                    row["user_id"], "render_blocked",
                    f'完成{int(row["design_count"])}个设计，导出{int(row["export_count"])}次，但从未用AI渲染',
                    score_override=min(0.85, 0.50 + int(row["design_count"]) * 0.04),
                )

        # ===== 规则5: 活跃未触达AI（设计≥3但没发现AI功能） =====
        if "discovered_ai_feature" in df.columns and "design_count" in df.columns:
            active_no_ai = df[
                (df["design_count"] >= 3)
                & (df["discovered_ai_feature"] == False)
                & (df["recency_days"] <= 7)
            ]
            for _, row in active_no_ai.iterrows():
                add_opp(
                    row["user_id"], "active_no_ai",
                    f'完成{int(row["design_count"])}个设计，最近{int(row["recency_days"])}天活跃，但未发现AI功能',
                    score_override=min(0.75, 0.40 + int(row["design_count"]) * 0.04),
                )

        # ===== 规则6: 截流信号 - 新用户首次设计完成 =====
        if "has_completed_core_action" in df.columns and "days_since_signup" in df.columns:
            mask = (
                (df["has_completed_core_action"] == True)
                & (df["days_since_signup"] <= 7)
                & (df["design_count"] >= 1)
                & (df["design_count"] <= 3)
            )
            if "ai_render_count" in df.columns:
                mask = mask & (df["ai_render_count"] == 0)
            new_users = df[mask]
            for _, row in new_users.iterrows():
                add_opp(
                    row["user_id"], "new_user_first_design",
                    f'新用户，注册{int(row["days_since_signup"])}天，完成{int(row["design_count"])}个设计',
                    score_override=0.60,
                )

        # ===== 规则7: 导出受限（反复低清导出或面积超限） =====
        if "export_count" in df.columns and "plan_type" in df.columns:
            export_limited = df[
                (df["export_count"] >= 3)
                & (df["plan_type"].isin(["免费版"]))
                & (df["recency_days"] <= 14)
            ]
            for _, row in export_limited.iterrows():
                add_opp(
                    row["user_id"], "export_low_repeated",
                    f'导出{int(row["export_count"])}次，免费版限制1K低清+水印，面积≤60m²',
                    score_override=min(0.70, 0.40 + int(row["export_count"]) * 0.04),
                )

        # 按意图分数降序排列
        opportunities.sort(key=lambda x: -x["intent_score"])

        self.signal_results = opportunities
        return opportunities

    def get_summary(self) -> dict:
        """获取信号识别摘要"""
        if not self.signal_results:
            return {"total": 0, "by_signal": {}, "by_intent": {}, "estimated_conversion": 0}

        by_signal = {}
        for o in self.signal_results:
            sig = o["signal_name"]
            by_signal[sig] = by_signal.get(sig, 0) + 1

        by_intent = {}
        for o in self.signal_results:
            level = o["intent_level"]
            by_intent[level] = by_intent.get(level, 0) + 1

        # 预估转化（按意图强度加权）
        intent_weights = {"极高": 0.35, "高": 0.25, "中": 0.15, "低": 0.05}
        estimated = sum(
            intent_weights.get(o["intent_level"], 0.1)
            for o in self.signal_results
        )

        return {
            "total": len(self.signal_results),
            "by_signal": by_signal,
            "by_intent": by_intent,
            "estimated_conversion": round(estimated),
        }

    def get_top_opportunities(self, n: int = 20) -> list:
        """获取 Top N 高转化意图用户"""
        return self.signal_results[:n]

    def _build_profile(self, row: pd.Series) -> str:
        """生成用户画像摘要"""
        parts = []
        plan = row.get("plan_type", "")
        if plan:
            parts.append(plan)

        design = row.get("design_count", 0)
        if design > 0:
            parts.append(f"{int(design)}个设计")

        recency = row.get("recency_days", -1)
        if recency >= 0:
            if recency <= 7:
                parts.append("最近7天活跃")
            elif recency <= 30:
                parts.append(f"最近{int(recency)}天活跃")
            else:
                parts.append(f"{int(recency)}天未活跃")

        ai_render = row.get("ai_render_count", -1)
        if ai_render >= 0 and ai_render == 0:
            parts.append("未使用AI")

        return "，".join(parts) if parts else "未知"
