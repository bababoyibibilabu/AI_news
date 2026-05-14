# AI 资讯日报工具 — 技术设计

## Overview

本系统是一个自动化 AI 资讯日报生成与推送工具，采用流水线架构：从 6551 opentwitter API 采集推文数据，经过过滤去重、热度排序、LLM 摘要生成，最终通过飞书 Webhook 推送中文日报。

系统设计遵循以下原则：
- **模块化**：各阶段独立，可单独测试和替换
- **容错性**：单点失败不影响整体流程
- **可配置**：信源、参数、Prompt 均通过 YAML 配置
- **低成本**：控制 API 调用量，目标 < ¥1/天

## Architecture

### 系统架构图

```mermaid
flowchart TD
    subgraph Trigger["调度触发"]
        CRON[本地 Cron]
        GHA[GitHub Actions]
    end

    subgraph Pipeline["处理流水线"]
        A[数据采集模块<br/>TwitterCollector] --> B[过滤去重模块<br/>ContentFilter]
        B --> C[热度排序模块<br/>HotRanker]
        C --> D[LLM 摘要模块<br/>DigestGenerator]
        D --> E[飞书推送模块<br/>FeishuPusher]
    end

    subgraph External["外部服务"]
        API_6551[6551 opentwitter API<br/>ai.6551.io]
        LLM_API[LLM 中转站 API<br/>OpenAI 兼容格式]
        FEISHU[飞书 Webhook]
    end

    subgraph Config["配置层"]
        YAML[config.yaml<br/>信源/参数/Prompt]
        ENV[.env<br/>Tokens/Secrets]
    end

    CRON --> A
    GHA --> A
    A --> API_6551
    D --> LLM_API
    E --> FEISHU
    YAML --> A
    YAML --> B
    YAML --> C
    YAML --> D
    ENV --> A
    ENV --> D
    ENV --> E
```

### 数据流图

```mermaid
sequenceDiagram
    participant Scheduler as 调度器
    participant Collector as 采集模块
    participant API as 6551 API
    participant Filter as 过滤去重
    participant Ranker as 热度排序
    participant LLM as LLM 摘要
    participant Pusher as 飞书推送
    participant Feishu as 飞书群组

    Scheduler->>Collector: 触发执行
    loop 遍历信源列表
        Collector->>API: get_twitter_user_tweets(username)
        API-->>Collector: 推文列表
    end
    Collector->>Filter: 原始推文集合
    Filter->>Filter: 过滤 RT / 广告 / 无关内容
    Filter->>Filter: 文本相似度去重
    Filter->>Ranker: 过滤后推文
    Ranker->>Ranker: 计算热度分数
    Ranker->>Ranker: 大厂提权
    Ranker->>LLM: Top N 推文
    LLM->>LLM: 生成中文摘要 + 分类
    LLM->>LLM: 生成"今日要点"
    LLM->>Pusher: 结构化日报
    Pusher->>Feishu: POST 富文本消息
    Feishu-->>Pusher: 200 OK
```

## Components and Interfaces

### 项目目录结构

```
ai-daily-digest/
├── src/
│   ├── __init__.py
│   ├── main.py                 # 入口，编排流水线
│   ├── collector.py            # 数据采集模块
│   ├── filter.py               # 过滤去重模块
│   ├── ranker.py               # 热度排序模块
│   ├── digest.py               # LLM 摘要生成模块
│   ├── pusher.py               # 飞书推送模块
│   └── models.py               # 数据模型定义
├── config/
│   ├── config.yaml             # 主配置文件
│   ├── sources.yaml            # 信源列表
│   └── prompts/
│       └── digest_prompt.txt   # LLM Prompt 模板
├── tests/
│   ├── __init__.py
│   ├── test_collector.py
│   ├── test_filter.py
│   ├── test_ranker.py
│   ├── test_digest.py
│   ├── test_pusher.py
│   └── conftest.py
├── .github/
│   └── workflows/
│       └── daily-digest.yml    # GitHub Actions 工作流
├── .env.example                # 环境变量模板
├── pyproject.toml              # 项目配置 & 依赖
└── README.md
```

### 模块职责与接口

#### 1. 数据采集模块 (`collector.py`)

**职责**：从 6551 API 拉取指定用户的推文数据

```python
class TwitterCollector:
    """推文数据采集器"""

    def __init__(self, api_base: str, token: str, max_rows: int = 100):
        """初始化采集器
        
        Args:
            api_base: 6551 API 基础 URL (https://ai.6551.io)
            token: Bearer Token
            max_rows: 单次请求最大返回条数
        """
        ...

    async def fetch_user_tweets(self, username: str) -> list[Tweet]:
        """获取指定用户的最近推文
        
        Args:
            username: X 用户名（不含 @）
        
        Returns:
            推文列表
            
        Raises:
            CollectionError: 采集失败时抛出
        """
        ...

    async def collect_all(self, sources: list[Source]) -> CollectionResult:
        """批量采集所有启用信源的推文
        
        Args:
            sources: 信源列表
            
        Returns:
            CollectionResult 包含成功采集的推文和失败记录
        """
        ...
```

#### 2. 过滤去重模块 (`filter.py`)

**职责**：过滤无价值内容，对重复话题去重

```python
class ContentFilter:
    """内容过滤与去重"""

    def __init__(self, config: FilterConfig):
        """初始化过滤器
        
        Args:
            config: 过滤配置（关键词白名单/黑名单、相似度阈值等）
        """
        ...

    def filter_tweets(self, tweets: list[Tweet]) -> list[Tweet]:
        """过滤推文
        
        过滤规则：
        1. 移除纯 RT（无附加评论的转发）
        2. 移除命中黑名单关键词的推文
        3. 仅保留命中白名单关键词的推文（如配置了白名单）
        
        Returns:
            过滤后的推文列表
        """
        ...

    def deduplicate(self, tweets: list[Tweet], threshold: float = 0.8) -> list[Tweet]:
        """基于文本相似度去重
        
        对于相似度超过阈值的推文组，保留互动数据最高的一条。
        
        Args:
            tweets: 待去重推文列表
            threshold: 相似度阈值 (0-1)
            
        Returns:
            去重后的推文列表
        """
        ...
```

#### 3. 热度排序模块 (`ranker.py`)

**职责**：按互动数据加权排序，支持大厂提权

```python
class HotRanker:
    """热度排序器"""

    def __init__(self, config: RankConfig):
        """初始化排序器
        
        Args:
            config: 排序配置（权重公式、提权规则、Top N 数量）
        """
        ...

    def calculate_score(self, tweet: Tweet) -> float:
        """计算单条推文的热度分数
        
        默认公式: likes×1 + retweets×3 + replies×2 + views×0.01
        大厂官方号产品发布类推文额外乘以 boost_factor
        
        Returns:
            热度分数
        """
        ...

    def rank(self, tweets: list[Tweet], top_n: int = 30) -> list[Tweet]:
        """排序并截取 Top N
        
        Returns:
            按热度降序排列的前 N 条推文
        """
        ...
```

#### 4. LLM 摘要生成模块 (`digest.py`)

**职责**：调用 LLM API 生成结构化中文日报

```python
class DigestGenerator:
    """LLM 摘要生成器"""

    def __init__(self, api_base: str, api_key: str, model: str, prompt_template: str):
        """初始化生成器
        
        Args:
            api_base: LLM API 基础 URL
            api_key: API Key
            model: 模型名称
            prompt_template: Prompt 模板
        """
        ...

    async def generate_digest(self, tweets: list[Tweet]) -> Digest:
        """生成完整日报
        
        流程：
        1. 将推文按分类分组
        2. 调用 LLM 为每条推文生成中文摘要
        3. 生成"今日要点"总结
        
        Returns:
            结构化日报对象
        """
        ...

    async def summarize_tweet(self, tweet: Tweet) -> TweetSummary:
        """为单条推文生成摘要
        
        Returns:
            包含中文摘要和分类的对象
        """
        ...
```

#### 5. 飞书推送模块 (`pusher.py`)

**职责**：将日报格式化为飞书富文本并推送

```python
class FeishuPusher:
    """飞书 Webhook 推送器"""

    def __init__(self, webhook_url: str, max_retries: int = 3, retry_delay: float = 30.0):
        """初始化推送器
        
        Args:
            webhook_url: 飞书 Webhook URL
            max_retries: 最大重试次数
            retry_delay: 重试间隔（秒）
        """
        ...

    def format_digest(self, digest: Digest) -> list[dict]:
        """将日报转换为飞书 post 消息格式
        
        如果内容超长，自动分段为多条消息。
        
        Returns:
            飞书消息 payload 列表
        """
        ...

    async def push(self, digest: Digest) -> PushResult:
        """推送日报到飞书
        
        支持重试机制：失败后等待 retry_delay 秒重试，最多 max_retries 次。
        
        Returns:
            推送结果（成功/失败详情）
        """
        ...
```

## Data Models

```python
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class SourceCategory(str, Enum):
    """信源分类"""
    CN_BLOGGER = "华语博主"
    EN_BLOGGER = "英文博主"
    OFFICIAL = "大厂官方"
    LEADER = "领导者个人号"


class DigestCategory(str, Enum):
    """日报内容分类"""
    MODEL_RELEASE = "模型发布"
    TOOL_UPDATE = "工具更新"
    INDUSTRY_OPINION = "行业观点"
    TECH_INSIGHT = "技术解读"
    STARTUP = "创业动态"


@dataclass
class Source:
    """信源配置"""
    username: str           # X 用户名
    display_name: str       # 显示名称
    category: SourceCategory
    tags: list[str] = field(default_factory=list)
    priority_weight: float = 1.0
    enabled: bool = True


@dataclass
class Tweet:
    """推文数据"""
    id: str
    text: str
    created_at: datetime
    username: str
    user_display_name: str
    retweet_count: int = 0
    favorite_count: int = 0
    reply_count: int = 0
    view_count: int = 0
    hashtags: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)
    media: list[dict] = field(default_factory=list)
    is_retweet: bool = False
    is_reply: bool = False
    is_quote: bool = False
    source_category: SourceCategory | None = None
    hot_score: float = 0.0


@dataclass
class TweetSummary:
    """推文摘要"""
    tweet: Tweet
    summary_zh: str         # 中文摘要（1-2 句）
    category: DigestCategory
    original_url: str       # 原文链接


@dataclass
class Digest:
    """完整日报"""
    date: str               # 日期 YYYY-MM-DD
    highlights: list[str]   # 今日要点（3-5 条）
    sections: dict[DigestCategory, list[TweetSummary]]  # 按分类分组的摘要
    stats: DigestStats      # 统计信息


@dataclass
class DigestStats:
    """日报统计"""
    total_collected: int    # 采集推文总数
    after_filter: int       # 过滤后数量
    final_count: int        # 最终入选数量
    llm_tokens_used: int    # LLM token 消耗
    failed_sources: list[str]  # 采集失败的信源


@dataclass
class CollectionResult:
    """采集结果"""
    tweets: list[Tweet]
    failed_sources: list[tuple[str, str]]  # (username, error_message)


@dataclass
class PushResult:
    """推送结果"""
    success: bool
    messages_sent: int
    errors: list[str] = field(default_factory=list)


@dataclass
class FilterConfig:
    """过滤配置"""
    keyword_whitelist: list[str] = field(default_factory=list)
    keyword_blacklist: list[str] = field(default_factory=list)
    similarity_threshold: float = 0.8
    min_text_length: int = 10


@dataclass
class RankConfig:
    """排序配置"""
    like_weight: float = 1.0
    retweet_weight: float = 3.0
    reply_weight: float = 2.0
    view_weight: float = 0.01
    official_boost: float = 1.5
    top_n: int = 30
```


### 配置文件结构

#### `config/config.yaml` — 主配置

```yaml
# AI 日报主配置
app:
  name: "AI Daily Digest"
  timezone: "Asia/Shanghai"
  schedule_hour: 8          # 每天推送时间（小时）
  schedule_minute: 0
  time_window_hours: 24     # 采集时间窗口

# 6551 API 配置
twitter_api:
  base_url: "https://ai.6551.io"
  max_rows: 100             # 单次请求最大条数
  request_delay: 1.0        # 请求间隔（秒），避免限流
  timeout: 30               # 请求超时（秒）

# LLM 配置
llm:
  api_base: "https://your-relay.com/v1"
  model: "gpt-4o-mini"
  max_tokens: 4096
  temperature: 0.3

# 过滤配置
filter:
  similarity_threshold: 0.8
  min_text_length: 10
  keyword_blacklist:
    - "airdrop"
    - "giveaway"
    - "sponsored"
  keyword_whitelist: []     # 空表示不启用白名单过滤

# 排序配置
ranking:
  like_weight: 1.0
  retweet_weight: 3.0
  reply_weight: 2.0
  view_weight: 0.01
  official_boost: 1.5       # 大厂官方号提权系数
  top_n: 30                 # 最终保留条数

# 飞书配置
feishu:
  max_retries: 3
  retry_delay: 30           # 重试间隔（秒）
  max_message_length: 4000  # 单条消息最大字符数

# 日志配置
logging:
  level: "INFO"
  file: "logs/digest.log"
  max_size_mb: 10
  backup_count: 7
```

#### `config/sources.yaml` — 信源列表

```yaml
sources:
  - username: "dotey"
    display_name: "宝玉"
    category: "华语博主"
    tags: ["Prompt工程", "LLM实战", "工具"]
    priority_weight: 1.0
    enabled: true

  - username: "karpathy"
    display_name: "Andrej Karpathy"
    category: "英文博主"
    tags: ["LLM", "深度学习"]
    priority_weight: 1.2
    enabled: true

  - username: "OpenAI"
    display_name: "OpenAI"
    category: "大厂官方"
    tags: ["GPT", "ChatGPT"]
    priority_weight: 1.5
    enabled: true

  # ... 更多信源
```

#### `.env.example` — 环境变量模板

```bash
# 6551 opentwitter API
TWITTER_TOKEN=your_6551_api_token_here

# LLM 中转站 API
LLM_API_KEY=your_llm_api_key_here
LLM_API_BASE=https://your-relay.com/v1

# 飞书 Webhook
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/your-hook-id
```

### 飞书消息格式

推送使用飞书 `post` 类型富文本消息：

```json
{
  "msg_type": "post",
  "content": {
    "post": {
      "zh_cn": {
        "title": "🤖 AI 日报 | 2024-03-15",
        "content": [
          [
            {"tag": "text", "text": "📌 今日要点\n"},
            {"tag": "text", "text": "1. OpenAI 发布 GPT-5，多模态能力大幅提升\n"},
            {"tag": "text", "text": "2. Google DeepMind 开源 Gemma 2\n"}
          ],
          [
            {"tag": "text", "text": "\n🚀 模型发布\n"},
            {"tag": "text", "text": "• GPT-5 正式发布，支持实时视频理解 "},
            {"tag": "a", "text": "[原文]", "href": "https://x.com/OpenAI/status/xxx"}
          ]
        ]
      }
    }
  }
}
```

### GitHub Actions Workflow

```yaml
# .github/workflows/daily-digest.yml
name: AI Daily Digest

on:
  schedule:
    # 每天 UTC 0:00 = 北京时间 8:00
    - cron: '0 0 * * *'
  workflow_dispatch:  # 支持手动触发

jobs:
  generate-digest:
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install uv
        uses: astral-sh/setup-uv@v4

      - name: Install dependencies
        run: uv sync

      - name: Run digest pipeline
        env:
          TWITTER_TOKEN: ${{ secrets.TWITTER_TOKEN }}
          LLM_API_KEY: ${{ secrets.LLM_API_KEY }}
          LLM_API_BASE: ${{ secrets.LLM_API_BASE }}
          FEISHU_WEBHOOK_URL: ${{ secrets.FEISHU_WEBHOOK_URL }}
        run: uv run python -m src.main

      - name: Notify on failure
        if: failure()
        env:
          FEISHU_WEBHOOK_URL: ${{ secrets.FEISHU_WEBHOOK_URL }}
        run: |
          curl -X POST "$FEISHU_WEBHOOK_URL" \
            -H "Content-Type: application/json" \
            -d '{"msg_type":"text","content":{"text":"⚠️ AI 日报生成失败，请检查 GitHub Actions 日志"}}'
```

## Error Handling

### 错误处理策略

| 模块 | 错误类型 | 处理方式 |
|------|----------|----------|
| 采集 | 单个信源 API 超时/错误 | 记录日志，跳过该信源，继续处理其他 |
| 采集 | Token 无效/过期 | 终止流程，发送告警 |
| 采集 | 所有信源均失败 | 终止流程，发送告警 |
| 过滤 | 过滤后推文为空 | 记录日志，发送"今日无重要动态"消息 |
| 排序 | 推文数据字段缺失 | 缺失字段按 0 处理，不影响排序 |
| LLM | API 调用失败 | 重试 2 次，仍失败则使用原文截断作为摘要 |
| LLM | 返回格式异常 | 使用原文前 100 字作为 fallback |
| LLM | Token 超限 | 分批处理，每批不超过 context window |
| 推送 | 飞书 Webhook 失败 | 重试 3 次（间隔 30s），仍失败记录日志 |
| 推送 | 消息超长 | 自动分段发送 |

### 日志规范

```python
import logging

logger = logging.getLogger("ai_digest")

# 关键节点日志
logger.info("开始采集，信源数量: %d", len(sources))
logger.warning("信源 %s 采集失败: %s", username, error)
logger.info("过滤完成: %d → %d 条", before, after)
logger.info("LLM 摘要生成完成，token 消耗: %d", tokens)
logger.info("飞书推送成功，发送 %d 条消息", count)
logger.error("飞书推送失败（已重试 %d 次）: %s", retries, error)
```

### 重试机制

```python
import asyncio
from typing import TypeVar, Callable

T = TypeVar("T")

async def retry_async(
    func: Callable[..., T],
    max_retries: int = 3,
    delay: float = 30.0,
    exceptions: tuple = (Exception,),
) -> T:
    """通用异步重试装饰器"""
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            return await func()
        except exceptions as e:
            last_error = e
            if attempt < max_retries:
                logger.warning("第 %d 次重试，等待 %.1fs: %s", attempt + 1, delay, e)
                await asyncio.sleep(delay)
    raise last_error
```

## Testing Strategy

### 测试分层

| 层级 | 范围 | 工具 | 说明 |
|------|------|------|------|
| 单元测试 | 各模块核心逻辑 | pytest | 过滤、排序、格式化等纯函数 |
| 属性测试 | 核心不变量验证 | pytest + hypothesis | 排序稳定性、过滤一致性、去重正确性 |
| 集成测试 | 模块间协作 | pytest + httpx mock | 完整流水线 mock 测试 |
| E2E 测试 | 真实 API 调用 | 手动 / CI | 使用真实 token 验证端到端 |

### 测试策略

- **单元测试**：覆盖过滤规则、热度计算、消息格式化、时间窗口判断等核心逻辑
- **属性测试**：验证排序、过滤、去重的数学性质（详见 Correctness Properties）
- **Mock 策略**：6551 API 和 LLM API 使用 fixture mock，飞书 Webhook 使用 httpx mock
- **属性测试库**：hypothesis（Python 生态最成熟的 PBT 库）
- **每个属性测试最少 100 次迭代**

### 依赖

```toml
[project]
name = "ai-daily-digest"
requires-python = ">=3.11"
dependencies = [
    "httpx>=0.27",
    "pyyaml>=6.0",
    "python-dotenv>=1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "hypothesis>=6.100",
    "respx>=0.21",
]
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Time window filtering

*For any* set of tweets with various `created_at` timestamps and a given reference time, the time window filter SHALL only include tweets whose `created_at` falls within the past 24 hours (UTC+8 basis), and SHALL exclude all tweets outside this window.

**Validates: Requirements 1.2**

### Property 2: Failure isolation

*For any* list of sources where a subset of API calls fail, the collection result SHALL contain tweets from all non-failing sources, and the failed sources SHALL be recorded without affecting successful collections.

**Validates: Requirements 1.4**

### Property 3: Enabled source filtering

*For any* source list with a mix of enabled and disabled sources, the collector SHALL only attempt to fetch tweets from sources where `enabled=True`, and SHALL never include tweets from disabled sources in the result.

**Validates: Requirements 2.3**

### Property 4: Pure retweet filtering

*For any* set of tweets, after filtering, the result SHALL NOT contain any tweet where `is_retweet=True` (pure RT without commentary). All non-RT tweets that pass other filters SHALL be preserved.

**Validates: Requirements 3.1**

### Property 5: Deduplication preserves highest engagement

*For any* group of tweets with text similarity above the configured threshold, the deduplication step SHALL retain exactly one tweet from the group — the one with the highest engagement score — and remove all others.

**Validates: Requirements 3.2**

### Property 6: Keyword filtering correctness

*For any* tweet and configured blacklist, if the tweet text contains any blacklisted keyword, it SHALL be removed. Conversely, if a whitelist is configured, only tweets containing at least one whitelisted keyword SHALL be retained.

**Validates: Requirements 3.3**

### Property 7: Hot score calculation

*For any* tweet with known engagement metrics (likes, retweets, replies, views) and a given weight configuration, the calculated hot score SHALL equal `likes × like_weight + retweets × retweet_weight + replies × reply_weight + views × view_weight`. For tweets from official sources, the score SHALL be further multiplied by the `official_boost` factor.

**Validates: Requirements 4.1, 4.2**

### Property 8: Top N truncation

*For any* list of scored tweets and a configured `top_n` value, the ranker output SHALL contain at most `top_n` tweets, and these SHALL be the `top_n` highest-scoring tweets in descending order.

**Validates: Requirements 4.3**

### Property 9: Category grouping completeness

*For any* set of tweet summaries each assigned a category, the grouped output SHALL contain every summary exactly once, placed in its correct category group. No summary SHALL be lost or duplicated during grouping.

**Validates: Requirements 5.3**

### Property 10: Feishu message format validity

*For any* digest content, the formatted Feishu message SHALL be a valid post-type payload containing: `msg_type` = "post", a `title` field, and a `content` array where each element uses valid tag types ("text", "a", "at").

**Validates: Requirements 6.2**

### Property 11: Message splitting completeness

*For any* digest content that exceeds `max_message_length`, the splitting function SHALL produce multiple messages where each individual message is within the length limit, and the concatenation of all message contents SHALL equal the original content (no information loss).

**Validates: Requirements 6.3**
