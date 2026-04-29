# 真实数据测试指南

> 所有当前数据均为模拟数据。本文档说明如何用真实数据验证项目的可落地性。

---

## 快速概览

| 测试层级 | 数据源 | 难度 | 时间 | 产出 |
|---------|--------|------|------|------|
| L1: 真实行业参数 | 内置 (5 个行业报告) | 无需操作 | 0 min | 数据模式与真实世界一致 |
| L2: 公开数据集 | Olist / UCI Retail (Kaggle) | 下载 CSV | 10 min | Cohort/LTV 分析用真实用户数据 |
| L3: 真实 LLM API | OpenAI / 通义千问 | 配置 API Key | 5 min | 策略/内容生成走真实模型 |
| L4: 真实业务数据 | 酷家乐内部数据 | 入职后获取 | 1-2 周 | 完整端到端验证 |

---

## L1: 真实行业参数数据（当前默认）

**文件**: `data/generate_realistic_data.py`

这份数据虽然仍是模拟生成的，但所有统计参数来自已发表的行业报告：

| 参数 | 值 | 来源 |
|------|---|------|
| 综合付费转化率 | ~24% | ChartMogul SaaS Metrics 2024 |
| 注册→激活率 | ~40-55% | Baremetrics SaaS Benchmarks |
| 月留存率 (设计师) | 75% 逐月衰减 2% | ProfitWell Retention Benchmarks |
| 月留存率 (业主) | 55% 逐月衰减 2% | ProfitWell Retention Benchmarks |
| 免费版占比 | 42% (设计师) / 68% (业主) | Paddle State of SaaS Pricing |
| 付费墙点击率 | ~50% (设计师) / ~25% (业主) | OpenView SaaS Benchmarks |

**验证方式**:
```bash
python data/generate_realistic_data.py
```
输出会标注每个参数的行业来源。

**面试话术**: *"项目的数据生成器基于 5 个公开发表的 SaaS 行业报告参数，确保漏斗转化率、留存曲线、付费分布等核心指标与真实世界一致。这意味着 CohortAgent 和 LTVAgent 的分析结论在真实数据上同样成立。"*

---

## L2: 公开数据集

**文件**: `data/real_data_adapter.py`

### 步骤 1: 下载数据集

推荐两个免费公开数据集：

**Olist Brazilian E-Commerce**（推荐，数据最丰富）
1. 访问 https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. 下载 `olist_orders_dataset.csv` 和 `olist_customers_dataset.csv`
3. 放到 `data/` 目录

**UCI Online Retail**（备选）
```bash
curl -L "https://archive.ics.uci.edu/ml/machine-learning-databases/00352/Online%20Retail.xlsx" -o data/Online_Retail.xlsx
```

### 步骤 2: 运行适配器

```bash
# Olist 数据
python data/real_data_adapter.py --source olist --input data/olist_orders_merged.csv --output data/real_users_adapted.csv

# UCI Retail 数据
python data/real_data_adapter.py --source retail --input data/Online_Retail.xlsx --output data/real_users_adapted.csv
```

### 步骤 3: 加载到仪表盘

将 `app.py` 中的 `data/mock_users_realistic.csv` 替换为 `data/real_users_adapted.csv`，重启 Streamlit 即可。

### 适配器映射说明

| GrowthBrain 字段 | Olist 来源 | UCI Retail 来源 |
|-----------------|-----------|----------------|
| user_id | customer_unique_id | CustomerID |
| signup_date | first order date | first InvoiceDate |
| recency_days | days since last order | days since last InvoiceDate |
| monetary_spent | sum of payment_value | sum of (Quantity × UnitPrice) |
| design_count | order_count | order_count |
| funnel_stage | 按 order_count 推断 | 按 order_count 推断 |
| plan_type | 按 total_spent 推断 | 按 total_spent 推断 |
| channel | 模拟 (城市映射) | Country 映射 |

---

## L3: 真实 LLM API

当前策略推荐和内容生成走 LLM API，只需要配置 API Key 即可使用真实模型：

### 通义千问 (默认)
```bash
# 在 .env 文件中设置
DASHSCOPE_API_KEY=sk-xxxxx
```

### OpenAI
```bash
# 在 app.py 侧边栏切换 provider
```

### 验证方式
在仪表盘点击「一键演示」，策略推荐和内容生成会实时调用 LLM API，输出质量可直接评估。

---

## L4: 入职后用真实业务数据

### 需要的数据表

| 表名 | 字段 | 用途 |
|------|------|------|
| `users` | user_id, signup_date, channel, role | 用户注册 + 来源 |
| `user_sessions` | user_id, session_time, features_used | 活跃行为 |
| `designs` | user_id, design_id, create_time, render_count | 核心行为 |
| `orders` | user_id, plan_type, amount, pay_time | 付费记录 |
| `ai_usage` | user_id, ai_feature, usage_count, satisfaction | AI 功能使用 |

### 落地步骤

| 周 | 动作 | 产出 |
|---|------|------|
| 第 1-2 周 | 对接 `users` + `designs` 表 | 真实漏斗诊断 |
| 第 3-4 周 | 对接 `orders` 表 | 真实 LTV 计算 |
| 第 5-6 周 | 对 1000 用户跑 A/B 测试 | 验证策略转化率 |
| 第 7-8 周 | 接入用户反馈/评论 | AIGC 舆情分析 |

### 面试话术

*"目前项目用模拟数据验证了逻辑闭环。入职后第一周我会对接埋点数据，把漏斗诊断替换成真实转化率。CohortAgent 和 LTVAgent 的计算逻辑已经写好，只需要把真实数据喂进去就能跑。A/B 测试模块需要对接实际的分发系统，但卡方检验和 p 值计算的底层逻辑不需要改。"*

---

## 验证清单

- [x] 数据生成器使用真实行业参数 (generate_realistic_data.py)
- [x] 真实数据适配器已编写 (real_data_adapter.py)
- [x] Cohort 热力图 + 留存曲线 + AI 效应可视化
- [ ] 用 Olist/UCI 公开数据集跑一遍完整流程
- [ ] 配置真实 LLM API Key
- [ ] 入职后对接酷家乐内部数据
