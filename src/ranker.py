"""热度排序模块"""

import logging

from .config import Settings, SourceItem
from .fetcher import Tweet

logger = logging.getLogger(__name__)


class TweetRanker:
    """推文热度排序"""

    def __init__(self, settings: Settings, sources: list[SourceItem]):
        self.settings = settings
        self.heat_formula = settings.heat_formula
        self.boost_config = settings.boost
        # 构建用户名到信源的映射
        self._source_map: dict[str, SourceItem] = {
            s.username.lower(): s for s in sources
        }

    def calculate_heat(self, tweet: Tweet) -> float:
        """计算基础热度分"""
        heat = (
            tweet.likes * self.heat_formula.get("likes", 1)
            + tweet.retweets * self.heat_formula.get("retweets", 3)
            + tweet.replies * self.heat_formula.get("replies", 2)
            + tweet.views * self.heat_formula.get("views", 0.01)
        )
        return heat

    def apply_boost(self, tweet: Tweet, heat: float) -> float:
        """应用提权规则"""
        source = self._source_map.get(tweet.author_username.lower())

        # 大厂官方号提权
        if source and source.category == "officials":
            heat *= self.boost_config.get("official_multiplier", 2.0)

        # 包含发布关键词提权
        release_keywords = self.boost_config.get("release_keywords", [])
        text_lower = tweet.text.lower()
        if any(kw.lower() in text_lower for kw in release_keywords):
            heat *= self.boost_config.get("release_keywords_multiplier", 1.5)

        # 高优先级信源提权
        if source and source.priority >= 8:
            heat *= self.boost_config.get("high_priority_multiplier", 1.3)

        return heat

    def rank(self, tweets: list[Tweet], top_n: int | None = None) -> list[Tweet]:
        """排序并截取 top N"""
        if top_n is None:
            top_n = self.settings.max_items

        # 计算每条推文的最终热度分
        scored: list[tuple[Tweet, float]] = []
        for tweet in tweets:
            heat = self.calculate_heat(tweet)
            heat = self.apply_boost(tweet, heat)
            scored.append((tweet, heat))

        # 按热度降序排列
        scored.sort(key=lambda x: x[1], reverse=True)

        # 截取 top N
        result = [t for t, _ in scored[:top_n]]

        if scored:
            top_heat = scored[0][1] if scored else 0
            min_heat = scored[min(top_n - 1, len(scored) - 1)][1] if scored else 0
            logger.info(
                f"排序完成: 取 top {top_n}, "
                f"热度范围 {min_heat:.0f} ~ {top_heat:.0f}"
            )

        return result
