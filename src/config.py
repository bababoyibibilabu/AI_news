"""配置加载模块"""

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent


@dataclass
class SourceItem:
    """信源条目"""
    username: str
    display_name: str
    category: str  # cn_bloggers / en_bloggers / officials / leaders
    tags: list[str] = field(default_factory=list)
    priority: int = 5
    enabled: bool = True


@dataclass
class Settings:
    """全局设置"""
    # 调度
    push_time: str = "08:00"
    timezone: str = "Asia/Shanghai"
    time_window_hours: int = 24

    # 日报
    max_items: int = 30
    highlight_count: int = 5
    categories: list[str] = field(default_factory=lambda: [
        "模型发布", "工具更新", "行业观点", "技术解读", "创业动态", "其他"
    ])

    # 热度公式
    heat_formula: dict = field(default_factory=lambda: {
        "likes": 1, "retweets": 3, "replies": 2, "views": 0.01
    })

    # 提权
    boost: dict = field(default_factory=lambda: {
        "official_multiplier": 2.0,
        "release_keywords_multiplier": 1.5,
        "high_priority_multiplier": 1.3,
        "release_keywords": [
            "launch", "release", "announce", "announcing",
            "introducing", "发布", "开源", "上线", "open source", "now available"
        ]
    })

    # LLM
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = ""
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.3

    # 过滤
    remove_pure_retweets: bool = True
    remove_pure_replies: bool = True
    similarity_threshold: float = 0.85
    blacklist_keywords: list[str] = field(default_factory=lambda: [
        "抽奖", "giveaway", "airdrop", "广告", "sponsored", "ad"
    ])

    # Twitter (twikit)
    twitter_max_concurrency: int = 3  # 保守并发，避免 rate limit
    twitter_request_delay: int = 3    # 请求间隔（秒）

    # 飞书
    feishu_max_retries: int = 3
    feishu_retry_interval: int = 30


def load_settings(path: str | None = None) -> Settings:
    """加载全局设置"""
    if path is None:
        path = str(ROOT_DIR / "config" / "settings.yaml")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    settings = Settings()

    # 调度
    schedule = data.get("schedule", {})
    settings.push_time = schedule.get("push_time", settings.push_time)
    settings.timezone = schedule.get("timezone", settings.timezone)
    settings.time_window_hours = schedule.get("time_window_hours", settings.time_window_hours)

    # 日报
    digest = data.get("digest", {})
    settings.max_items = digest.get("max_items", settings.max_items)
    settings.highlight_count = digest.get("highlight_count", settings.highlight_count)
    settings.categories = digest.get("categories", settings.categories)

    # 热度
    settings.heat_formula = data.get("heat_formula", settings.heat_formula)

    # 提权
    settings.boost = data.get("boost", settings.boost)

    # LLM
    llm = data.get("llm", {})
    settings.llm_model = llm.get("model", settings.llm_model)
    settings.llm_base_url = os.getenv("LLM_BASE_URL", llm.get("base_url", ""))
    settings.llm_max_tokens = llm.get("max_tokens", settings.llm_max_tokens)
    settings.llm_temperature = llm.get("temperature", settings.llm_temperature)

    # 过滤
    filter_cfg = data.get("filter", {})
    settings.remove_pure_retweets = filter_cfg.get("remove_pure_retweets", settings.remove_pure_retweets)
    settings.remove_pure_replies = filter_cfg.get("remove_pure_replies", settings.remove_pure_replies)
    settings.similarity_threshold = filter_cfg.get("similarity_threshold", settings.similarity_threshold)
    settings.blacklist_keywords = filter_cfg.get("blacklist_keywords", settings.blacklist_keywords)

    # Twitter (twikit)
    twitter = data.get("twitter", data.get("twitter_api", {}))
    settings.twitter_max_concurrency = twitter.get("max_concurrency", settings.twitter_max_concurrency)
    settings.twitter_request_delay = twitter.get("request_delay", settings.twitter_request_delay)

    # 飞书
    feishu = data.get("feishu", {})
    settings.feishu_max_retries = feishu.get("max_retries", settings.feishu_max_retries)
    settings.feishu_retry_interval = feishu.get("retry_interval", settings.feishu_retry_interval)

    return settings


def load_sources(path: str | None = None) -> list[SourceItem]:
    """加载信源列表"""
    if path is None:
        path = str(ROOT_DIR / "config" / "sources.yaml")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    sources_data = data.get("sources", {})
    sources: list[SourceItem] = []

    for category, items in sources_data.items():
        for item in items:
            if not item.get("enabled", True):
                continue
            sources.append(SourceItem(
                username=item["username"],
                display_name=item.get("display_name", item["username"]),
                category=category,
                tags=item.get("tags", []),
                priority=item.get("priority", 5),
                enabled=item.get("enabled", True),
            ))

    return sources
