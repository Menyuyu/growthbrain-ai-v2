"""
策略推荐Agent
连接"转化契机"和"怎么卖AI会员"的桥梁
根据用户行为信号和分层结果，推荐AI会员售卖策略
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.llm_client import LLMClient
from core.data_models import FunnelResult, SegmentResult, StrategyResult


class StrategyAgent:
    """AI会员售卖策略推荐Agent"""

    # AI会员售卖策略知识库（对齐酷家乐真实定价体系）
    SELL_STRATEGIES = {
        "pro_feature_blocked": {
            "问题": "高清渲染被限制，免费版仅支持1K低清+水印",
            "策略方向": "展示基础会员性价比，¥60/月 = 每天2元，308次高清渲染",
            "话术方向": "你已经在用这个功能了，基础会员 ¥60/月 享受308次高清渲染/月",
            "体验额度": "3次免费高清渲染（3K）",
            "转化路径": "体验高清效果 → 对比低清差距 → 转化 ¥60/月 基础会员",
            "推荐渠道": ["应用内弹窗", "站内信", "邮件"],
            "信息框架": ["价格锚点（每天2元）", "效果对比（1K vs 3K）", "限时权益"],
            "语气": "直接、实用，强调'你已经离基础会员很近了'",
            "投放时机": "设计完成页停留>10s时、渲染失败弹窗后、连续2次低清导出后",
            "多触点序列": ["站内信预告(当天)", "应用内弹窗(第1天未完成设计时)", "邮件挽回(第3天未点击)"],
            "渠道适配": {"应用内弹窗": "渲染对比图(1K vs 3K) + 立即体验按钮", "站内信": "短文案(100字) + 领取体验券按钮", "邮件": "完整价值展示(300字) + 同行案例 + 限时优惠码"},
            "排除规则": "近7天已付费用户不发、已退订用户不发、当日已推送>2次不发、注册<1天不发",
            "成功指标": "点击率>8%、体验使用率>40%、7日转化率>15%、体验→付费转化>20%",
        },
        "render_blocked": {
            "问题": "反复低清渲染但不满意效果",
            "策略方向": "让用户先感受到高清渲染的惊艳效果",
            "话术方向": "你的设计用3K高清渲染效果会更好，看看效果",
            "体验额度": "1次免费高清渲染（自动用用户最近的设计作品）",
            "转化路径": "看到自己的设计变惊艳 → 想再用 → 转化基础会员",
            "推荐渠道": ["设计完成页弹窗", "站内信"],
            "信息框架": ["作品对比（渲染前/后）", "一键体验"],
            "语气": "鼓励型，强调作品质量提升",
            "投放时机": "低清渲染完成后停留页面>5s、连续2次渲染同一设计但手动调细节",
            "多触点序列": ["渲染完成页即时弹窗", "站内信(第2天回访)", "邮件(第5天未回访)"],
            "渠道适配": {"设计完成页弹窗": "自动用用户当前设计生成1K vs 3K对比图 + 一键体验", "站内信": "你的设计XX很适合高清出图，看看效果 + 体验入口", "邮件": "案例展示(3个设计师高清渲染前后对比) + 免费体验"},
            "排除规则": "已使用过赠送体验额度且未转化的用户冷却7天、当日已触发同类弹窗不发",
            "成功指标": "弹窗点击率>25%、体验使用率>60%、7日转化率>18%",
        },
        "style_switch_frequent": {
            "问题": "频繁切换风格但不满意",
            "策略方向": "展示AI风格迁移的一键效果",
            "话术方向": "不需要手动调，AI一键换风格",
            "体验额度": "2次免费AI风格迁移",
            "转化路径": "体验一键换风格 → 保存偏好 → 基础会员可无限使用",
            "推荐渠道": ["设计编辑器内提示", "站内信"],
            "信息框架": ["前后对比", "省时效果"],
            "语气": "解决问题型，强调效率",
            "投放时机": "1小时内切换风格≥3次时、设计保存后编辑器侧边栏",
            "多触点序列": ["编辑器内提示(即时)", "站内信(完成设计后)", "邮件(第3天分享AI风格案例)"],
            "渠道适配": {"编辑器内提示": "检测到你在换风格，试试AI一键迁移(现代/北欧/日式) → 立即体验", "站内信": "AI风格迁移上线，你的作品用XX风格效果很好，免费体验2次", "邮件": "AI风格迁移教程 + 设计师案例 + 体验额度"},
            "排除规则": "已使用过AI风格迁移功能的用户不发、当日推送频次超限不发",
            "成功指标": "内提示点击率>15%、AI风格迁移使用率>30%、7日转化率>12%",
        },
        "lighting_adjust_long": {
            "问题": "手动调整灯光耗时过长",
            "策略方向": "推送AI灯光优化",
            "话术方向": "不用手动调，AI 30秒匹配最佳灯光方案",
            "体验额度": "2次免费AI灯光优化",
            "转化路径": "AI灯光效果好 → 体验AI其他功能 → 升级基础会员",
            "推荐渠道": ["设计编辑器内提示", "站内信"],
            "信息框架": ["时间对比（手动30min vs AI 30s）"],
            "语气": "效率导向型",
            "投放时机": "灯光调整面板开启>10分钟时、设计保存后编辑器侧边栏",
            "多触点序列": ["编辑器内提示(即时)", "站内信(完成设计后推荐AI灯光)", "邮件(第4天AI灯光案例)"],
            "渠道适配": {"编辑器内提示": "灯光调不好？AI 30秒自动匹配最佳方案 → 体验", "站内信": "你的设计灯光可以一键优化，AI 30秒出效果，免费体验", "邮件": "AI灯光优化功能介绍 + 3个设计师案例 + 2次免费体验"},
            "排除规则": "已使用过AI灯光优化的用户冷却3天、当日推送频次超限不发",
            "成功指标": "内提示点击率>10%、AI灯光使用率>25%、7日转化率>10%",
        },
        "active_no_ai": {
            "问题": "活跃用户但从未体验过AI/高清渲染",
            "策略方向": "引导首次体验，打破认知盲区",
            "话术方向": "你还没试过高清渲染？你的设计水平用它效果会更好",
            "体验额度": "3次免费高清渲染",
            "转化路径": "首次体验 → 发现价值 → 持续使用 → 转化基础会员",
            "推荐渠道": ["站内信", "邮件", "设计完成页推荐"],
            "信息框架": ["功能介绍", "同行案例", "零门槛体验"],
            "语气": "引导型，强调'你可能不知道这个功能'",
            "投放时机": "用户完成第3个设计且从未使用AI时、设计完成页底部推荐",
            "多触点序列": ["站内信预告(当天)", "设计完成页推荐(下次设计完成时)", "邮件(第3天未点击)"],
            "渠道适配": {"站内信": "你可能不知道：你的设计可以用AI一键高清渲染，3次免费体验 → 去看看", "设计完成页推荐": "猜你喜欢：AI高清渲染，30秒让作品大变样 → 立即体验", "邮件": "设计师都在用AI渲染(案例对比图) + 3次免费体验邀请"},
            "排除规则": "注册<3天不发(新手引导已覆盖)、已明确关闭AI推荐的用户不发",
            "成功指标": "站内信打开率>15%、体验使用率>35%、首次体验→二次使用>50%、7日转化率>12%",
        },
        "export_low_repeated": {
            "问题": "反复导出低清图，免费版面积≤60m²限制",
            "策略方向": "展示高级会员 ¥99/月，不限面积施工图导出 + 6K全景图",
            "话术方向": "高级会员 ¥99/月，不限面积导出 + 6K全景图，出图效率翻倍",
            "体验额度": "1次免费高清导出（不限面积）",
            "转化路径": "看到高清效果 → 对比低清差距 → 转化 ¥99/月 高级会员",
            "推荐渠道": ["导出页面提示", "站内信"],
            "信息框架": ["质量对比", "专业形象", "面积不受限"],
            "语气": "专业导向，强调作品质量",
            "投放时机": "导出操作完成时、低清导出后预览页面停留>5s",
            "多触点序列": ["导出页即时提示(即时)", "站内信(第1天)", "邮件(第4天对比案例)"],
            "渠道适配": {"导出页面提示": "当前导出为低清版，高级会员可导出6K高清 + 不限面积施工图 → 了解高级会员", "站内信": "你的设计作品适合高清导出，不限面积 + 6K画质，1次免费体验", "邮件": "高级会员权益清单(施工图/全景图/不限面积) + 高清vs低清对比案例"},
            "排除规则": "已升级高级会员以上不发、导出页面弹窗每日≤1次",
            "成功指标": "页面提示点击率>12%、体验使用率>45%、7日转化率>10%",
        },
        "ai_feature_search": {
            "问题": "用户主动搜索AI功能但还没体验",
            "策略方向": "搜到了就让他试，直接展示效果",
            "话术方向": "搜到了？直接试试，30秒出效果",
            "体验额度": "3次免费高清渲染",
            "转化路径": "搜索 → 立即体验 → 觉得好用 → 转化基础会员 ¥60/月",
            "推荐渠道": ["搜索结果页", "应用内弹窗"],
            "信息框架": ["立即体验", "零门槛"],
            "语气": "直接、高效，不说废话",
            "投放时机": "搜索结果页底部即时展示、搜索后返回设计编辑器时弹窗",
            "多触点序列": ["搜索结果页即时展示(即时)", "编辑器弹窗(返回时)", "站内信(第2天未体验)"],
            "渠道适配": {"搜索结果页": "AI渲染功能介绍(2句话) + 立即体验按钮，放在搜索结果底部", "编辑器弹窗": "你搜的AI渲染来了，3次免费体验 → 立即使用", "站内信": "你还在找AI渲染？点这里直接体验，3次免费"},
            "排除规则": "已体验过AI渲染的用户不发搜索结果",
            "成功指标": "搜索结果页点击率>30%、体验使用率>70%、7日转化率>20%",
        },
        "new_user_first_design": {
            "问题": "新用户刚完成首个设计",
            "策略方向": "截流引导高清渲染体验，建立产品差异化认知",
            "话术方向": "恭喜完成第一个设计！试试高清渲染看看效果",
            "体验额度": "1次免费高清渲染",
            "转化路径": "首次体验 → 建立好印象 → 持续使用 → 转化",
            "推荐渠道": ["设计完成页弹窗", "新手引导序列"],
            "信息框架": ["欢迎 + 功能推荐", "零门槛"],
            "语气": "欢迎型，热情但不啰嗦",
            "投放时机": "设计保存成功页面即时展示、新手引导第2步(首次设计完成后)",
            "多触点序列": ["设计完成页弹窗(即时)", "新手引导序列(第1天)", "站内信(第3天回访)"],
            "渠道适配": {"设计完成页弹窗": "恭喜完成第一个设计！试试高清渲染，效果会惊艳到你 → 免费体验", "新手引导序列": "步骤2/5：试试AI高清渲染，你的作品值得更好看", "站内信": "你的第一个设计作品很棒，高清渲染会让它更精彩，还有2次免费体验"},
            "排除规则": "非首次设计不发此信号、已体验过AI渲染不发",
            "成功指标": "完成页弹窗点击率>35%、体验使用率>65%、7日回访率>40%",
        },
        "competitor_comparison": {
            "问题": "用户访问竞品对比内容",
            "策略方向": "展示酷家乐渲染效率和质量的差异化优势",
            "话术方向": "酷家乐渲染速度比同类产品快3倍，效果更清晰",
            "体验额度": "3次免费高清渲染",
            "转化路径": "体验差异化 → 建立认知 → 转化基础会员",
            "推荐渠道": ["站内信", "对比页引导"],
            "信息框架": ["功能对比", "效率优势"],
            "语气": "自信、专业，不贬低竞品",
            "投放时机": "访问竞品对比页完成后、站内搜索竞品名称后",
            "多触点序列": ["对比页引导(即时)", "站内信(第1天)", "邮件(第3天案例对比)"],
            "渠道适配": {"对比页引导": "酷家乐AI渲染优势：30秒出图/3K画质/308次/月 → 免费体验", "站内信": "想了解酷家乐和同类产品的区别？试试我们的AI高清渲染，3次免费", "邮件": "酷家乐 vs 同类产品功能对比表 + 设计师真实案例 + 体验邀请"},
            "排除规则": "已付费用户不发、当日推送频次超限不发",
            "成功指标": "对比页引导点击率>10%、体验使用率>25%、7日转化率>8%",
        },
    }

    # 用户分层策略映射（保留但调整语气）
    SEGMENT_STRATEGIES = {
        "高价值用户": {
            "触达优先级": "最高",
            "策略基调": "VIP专属感",
            "推荐动作": ["专属AI功能体验额度", "新品内测邀请", "年度VIP活动"],
        },
        "潜力用户": {
            "触达优先级": "高",
            "策略基调": "引导转化",
            "推荐动作": ["免费AI体验额度", "功能对比展示", "同行案例"],
        },
        "发展用户": {
            "触达优先级": "中",
            "策略基调": "持续教育",
            "推荐动作": ["AI功能教程", "案例分享", "社区参与"],
        },
        "一般用户": {
            "触达优先级": "低",
            "策略基调": "低成本维护",
            "推荐动作": ["自动化站内信", "产品更新通知"],
        },
        "流失预警": {
            "触达优先级": "最高",
            "策略基调": "紧急挽回",
            "推荐动作": ["专属AI体验挽回", "满意度调研", "限时优惠"],
        },
        "流失用户": {
            "触达优先级": "中",
            "策略基调": "低成本召回",
            "推荐动作": ["重大更新通知", "回归优惠", "选择性放弃"],
        },
    }

    def __init__(self, client: LLMClient = None):
        self.client = client or LLMClient()
        self.history = []

    def recommend(
        self,
        funnel_result: FunnelResult,
        segment_result: SegmentResult,
        aigc_insights: dict = None,
        growth_memory=None,
        opportunity_signal: dict = None,
    ) -> StrategyResult:
        """
        基于转化契机信号和分层结果推荐AI会员售卖策略

        Args:
            funnel_result: 漏斗诊断结果（保留兼容）
            segment_result: 用户分层结果
            aigc_insights: AIGC 行业洞察（可选）
            growth_memory: 增长记忆（可选，用于读取历史经验）
            opportunity_signal: 转化契机信号（来自 OpportunityAgent）

        Returns:
            StrategyResult: 策略推荐结果
        """
        # 1. 确定信号来源：优先使用 OpportunityAgent 的信号，否则用漏斗结果
        if opportunity_signal:
            signal_key = opportunity_signal["signal"]
        else:
            # 兼容旧接口：从漏斗结果推导信号
            problem_stage = funnel_result.problem_stage.split("->")[-1] if "->" in funnel_result.problem_stage else funnel_result.problem_stage
            # 映射到信号
            stage_to_signal = {
                "已注册": "new_user_first_design",
                "已浏览": "active_no_ai",
                "首次设计": "active_no_ai",
                "尝试高清渲染": "render_blocked",
                "已活跃": "active_no_ai",
                "已付费": "competitor_comparison",
            }
            signal_key = stage_to_signal.get(problem_stage, "active_no_ai")

        stage_knowledge = self.SELL_STRATEGIES.get(signal_key, self.SELL_STRATEGIES.get("active_no_ai", {}))
        segment_knowledge = self.SEGMENT_STRATEGIES.get(segment_result.priority_segment, {})

        # 2. 从增长记忆读取历史实验效果
        memory_section = ""
        if growth_memory:
            best_strategy = growth_memory.get_best_strategy(segment_result.priority_segment)
            template_scores = {}
            for template in ["email_marketing", "in_app_nudge", "sms_reminder"]:
                score = growth_memory.get_template_score(template, segment_result.priority_segment)
                if score > 0:
                    template_scores[template] = score

            if best_strategy:
                memory_section = f"""
【历史实验经验】
- 该用户群体最有效的策略: {best_strategy}
- 内容模板效果评分: {template_scores}
请在推荐时参考历史经验，优先尝试已验证有效的策略方向。
"""

        # 3. 构建 AIGC 上下文（如有）
        aigc_section = ""
        if aigc_insights:
            pain_points = aigc_insights.get("sentiment_analysis", {}).get("top_pain_points", [])[:3]
            key_finding = aigc_insights.get("scene_insights", {}).get("key_finding", {})
            growth_proposal = key_finding.get("growth_proposal", {})

            pain_text = "、".join([pp["chinese"] for pp in pain_points]) if pain_points else "暂无"
            insight_text = key_finding.get("insight", "暂无")
            proposal_name = growth_proposal.get("name", "")
            proposal_desc = growth_proposal.get("description", "")
            proposal_impact = growth_proposal.get("expected_impact", "")

            aigc_section = f"""
【AIGC行业洞察参考】
- 用户核心痛点: {pain_text}
- 场景关键发现: {insight_text}
- 增长方案建议: {proposal_name}
  {proposal_desc}
- 预期影响: {proposal_impact}

请在制定策略时参考上述行业洞察。
"""

        # 4. 用LLM生成定制化策略
        prompt = f"""你是酷家乐AI会员增长运营专家，请基于以下信息推荐AI会员售卖策略：

【转化契机信号】
- 信号类型: {opportunity_signal.get('signal_name', signal_key) if opportunity_signal else signal_key}
- 信号详情: {opportunity_signal.get('signal_detail', '') if opportunity_signal else ''}
- 意图强度: {opportunity_signal.get('intent_level', '中') if opportunity_signal else '中'}

【漏斗诊断】
- 问题环节：{funnel_result.problem_stage}
- 流失率：{funnel_result.leak_rate}%
- 实际转化率：{funnel_result.actual_conversion}%
- 行业基准：{funnel_result.benchmark_conversion}%
- 预估影响：{funnel_result.estimated_impact}

【目标用户】
- 优先分层：{segment_result.priority_segment}
- 用户数量：{segment_result.segment_count}人（占比{segment_result.segment_percentage}%）
- 用户画像：{segment_result.segment_profile}

【策略知识库参考】
信号策略：{stage_knowledge.get("策略方向", "需要进一步分析")}
话术方向：{stage_knowledge.get("话术方向", "通用")}
体验额度：{stage_knowledge.get("体验额度", "3次免费AI渲染")}
转化路径：{stage_knowledge.get("转化路径", "体验 → 升级")}
推荐渠道：{stage_knowledge.get("推荐渠道", [])}
信息框架：{stage_knowledge.get("信息框架", [])}
投放时机：{stage_knowledge.get("投放时机", "通用")}
多触点序列：{stage_knowledge.get("多触点序列", [])}
渠道适配：{stage_knowledge.get("渠道适配", {})}
排除规则：{stage_knowledge.get("排除规则", "通用")}
成功指标：{stage_knowledge.get("成功指标", "点击率>5%, 转化率>10%")}
分层基调：{segment_knowledge.get("策略基调", "通用")}
推荐动作：{segment_knowledge.get("推荐动作", [])}
{aigc_section}{memory_section}
请输出详细策略（JSON格式）：
{{
    "campaign_type": "营销活动类型（如：基础会员限时体验 + 高清渲染对比）",
    "message_framework": "信息框架（如：功能价值展示 + 零门槛首次体验）",
    "tone_guidance": "语气指导（如：专业引导型，强调AI功能如何提升设计效率）",
    "cta_recommendation": "CTA文案建议",
    "channel_priority": ["渠道优先级排序"],
    "selected_templates": ["推荐使用的内容模板"],
    "reasoning": "策略推荐理由（100字以内，需引用历史实验经验如有）",
    "trigger_timing": "触发时机（具体到用户在什么行为节点推送，如：设计完成页停留>10s时）",
    "touchpoint_journey": ["多触点序列，按时间顺序排列，如：站内信预告(第0天)、应用内弹窗(第1天未完成设计时)、邮件挽回(第3天未点击)"],
    "channel_strategy": {{"渠道名": "该渠道的内容策略描述"}},
    "audience_rules": {{"target": "目标用户条件", "exclude": "排除规则", "max_freq": "最大推送频次"}}
}}"""

        system = "你是一个资深AI产品设计工具增长运营专家，擅长基于用户行为信号制定会员售卖策略。"
        result_text = self.client.generate(prompt, system_prompt=system, max_tokens=1024)

        # 5. 解析结果
        strategy = self._parse_result(result_text, stage_knowledge, segment_knowledge)

        self.history.append({
            "signal": signal_key,
            "funnel": funnel_result.problem_stage,
            "segment": segment_result.priority_segment,
            "strategy": strategy,
        })

        return strategy

    def _parse_result(self, result_text, stage_kb, segment_kb):
        """解析LLM返回的策略（兼容JSON和非JSON格式）"""
        import json
        import re

        # 尝试解析JSON
        try:
            # 提取JSON部分
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return StrategyResult(
                    campaign_type=data.get("campaign_type", ""),
                    message_framework=data.get("message_framework", ""),
                    tone_guidance=data.get("tone_guidance", ""),
                    cta_recommendation=data.get("cta_recommendation", ""),
                    channel_priority=data.get("channel_priority", []),
                    selected_templates=data.get("selected_templates", []),
                    reasoning=data.get("reasoning", ""),
                    trigger_timing=data.get("trigger_timing", ""),
                    touchpoint_journey=data.get("touchpoint_journey", []),
                    channel_strategy=data.get("channel_strategy", {}),
                    audience_rules=data.get("audience_rules", {}),
                )
        except (json.JSONDecodeError, AttributeError):
            pass

        # 降级：用规则提取
        return StrategyResult(
            campaign_type=stage_kb.get("策略方向", "个性化触达"),
            message_framework=" + ".join(stage_kb.get("信息框架", ["价值展示"])),
            tone_guidance=segment_kb.get("策略基调", "友好引导"),
            cta_recommendation="立即体验",
            channel_priority=stage_kb.get("推荐渠道", ["邮件"]),
            selected_templates=["email_marketing"],
            reasoning=result_text[:200],
            trigger_timing=stage_kb.get("投放时机", "用户活跃时"),
            touchpoint_journey=stage_kb.get("多触点序列", ["站内信"]),
            channel_strategy=stage_kb.get("渠道适配", {}),
            audience_rules={"target": "信号匹配用户", "exclude": stage_kb.get("排除规则", ""), "max_freq": "3次/周"},
        )

    def get_history(self) -> list:
        """获取策略推荐历史"""
        return self.history
