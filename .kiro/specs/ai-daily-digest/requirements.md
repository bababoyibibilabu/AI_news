# AI 资讯日报工具 — 需求规格

## 概述

一个自动化工具，每天早上定时从 X（Twitter）上的 AI 博主和大厂官方号拉取过去 24 小时的热门内容，经 LLM 摘要后生成中文日报，通过飞书 Webhook 机器人推送到指定群组。

## 核心用户故事

**作为**一个关注 AI 领域动态的从业者，  
**我希望**每天早上收到一份精简的 AI 资讯日报，  
**以便**不用在工作时间刷 X 也能掌握前一天的重要信息。

---

## 功能需求

### REQ-1: 数据采集

**When** 定时任务触发（每天早上），  
**the system shall** 通过 6551 opentwitter API 拉取指定博主列表过去 24 小时内的推文，  
**so that** 获得原始信息源。

**验收标准：**
- 支持按用户名列表批量拉取推文
- 时间窗口：过去 24 小时（UTC+8 基准）
- 周末不跳过（AI 领域 7×24 有动态）
- 采集失败时记录日志并继续处理其他账号

### REQ-2: 信源管理

**When** 用户需要增减关注的博主或厂商，  
**the system shall** 通过配置文件（YAML）管理信源列表，  
**so that** 无需改代码即可调整关注范围。

**验收标准：**
- 信源按分类组织：华语博主、英文博主、大厂官方、领导者个人号
- 每个信源包含：X 用户名、显示名、分类标签、优先级权重
- 支持启用/禁用单个信源

### REQ-3: 内容过滤与去重

**When** 原始推文被采集后，  
**the system shall** 过滤掉纯转发（无评论）、广告、与 AI 无关的内容，并对重复话题去重，  
**so that** 日报内容精简且有价值。

**验收标准：**
- 过滤纯 RT（无附加评论的转发）
- 基于文本相似度去重（同一事件多人转发只保留最有代表性的一条）
- 可配置关键词白名单/黑名单

### REQ-4: 热度排序

**When** 过滤后的推文集合准备好，  
**the system shall** 按互动数据（点赞、转发、评论、浏览量）加权排序，  
**so that** 最重要的信息排在日报前面。

**验收标准：**
- 热度公式可配置（默认：likes×1 + retweets×3 + replies×2 + views×0.01）
- 大厂官方号的产品发布/模型更新类推文自动提权
- 最终日报条目数可配置（默认 top 20-30 条）

### REQ-5: LLM 摘要生成

**When** 排序后的推文列表确定，  
**the system shall** 调用 LLM API（中转站，OpenAI 兼容格式）将推文内容生成结构化中文摘要，  
**so that** 用户可以快速浏览要点。

**验收标准：**
- 每条推文生成 1-2 句中文摘要
- 英文推文翻译为中文
- 按分类分组输出（模型发布 / 工具更新 / 行业观点 / 技术解读 / 创业动态）
- 保留原文链接
- 日报开头有一段"今日要点"总结（3-5 条最重要的）

### REQ-6: 飞书推送

**When** 日报内容生成完毕，  
**the system shall** 通过飞书群组 Webhook 机器人发送富文本消息，  
**so that** 用户在飞书中直接阅读。

**验收标准：**
- 使用飞书 Webhook 自定义机器人
- 消息格式：富文本（post 类型），支持标题、分段、链接
- 单条消息超长时自动分段发送
- 发送失败时重试（最多 3 次，间隔 30s）

### REQ-7: 定时调度

**When** 到达配置的推送时间，  
**the system shall** 自动执行完整的采集→处理→推送流程，  
**so that** 无需人工干预。

**验收标准：**
- 支持两种部署方式：本地 cron 定时任务 或 GitHub Actions 定时触发
- 默认推送时间：每天早上 8:00（UTC+8）
- 推送时间可配置

---

## 信源列表（初始配置）

### 华语区 AI 博主
| 用户名 | 显示名 | 标签 |
|--------|--------|------|
| dotey | 宝玉 | Prompt工程, LLM实战, 工具 |
| vista8 | 向阳乔木 | LLM研究, Agent, 趋势 |
| kaifulee | 李开复 | 产业趋势, 创业 |
| lijigang | 李继刚 | Prompt, 创意应用 |
| op7418 | 归藏 | AI绘画, 视频生成, AIGC |
| lxfater | 铁锤人 | 工具落地, 实操 |
| oran_ge | 橘子 | AI创业 |
| AI_jacksaku | 阿川 | 运营增长, 创业 |
| jinchenma_ai | 金尘马 | 自媒体, 转型 |
| dashen_wang | AI最严厉的父亲 | 企业落地, 技术 |
| rwayne | Roland.W | 流量, 专业 |
| Pluvio9yte | - | 工具使用 |
| bozhou_ai | - | 实战工具 |
| wadezone | - | 变现方法 |
| Eejoylove | - | 财富/应用 |

### 英文区 AI 博主
| 用户名 | 显示名 | 标签 |
|--------|--------|------|
| karpathy | Andrej Karpathy | LLM, 深度学习 |
| lexfridman | Lex Fridman | 访谈, AI哲学 |
| AndrewYNg | Andrew Ng | 教育, 趋势 |
| ID_AA_Carmack | John Carmack | AGI, 技术 |
| drfeifei | Fei-Fei Li | 人本AI, CV |
| rowancheung | Rowan Cheung | AI新闻汇总 |
| MatthewBerman | Matthew Berman | 模型评测 |
| lilianweng | Lilian Weng | 技术博客 |
| rasbt | Sebastian Raschka | 学习资源 |
| alliekmiller | Allie K. Miller | AI商业 |
| ylecun | Yann LeCun | Meta AI, 研究 |
| gdb | Greg Brockman | OpenAI |
| mustafasuleyman | Mustafa Suleyman | Microsoft AI |

### AI 大厂官方号
| 用户名 | 厂商 | 标签 |
|--------|------|------|
| OpenAI | OpenAI | GPT, ChatGPT |
| AnthropicAI | Anthropic | Claude |
| GoogleDeepMind | Google | Gemini |
| GoogleAI | Google | 研究 |
| xaboratory | xAI | Grok |
| NVIDIAAI | NVIDIA | GPU, 计算 |
| MetaAI | Meta | Llama |
| MistralAI | Mistral | 开源模型 |
| Perplexity_ai | Perplexity | 搜索AI |
| Alibaba_Qwen | 通义千问/Qwen | Qwen |
| 01ai_yi | 01.AI | Yi |
| deepseek_ai | DeepSeek | DeepSeek |
| MoonshotAI | Moonshot/Kimi | Kimi |
| MiniMaxAI | MiniMax | MiniMax |
| zhaboratory | 智谱AI | GLM |

### 领导者个人号
| 用户名 | 显示名 | 标签 |
|--------|--------|------|
| sama | Sam Altman | OpenAI CEO |
| demishassabis | Demis Hassabis | DeepMind CEO |
| ylecun | Yann LeCun | Meta首席AI科学家 |

---

## 非功能需求

### NFR-1: 可靠性
- 单个信源采集失败不影响整体流程
- 日志记录完整的执行过程
- GitHub Actions 执行失败时发送通知

### NFR-2: 成本控制
- 6551 API Token 用量监控
- LLM API 调用 token 数统计
- 单次日报生成成本可预估（目标：< ¥1/天）

### NFR-3: 可维护性
- 配置与代码分离
- 信源列表、Prompt 模板、推送时间均可通过配置文件修改
- 清晰的项目结构和注释

### NFR-4: 安全性
- API Token / Webhook URL 等敏感信息通过环境变量或 .env 文件管理
- 不在代码仓库中硬编码任何密钥
- GitHub Actions 使用 Secrets 存储凭证

---

## 技术选型

| 维度 | 选择 | 理由 |
|------|------|------|
| 语言 | Python 3.11+ | 与 6551 MCP 生态契合，生态丰富 |
| 数据源 | 6551 opentwitter API | 免申请 X 官方 API，直接获取推文数据 |
| LLM | 中转站 API（OpenAI 兼容格式） | 灵活切换模型，成本可控 |
| 推送 | 飞书 Webhook 机器人 | 用户日常工作工具，富文本支持好 |
| 调度 | 本地 cron 或 GitHub Actions | 两种方案均支持，按需选择 |
| 配置 | YAML | 可读性好，适合信源列表管理 |
| 依赖管理 | uv / pip | 轻量 |

---

## 部署方案对比

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| 本地 cron | 简单直接，无额外成本 | 需要机器常开 | 有 NAS/服务器 |
| GitHub Actions | 免费（公开仓库）、免运维 | 有执行时间限制、secrets 管理 | 轻量级、无服务器 |

---

## Correctness Properties（正确性约束）

1. **时间窗口正确性**：日报只包含过去 24h 内发布的推文，不遗漏、不重复包含前一天已报道的内容
2. **摘要忠实度**：LLM 生成的摘要必须忠实于原文含义，不添加原文没有的信息
3. **去重一致性**：同一事件（如某模型发布）即使被多人转发，日报中只出现一次（保留最具代表性的来源）
4. **信源覆盖完整性**：配置中启用的所有信源都应被尝试采集，采集失败需记录
5. **推送完整性**：生成的日报内容必须完整推送到飞书，不因消息长度截断而丢失信息
6. **链接有效性**：日报中的原文链接必须指向正确的推文 URL

---

## 开放问题（待后续迭代）

- [ ] 是否需要历史归档（本地 Markdown / 数据库）？
- [ ] 是否需要 Web 界面查看历史日报？
- [ ] 是否需要补充 opennews-mcp 作为额外新闻源？
- [ ] 是否需要支持多个飞书群组/多个推送渠道？
- [ ] 周报/月报汇总需求？
