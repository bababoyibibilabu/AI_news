"""LLM 摘要生成模块"""

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from openai import AsyncOpenAI

from .config import Settings, ROOT_DIR
from .fetcher import Tweet

logger = logging.getLogger(__name__)


@dataclass
class DigestItem:
    """日报条目"""
    summary: str
    category: str
    source_username: str
    source_name: str
    tweet_url: str
    heat_score: float = 0.0


@dataclass
class DigestContent:
    """日报内容"""
    date: str
    highlights: list[str] = field(default_factory=list)
    items: list[DigestItem] = field(default_factory=list)


class DigestSummarizer:
    """LLM 摘要生成器"""

    # 每批处理的推文数量（避免超 token 限制）
    BATCH_SIZE = 15

    def __init__(self, api_key: str, base_url: str, model: str, settings: Settings):
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.settings = settings
        self.prompt_template = self._load_prompt()

    @staticmethod
    def _load_prompt() -> str:
        """加载 Prompt 模板"""
        prompt_path = ROOT_DIR / "prompts" / "digest_prompt.txt"
        if prompt_path.exists():
            return prompt_path.read_text(encoding="utf-8")
        # 兜底 Prompt
        return (
            "请将以下推文整理为中文日报，输出 JSON 格式，"
            "包含 highlights（3-5条要点）和 items（每条含 summary, category, "
            "source_username, source_name, tweet_url）。\n\n{tweets_content}"
        )

    def _format_tweets_for_prompt(self, tweets: list[Tweet]) -> str:
        """将推文格式化为 Prompt 输入"""
        lines = []
        for i, tweet in enumerate(tweets, 1):
            lines.append(
                f"[{i}] @{tweet.author_username} ({tweet.author_name})\n"
                f"    内容: {tweet.text[:500]}\n"
                f"    互动: ❤️{tweet.likes} 🔁{tweet.retweets} 💬{tweet.replies} 👁️{tweet.views}\n"
                f"    链接: {tweet.tweet_url}\n"
                f"    时间: {tweet.created_at.strftime('%Y-%m-%d %H:%M UTC')}\n"
            )
        return "\n".join(lines)

    async def summarize_tweets(self, tweets: list[Tweet], date_str: str) -> DigestContent:
        """生成完整日报内容"""
        if not tweets:
            return DigestContent(date=date_str, highlights=["今日无重要 AI 资讯"], items=[])

        # 分批处理
        all_items: list[DigestItem] = []
        all_highlights: list[str] = []

        batches = [
            tweets[i:i + self.BATCH_SIZE]
            for i in range(0, len(tweets), self.BATCH_SIZE)
        ]

        for batch_idx, batch in enumerate(batches):
            logger.info(f"LLM 摘要: 处理第 {batch_idx + 1}/{len(batches)} 批 ({len(batch)} 条)")
            try:
                result = await self._call_llm(batch)
                if result:
                    all_items.extend(result.get("items", []))
                    all_highlights.extend(result.get("highlights", []))
            except Exception as e:
                logger.error(f"LLM 调用失败 (batch {batch_idx + 1}): {e}")
                # 降级：直接使用原文
                for tweet in batch:
                    all_items.append({
                        "summary": tweet.text[:200],
                        "category": "其他",
                        "source_username": tweet.author_username,
                        "source_name": tweet.author_name,
                        "tweet_url": tweet.tweet_url,
                    })

        # 如果有多批，只保留最重要的 highlights
        highlights = all_highlights[:self.settings.highlight_count]

        # 转换为 DigestItem 对象
        digest_items = []
        for item in all_items:
            if isinstance(item, dict):
                digest_items.append(DigestItem(
                    summary=item.get("summary", ""),
                    category=item.get("category", "其他"),
                    source_username=item.get("source_username", ""),
                    source_name=item.get("source_name", ""),
                    tweet_url=item.get("tweet_url", ""),
                ))
            elif isinstance(item, DigestItem):
                digest_items.append(item)

        return DigestContent(
            date=date_str,
            highlights=highlights,
            items=digest_items,
        )

    async def _call_llm(self, tweets: list[Tweet]) -> dict | None:
        """调用 LLM API"""
        tweets_content = self._format_tweets_for_prompt(tweets)
        prompt = self.prompt_template.replace("{tweets_content}", tweets_content)

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "你是专业的 AI 资讯编辑，输出严格的 JSON 格式。",
                    },
                    {"role": "user", "content": prompt},
                ],
                max_tokens=self.settings.llm_max_tokens,
                temperature=self.settings.llm_temperature,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            if not content:
                return None

            # 解析 JSON
            result = json.loads(content)
            return result

        except json.JSONDecodeError as e:
            logger.error(f"LLM 输出 JSON 解析失败: {e}")
            return None
        except Exception as e:
            logger.error(f"LLM API 调用异常: {e}")
            raise
