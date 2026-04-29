"""
增长记忆Agent
记录历史增长实验效果，让系统越用越聪明
"""

import json
import os
from datetime import datetime


class GrowthMemory:
    """增长知识库 - 持久化存储增长实验经验"""

    def __init__(self, filepath: str = "data/growth_memory.json"):
        self.filepath = filepath
        self.data = self._load()

    def _load(self) -> dict:
        """加载历史数据"""
        defaults = {
            "segment_strategies": {},
            "funnel_improvements": [],
            "template_rankings": {},
            "cycle_summaries": [],
            "signal_strategies": {},
            "share_metrics": {},
        }
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # 向后兼容：确保新字段存在
                for k, v in defaults.items():
                    if k not in loaded:
                        loaded[k] = v
                return loaded
            except (json.JSONDecodeError, IOError):
                pass
        return defaults

    def _save(self):
        """保存数据"""
        os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def record_cycle_result(
        self,
        segment: str,
        strategy: str,
        ab_result: dict,
        template_used: str,
    ):
        """记录一次增长周期结果"""
        # 记录分层策略效果
        if segment not in self.data["segment_strategies"]:
            self.data["segment_strategies"][segment] = {}
        if strategy not in self.data["segment_strategies"][segment]:
            self.data["segment_strategies"][segment][strategy] = {
                "wins": 0,
                "losses": 0,
                "best_content": "",
                "total_uplift": 0,
            }

        # 清理 numpy 类型，转为原生 Python 类型
        clean_result = {}
        for k, v in ab_result.items():
            if hasattr(v, "item"):
                clean_result[k] = v.item()
            elif isinstance(v, bool):
                clean_result[k] = bool(v)
            elif isinstance(v, (int, float)):
                clean_result[k] = float(v)
            else:
                clean_result[k] = v

        entry = self.data["segment_strategies"][segment][strategy]
        if clean_result.get("significant", False):
            entry["wins"] += 1
            entry["best_content"] = clean_result.get("winning_variant", "")
        else:
            entry["losses"] += 1

        uplift = clean_result.get("lift_percent", 0)
        entry["total_uplift"] += float(uplift)

        # 记录模板效果
        if template_used not in self.data["template_rankings"]:
            self.data["template_rankings"][template_used] = {}
        if segment not in self.data["template_rankings"][template_used]:
            self.data["template_rankings"][template_used][segment] = []
        self.data["template_rankings"][template_used][segment].append(float(uplift))

        # 记录漏斗改善
        self.data["funnel_improvements"].append({
            "timestamp": datetime.now().isoformat(),
            "segment": segment,
            "strategy": strategy,
            "uplift": float(uplift),
            "significant": bool(clean_result.get("significant", False)),
        })

        self._save()

    def get_best_strategy(self, segment: str) -> str:
        """获取某分层最有效的策略"""
        if segment not in self.data["segment_strategies"]:
            return ""
        strategies = self.data["segment_strategies"][segment]
        best = max(strategies.items(), key=lambda x: x[1]["wins"] - x[1]["losses"])
        return best[0] if best[1]["wins"] > best[1]["losses"] else ""

    def get_template_score(self, template: str, segment: str) -> float:
        """获取模板在某分层的效果评分"""
        if template in self.data["template_rankings"]:
            scores = self.data["template_rankings"][template].get(segment, [])
            return sum(scores) / len(scores) if scores else 0
        return 0

    def get_cycle_summary(self) -> list:
        """获取增长周期总结"""
        return self.data["cycle_summaries"]

    def add_cycle_summary(self, summary: dict):
        """添加周期总结"""
        self.data["cycle_summaries"].append({
            "timestamp": datetime.now().isoformat(),
            **summary,
        })
        self._save()

    # ========================
    # 新增：信号策略追踪
    # ========================

    def record_signal_result(
        self,
        signal: str,
        strategy: str,
        ab_result: dict,
        template_used: str = "in_app_nudge",
        delivery_result: dict = None,
    ):
        """记录一次信号策略效果"""
        if signal not in self.data["signal_strategies"]:
            self.data["signal_strategies"][signal] = {}
        if strategy not in self.data["signal_strategies"][signal]:
            self.data["signal_strategies"][signal][strategy] = {
                "wins": 0,
                "losses": 0,
                "best_content": "",
                "total_uplift": 0,
                "experiments": [],
            }

        clean_result = {}
        for k, v in ab_result.items():
            if hasattr(v, "item"):
                clean_result[k] = v.item()
            elif isinstance(v, bool):
                clean_result[k] = bool(v)
            elif isinstance(v, (int, float)):
                clean_result[k] = float(v)
            else:
                clean_result[k] = v

        entry = self.data["signal_strategies"][signal][strategy]
        if clean_result.get("significant", False):
            entry["wins"] += 1
            entry["best_content"] = clean_result.get("winning_variant", "")
        else:
            entry["losses"] += 1

        uplift = clean_result.get("lift_percent", 0)
        entry["total_uplift"] += float(uplift)
        entry["experiments"].append({
            "timestamp": datetime.now().isoformat(),
            "wins": entry["wins"],
            "losses": entry["losses"],
            "uplift": float(uplift),
            "significant": bool(clean_result.get("significant", False)),
        })

        # 记录裂变效果
        if delivery_result:
            self.record_share_result(
                signal=signal,
                share_count=delivery_result.get("shared", 0),
                converted=delivery_result.get("converted", 0),
                referral_clicks=delivery_result.get("referral_clicks", 0),
                referral_signups=delivery_result.get("referral_signups", 0),
            )

        self._save()

    def get_signal_win_rate(self, signal: str, strategy: str = None) -> dict:
        """获取某信号策略的胜率"""
        if signal not in self.data["signal_strategies"]:
            return {}
        strategies = self.data["signal_strategies"][signal]
        if strategy:
            entry = strategies.get(strategy, {})
            total = entry.get("wins", 0) + entry.get("losses", 0)
            return {
                "wins": entry.get("wins", 0),
                "losses": entry.get("losses", 0),
                "win_rate": entry.get("wins", 0) / max(total, 1),
                "avg_uplift": entry.get("total_uplift", 0) / max(total, 1),
            }
        result = {}
        for s, entry in strategies.items():
            total = entry.get("wins", 0) + entry.get("losses", 0)
            result[s] = {
                "wins": entry.get("wins", 0),
                "losses": entry.get("losses", 0),
                "win_rate": entry.get("wins", 0) / max(total, 1),
                "avg_uplift": entry.get("total_uplift", 0) / max(total, 1),
            }
        return result

    def get_best_signal_strategy(self, signal: str) -> str:
        """获取某信号最有效的策略"""
        rates = self.get_signal_win_rate(signal)
        if not rates:
            return ""
        best = max(rates.items(), key=lambda x: x[1].get("win_rate", 0))
        return best[0] if best[1].get("win_rate", 0) > 0 else ""

    # ========================
    # 新增：裂变效果追踪
    # ========================

    def record_share_result(
        self,
        signal: str,
        share_count: int,
        converted: int,
        referral_clicks: int,
        referral_signups: int,
    ):
        """记录裂变效果"""
        if signal not in self.data["share_metrics"]:
            self.data["share_metrics"][signal] = {
                "total_converted": 0,
                "total_shares": 0,
                "total_referral_clicks": 0,
                "total_referral_signups": 0,
                "experiments": [],
            }

        m = self.data["share_metrics"][signal]
        m["total_converted"] += converted
        m["total_shares"] += share_count
        m["total_referral_clicks"] += referral_clicks
        m["total_referral_signups"] += referral_signups
        m["experiments"].append({
            "timestamp": datetime.now().isoformat(),
            "share_count": share_count,
            "converted": converted,
            "share_rate": round(share_count / max(converted, 1) * 100, 1),
            "referral_clicks": referral_clicks,
            "referral_signups": referral_signups,
        })

        self._save()

    def get_share_metrics(self, signal: str = None) -> dict:
        """获取裂变效果数据"""
        if signal:
            return self.data["share_metrics"].get(signal, {})
        return self.data["share_metrics"]

    def get_share_summary(self) -> str:
        """生成裂变效果摘要"""
        lines = ["### 裂变效果追踪", ""]
        for signal, m in self.data["share_metrics"].items():
            if m["total_converted"] > 0:
                share_rate = round(m["total_shares"] / max(m["total_converted"], 1) * 100, 1)
                lines.append(f"- **{signal}**: 分享率 {share_rate}% "
                             f"(分享{m['total_shares']}次, 带来{m['total_referral_clicks']}次点击、{m['total_referral_signups']}次注册)")
        return "\n".join(lines)

    # ========================
    # 新增：趋势策略查询
    # ========================

    def get_trending_strategies(self, segment: str = None, min_experiments: int = 2) -> list:
        """获取上升趋势的策略（最近N次实验中胜率递增）"""
        trending = []
        strategies = self.data["segment_strategies"]
        if segment and segment in strategies:
            strategies = {segment: strategies[segment]}

        for seg, strats in strategies.items():
            for strategy, entry in strats.items():
                experiments = entry.get("experiments", [])
                if len(experiments) >= min_experiments:
                    recent_wins = [e["wins"] for e in experiments[-min_experiments:]]
                    if all(recent_wins[i] <= recent_wins[i + 1] for i in range(len(recent_wins) - 1)):
                        trending.append({
                            "segment": seg,
                            "strategy": strategy,
                            "wins": entry["wins"],
                            "losses": entry["losses"],
                        })

        return trending

    def get_experiment_timeline(self) -> list:
        """获取实验时间线（用于可视化展示）"""
        timeline = []
        for record in self.data["funnel_improvements"]:
            timeline.append({
                "timestamp": record.get("timestamp", ""),
                "segment": record.get("segment", ""),
                "strategy": record.get("strategy", ""),
                "uplift": record.get("uplift", 0),
                "significant": record.get("significant", False),
            })
        timeline.sort(key=lambda x: x["timestamp"])
        return timeline

    def get_knowledge_report(self) -> str:
        """生成知识库报告"""
        lines = ["## 增长知识库报告", ""]
        lines.append("### 各分层最有效策略")
        for segment, strategies in self.data["segment_strategies"].items():
            if strategies:
                best = max(strategies.items(), key=lambda x: x[1]["wins"])
                lines.append(f"- **{segment}**: {best[0]} (胜{best[1]['wins']}次)")
        lines.append("")
        lines.append("### 漏斗改善记录")
        for record in self.data["funnel_improvements"][-5:]:
            sig = "✅" if record["significant"] else "❌"
            lines.append(f"- {record['segment']}: {record['strategy']} → {record['uplift']:+.1f}% {sig}")
        return "\n".join(lines)
