"""
内容投递模拟器
模拟"内容生成后实际发送给用户并收集反馈"的过程。

在生产环境中，这里对接的是：
- 站内信系统
- 应用内弹窗/推送
- 邮件服务商 (Mailchimp/SendGrid)

模拟模式下，基于用户画像和历史行为数据估算投递效果。

新增分享追踪（借鉴 YouMind 裂变飞轮策略）：
记录用户收到AI体验后是否分享了作品，
模拟分享带来的点击和注册转化。
"""

import numpy as np
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DeliveryResult:
    """投递结果"""
    delivered: int = 0          # 投递成功数
    opened: int = 0             # 打开数
    clicked: int = 0            # 点击数
    converted: int = 0          # 转化数(完成AI功能体验)
    shared: int = 0             # 分享数(裂变)
    referral_clicks: int = 0    # 分享带来的点击数
    referral_signups: int = 0   # 分享带来的注册数
    per_variant: dict = field(default_factory=dict)
    delivery_log: list = field(default_factory=list)


class DeliverySimulator:
    """
    内容投递模拟器。
    在生产环境中对接站内信/邮件/Push API。
    模拟模式下基于用户画像估算投递效果。
    """

    # 各渠道基础指标（基于行业基准）
    CHANNEL_BASELINES = {
        "站内信": {"open_rate": 0.65, "click_rate": 0.35, "convert_rate": 0.20},
        "应用内弹窗": {"open_rate": 0.85, "click_rate": 0.45, "convert_rate": 0.25},
        "邮件": {"open_rate": 0.35, "click_rate": 0.15, "convert_rate": 0.10},
        "短信": {"open_rate": 0.95, "click_rate": 0.25, "convert_rate": 0.12},
    }

    # 内容变体类型对效果的影响
    HYPOTHESIS_MULTIPLIERS = {
        "功能价值导向": {"click": 1.15, "convert": 1.20},
        "社交证明导向": {"click": 1.05, "convert": 1.10},
        "零门槛体验导向": {"click": 1.25, "convert": 0.90},  # 点击高但转化低
        "FOMO紧迫导向": {"click": 1.10, "convert": 0.95},
    }

    # 意图强度对效果的影响
    INTENT_MULTIPLIERS = {
        "极高": {"open": 1.30, "click": 1.40, "convert": 1.50},
        "高": {"open": 1.15, "click": 1.20, "convert": 1.30},
        "中": {"open": 1.0, "click": 1.0, "convert": 1.0},
        "低": {"open": 0.85, "click": 0.80, "convert": 0.70},
    }

    # 分享率基准
    SHARE_BASELINE = 0.15  # 15%的转化用户会分享
    REFERRAL_PER_SHARE = {"clicks": 1.8, "signups": 0.5}  # 每次分享带来的平均点击和注册

    def __init__(self, seed: int = 42):
        self.rng = np.random.RandomState(seed)
        self.delivery_log = []

    def simulate_delivery(
        self,
        content_variants: list,
        target_user_ids: list,
        channel: str,
        df=None,
        intent_levels: Optional[dict] = None,
    ) -> DeliveryResult:
        """
        模拟内容投递并返回预期效果。

        Args:
            content_variants: ContentAgent 生成的内容变体
            target_user_ids: 目标用户列表
            channel: 投递渠道 ("站内信"/"应用内弹窗"/"邮件"/"短信")
            df: 用户数据 DataFrame (可选，用于更精确的估算)
            intent_levels: 用户意图强度映射 {user_id: intent_level}

        Returns:
            DeliveryResult: 投递结果
        """
        baseline = self.CHANNEL_BASELINES.get(channel, self.CHANNEL_BASELINES["站内信"])

        # 将目标用户分组到各变体
        n_users = len(target_user_ids)
        n_variants = len(content_variants)
        if n_variants == 0:
            return DeliveryResult()

        # 均匀分配用户到各变体
        groups = {}
        for i, variant in enumerate(content_variants):
            start = int(i * n_users / n_variants)
            end = int((i + 1) * n_users / n_variants)
            groups[variant.version] = {
                "users": target_user_ids[start:end],
                "hypothesis": variant.hypothesis,
            }

        result = DeliveryResult()

        for variant_name, group_data in groups.items():
            users = group_data["users"]
            n = len(users)
            hypothesis = group_data["hypothesis"]

            # 获取变体假设效果
            hyp_mult = self.HYPOTHESIS_MULTIPLIERS.get("功能价值导向", {"click": 1.0, "convert": 1.0})
            for hyp_key, mult in self.HYPOTHESIS_MULTIPLIERS.items():
                if hyp_key in hypothesis:
                    hyp_mult = mult
                    break

            # 计算该变体的打开/点击/转化数
            open_rate = baseline["open_rate"]
            click_rate = baseline["click_rate"] * hyp_mult["click"]
            convert_rate = baseline["convert_rate"] * hyp_mult["convert"]

            opened = int(n * open_rate)
            clicked = int(opened * click_rate)
            converted = int(clicked * convert_rate)

            # 分享追踪（裂变飞轮）
            shared = int(converted * self.SHARE_BASELINE)
            referral_clicks = int(shared * self.REFERRAL_PER_SHARE["clicks"])
            referral_signups = int(shared * self.REFERRAL_PER_SHARE["signups"])

            result.delivered += n
            result.opened += opened
            result.clicked += clicked
            result.converted += converted
            result.shared += shared
            result.referral_clicks += referral_clicks
            result.referral_signups += referral_signups

            result.per_variant[variant_name] = {
                "sent": n,
                "opened": opened,
                "clicked": clicked,
                "converted": converted,
                "conversion_rate": round(converted / max(n, 1) * 100, 1),
                "shared": shared,
                "referral_clicks": referral_clicks,
                "referral_signups": referral_signups,
            }

            # 生成投递日志（示例）
            for uid in users[:3]:  # 每个变体只记录前3个用户
                user_log = f"{uid} → {variant_name} → 已读"
                if self.rng.random() < click_rate:
                    user_log += " → 点击"
                    if self.rng.random() < convert_rate:
                        user_log += " → 体验AI功能"
                        if self.rng.random() < self.SHARE_BASELINE:
                            user_log += " → 分享作品"
                result.delivery_log.append(user_log)

        return result

    def simulate_multi_cycle_delivery(
        self,
        content_variants: list,
        target_user_ids: list,
        channel: str,
        cycle: int = 1,
    ) -> DeliveryResult:
        """
        模拟多轮投递效果（每轮效果有小幅改善）。

        用于展示"系统越用越聪明"的效果。
        """
        # 每轮效果提升 5-10%
        improvement = 1.0 + (cycle - 1) * self.rng.uniform(0.05, 0.10)

        result = self.simulate_delivery(content_variants, target_user_ids, channel)

        # 应用改善
        result.converted = int(result.converted * improvement)
        result.shared = int(result.shared * improvement)
        result.referral_clicks = int(result.referral_clicks * improvement)
        result.referral_signups = int(result.referral_signups * improvement)

        # 更新变体数据
        for variant_name, data in result.per_variant.items():
            data["converted"] = int(data["converted"] * improvement)
            data["conversion_rate"] = round(data["converted"] / max(data["sent"], 1) * 100, 1)
            data["shared"] = int(data["shared"] * improvement)
            data["referral_clicks"] = int(data["referral_clicks"] * improvement)
            data["referral_signups"] = int(data["referral_signups"] * improvement)

        return result
