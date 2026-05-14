# AI 资讯日报工具 — 实施任务

## 任务列表

### Task 1: 项目初始化与配置框架 ✅
- [x] 创建项目目录结构
- [x] 创建 `pyproject.toml`，定义项目元数据和依赖
- [x] 创建 `requirements.txt`
- [x] 创建 `.env.example`（列出所有需要的环境变量）
- [x] 创建 `.gitignore`（排除 .env、__pycache__、.venv 等）
- [x] 实现 `src/config.py`：加载 YAML 配置，定义 dataclass
- [x] 创建 `config/settings.yaml`（完整默认配置）
- [x] 创建 `config/sources.yaml`（完整信源列表，45 个信源）

### Task 2: 数据采集模块 ✅
- [x] 实现 `src/fetcher.py`：`TwitterFetcher` 类
- [x] 实现 `fetch_user_tweets()` 方法（调用 6551 API）
- [x] 实现 `fetch_all_sources()` 方法（并发采集 + 错误处理）
- [x] 添加请求限流（最多 5 并发）
- [x] 添加超时和重试逻辑
- [x] 定义 `Tweet` 数据模型

### Task 3: 过滤与去重模块 ✅
- [x] 实现 `src/filter.py`：`TweetFilter` 类
- [x] 实现纯 RT 过滤
- [x] 实现时间窗口过滤
- [x] 实现关键词黑名单过滤
- [x] 实现文本相似度去重（基于字符 n-gram Jaccard）

### Task 4: 热度排序模块 ✅
- [x] 实现 `src/ranker.py`：`TweetRanker` 类
- [x] 实现热度计算公式
- [x] 实现提权规则（官方号、发布关键词、高优先级）
- [x] 实现 top-N 截取

### Task 5: LLM 摘要模块 ✅
- [x] 实现 `src/summarizer.py`：`DigestSummarizer` 类
- [x] 创建 `prompts/digest_prompt.txt` Prompt 模板
- [x] 实现推文批量摘要（分批处理避免超 token）
- [x] 实现分类标签生成
- [x] 实现"今日要点"提取
- [x] 定义 `DigestItem` 和 `DigestContent` 数据模型

### Task 6: 飞书渲染与推送模块 ✅
- [x] 实现 `src/renderer.py`：生成飞书 post 富文本结构
- [x] 实现消息超长拆分逻辑
- [x] 实现 `src/sender.py`：飞书 Webhook 发送
- [x] 实现重试逻辑（3 次，间隔 30s）

### Task 7: 主流程编排与入口 ✅
- [x] 实现 `src/main.py`：串联所有模块
- [x] 添加日志配置（控制台 + 文件）
- [x] 添加执行耗时统计
- [x] 添加异常兜底（全部失败时发送异常通知）

### Task 8: 部署配置 ✅
- [x] 创建 `.github/workflows/daily-digest.yml`（GitHub Actions）
- [x] 编写 `README.md`（使用说明、配置步骤、部署指南）
- [x] 编写本地 cron 部署说明（在 README 中）
