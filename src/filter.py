"""过滤与去重模块"""

import logging
import re
from collections import defaultdict

from .config import Settings
from .fetcher import Tweet

logger = logging.getLogger(__name__)


class TweetFilter:
    """推文过滤与去重"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.blacklist = [kw.lower() for kw in settings.blacklist_keywords]
        self.similarity_threshold = settings.similarity_threshold

    def filter_tweets(self, tweets: list[Tweet]) -> list[Tweet]:
        """执行过滤规则"""
        original_count = len(tweets)
        result = tweets

        # 1. 过滤纯 RT
        if self.settings.remove_pure_retweets:
            result = [t for t in result if not self._is_pure_retweet(t)]

        # 2. 过滤纯回复（保留有价值的回复）
        if self.settings.remove_pure_replies:
            result = [t for t in result if not self._is_low_value_reply(t)]

        # 3. 关键词黑名单
        result = [t for t in result if not self._matches_blacklist(t)]

        # 4. 过滤空内容
        result = [t for t in result if t.text.strip()]

        logger.info(f"过滤: {original_count} → {len(result)} 条（移除 {original_count - len(result)} 条）")
        return result

    def deduplicate(self, tweets: list[Tweet]) -> list[Tweet]:
        """去重：同一事件只保留最有代表性的一条"""
        if not tweets:
            return tweets

        original_count = len(tweets)

        # 按热度降序排列，优先保留高热度的
        sorted_tweets = sorted(
            tweets,
            key=lambda t: t.likes + t.retweets * 3 + t.replies * 2,
            reverse=True,
        )

        kept: list[Tweet] = []
        seen_texts: list[str] = []

        for tweet in sorted_tweets:
            normalized = self._normalize_text(tweet.text)
            if not normalized:
                continue

            # 检查是否与已保留的推文相似
            is_dup = False
            for seen in seen_texts:
                if self._text_similarity(normalized, seen) >= self.similarity_threshold:
                    is_dup = True
                    break

            if not is_dup:
                kept.append(tweet)
                seen_texts.append(normalized)

        logger.info(f"去重: {original_count} → {len(kept)} 条（合并 {original_count - len(kept)} 条）")
        return kept

    @staticmethod
    def _is_pure_retweet(tweet: Tweet) -> bool:
        """判断是否为纯转发（无附加评论）"""
        if tweet.is_retweet:
            return True
        # 以 "RT @" 开头且无其他内容
        if tweet.text.strip().startswith("RT @"):
            return True
        return False

    @staticmethod
    def _is_low_value_reply(tweet: Tweet) -> bool:
        """判断是否为低价值回复"""
        if not tweet.is_reply:
            return False
        # 高互动的回复保留
        if tweet.likes >= 50 or tweet.retweets >= 10:
            return False
        return True

    def _matches_blacklist(self, tweet: Tweet) -> bool:
        """检查是否命中黑名单关键词"""
        text_lower = tweet.text.lower()
        return any(kw in text_lower for kw in self.blacklist)

    @staticmethod
    def _normalize_text(text: str) -> str:
        """文本标准化：去除链接、@提及、多余空白"""
        # 去除 URL
        text = re.sub(r"https?://\S+", "", text)
        # 去除 @提及
        text = re.sub(r"@\w+", "", text)
        # 去除 RT 前缀
        text = re.sub(r"^RT\s*", "", text)
        # 合并空白
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _text_similarity(text1: str, text2: str) -> float:
        """
        基于字符 n-gram 的 Jaccard 相似度
        简单高效，不需要额外依赖
        """
        if not text1 or not text2:
            return 0.0

        n = 3  # trigram
        ngrams1 = set(text1[i:i+n] for i in range(len(text1) - n + 1))
        ngrams2 = set(text2[i:i+n] for i in range(len(text2) - n + 1))

        if not ngrams1 or not ngrams2:
            return 0.0

        intersection = ngrams1 & ngrams2
        union = ngrams1 | ngrams2
        return len(intersection) / len(union)
