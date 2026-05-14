"""数据采集模块 - 直接调用 X GraphQL API（通过浏览器 cookies 认证）"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path

import httpx

from .config import SourceItem, Settings, ROOT_DIR

logger = logging.getLogger(__name__)

# cookies 文件路径
COOKIES_FILE = str(ROOT_DIR / "cookies.json")

# X GraphQL 端点
GQL_BASE = "https://x.com/i/api/graphql"

# Query IDs（从 X 前端提取，公开可用）
USER_BY_SCREEN_NAME_QID = "xmU6X_CKVnQ5lSrCbAmJsg"
USER_TWEETS_QID = "E3opETHurmVJflFsUBVuUQ"

# Bearer Token（X 前端公开的 app token，所有用户共用）
BEARER_TOKEN = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"

USER_FEATURES = {
    "hidden_profile_subscriptions_enabled": True,
    "rweb_tipjar_consumption_enabled": True,
    "responsive_web_graphql_exclude_directive_enabled": True,
    "verified_phone_label_enabled": False,
    "subscriptions_verification_info_is_identity_verified_enabled": True,
    "subscriptions_verification_info_verified_since_enabled": True,
    "highlights_tweets_tab_ui_enabled": True,
    "responsive_web_twitter_article_notes_tab_enabled": True,
    "subscriptions_feature_can_gift_premium": True,
    "creator_subscriptions_tweet_preview_api_enabled": True,
    "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
    "responsive_web_graphql_timeline_navigation_enabled": True,
}

TWEET_FEATURES = {
    "rweb_tipjar_consumption_enabled": True,
    "responsive_web_graphql_exclude_directive_enabled": True,
    "verified_phone_label_enabled": False,
    "creator_subscriptions_tweet_preview_api_enabled": True,
    "responsive_web_graphql_timeline_navigation_enabled": True,
    "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
    "communities_web_enable_tweet_community_results_fetch": True,
    "c9s_tweet_anatomy_moderator_badge_enabled": True,
    "articles_preview_enabled": True,
    "responsive_web_edit_tweet_api_enabled": True,
    "graphql_is_translatable_rweb_tweet_is_translatable_enabled": True,
    "view_counts_everywhere_api_enabled": True,
    "longform_notetweets_consumption_enabled": True,
    "responsive_web_twitter_article_tweet_consumption_enabled": True,
    "tweet_awards_web_tipping_enabled": False,
    "creator_subscriptions_quote_tweet_preview_enabled": False,
    "freedom_of_speech_not_reach_fetch_enabled": True,
    "standardized_nudges_misinfo": True,
    "tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled": True,
    "rweb_video_timestamps_enabled": True,
    "longform_notetweets_rich_text_read_enabled": True,
    "longform_notetweets_inline_media_enabled": True,
    "responsive_web_enhance_cards_enabled": False,
}


@dataclass
class Tweet:
    """推文数据模型"""
    id: str
    text: str
    author_username: str
    author_name: str
    created_at: datetime
    likes: int = 0
    retweets: int = 0
    replies: int = 0
    views: int = 0
    quote_count: int = 0
    is_retweet: bool = False
    is_reply: bool = False
    is_quote: bool = False
    url: str = ""
    hashtags: list[str] = field(default_factory=list)
    media: list[dict] = field(default_factory=list)
    language: str = ""

    @property
    def tweet_url(self) -> str:
        """生成推文链接"""
        if self.url:
            return self.url
        return f"https://x.com/{self.author_username}/status/{self.id}"


class TwitterFetcher:
    """Twitter 数据采集器（直接调用 X GraphQL API）"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.time_window_hours = settings.time_window_hours
        self.request_delay = settings.twitter_request_delay
        self._cookies: dict | None = None
        self._headers: dict | None = None
        self._client: httpx.AsyncClient | None = None

    def _load_cookies(self) -> dict:
        """加载浏览器 cookies"""
        if self._cookies is not None:
            return self._cookies

        if not Path(COOKIES_FILE).exists():
            raise RuntimeError(
                f"找不到 cookies 文件: {COOKIES_FILE}\n"
                "请从浏览器导出 x.com 的 cookies（JSON 格式）保存到项目根目录。"
            )

        with open(COOKIES_FILE, "r", encoding="utf-8") as f:
            browser_cookies = json.load(f)

        self._cookies = {c["name"]: c["value"] for c in browser_cookies}
        return self._cookies

    def _build_headers(self) -> dict:
        """构建请求头"""
        if self._headers is not None:
            return self._headers

        cookies = self._load_cookies()
        ct0 = cookies.get("ct0", "")

        self._headers = {
            "Authorization": f"Bearer {BEARER_TOKEN}",
            "X-Csrf-Token": ct0,
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
            "X-Twitter-Active-User": "yes",
            "X-Twitter-Auth-Type": "OAuth2Session",
            "X-Twitter-Client-Language": "en",
        }
        return self._headers

    async def _get_client(self) -> httpx.AsyncClient:
        """获取或创建 HTTP 客户端"""
        if self._client is not None and not self._client.is_closed:
            return self._client

        cookies = self._load_cookies()
        proxy = os.getenv("HTTP_PROXY", "")

        httpx_cookies = httpx.Cookies()
        for name, value in cookies.items():
            httpx_cookies.set(name, value, domain=".x.com")

        self._client = httpx.AsyncClient(
            proxy=proxy if proxy else None,
            cookies=httpx_cookies,
            timeout=30,
            follow_redirects=True,
        )
        return self._client

    async def close(self):
        """关闭 HTTP 客户端"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def _get_user_id(self, username: str) -> str | None:
        """获取用户 ID"""
        client = await self._get_client()
        headers = self._build_headers()

        variables = {"screen_name": username, "withSafetyModeUserFields": True}
        params = {
            "variables": json.dumps(variables),
            "features": json.dumps(USER_FEATURES),
        }
        url = f"{GQL_BASE}/{USER_BY_SCREEN_NAME_QID}/UserByScreenName"

        try:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["data"]["user"]["result"]["rest_id"]
        except httpx.HTTPStatusError as e:
            logger.warning(f"@{username}: HTTP {e.response.status_code}")
            return None
        except (KeyError, TypeError) as e:
            logger.warning(f"@{username}: 解析用户信息失败: {e}")
            return None
        except Exception as e:
            logger.warning(f"@{username}: 获取用户信息异常: {e}")
            return None

    async def _get_raw_tweets(self, user_id: str, count: int = 40) -> list[dict]:
        """获取用户原始推文数据"""
        client = await self._get_client()
        headers = self._build_headers()

        variables = {
            "userId": user_id,
            "count": count,
            "includePromotedContent": False,
            "withQuickPromoteEligibilityTweetFields": False,
            "withVoice": True,
            "withV2Timeline": True,
        }
        params = {
            "variables": json.dumps(variables),
            "features": json.dumps(TWEET_FEATURES),
        }
        url = f"{GQL_BASE}/{USER_TWEETS_QID}/UserTweets"

        resp = await client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        data = resp.json()

        # 解析 timeline 结构
        tweets = []
        try:
            instructions = data["data"]["user"]["result"]["timeline_v2"]["timeline"]["instructions"]
            for instruction in instructions:
                if instruction.get("type") == "TimelineAddEntries":
                    for entry in instruction.get("entries", []):
                        content = entry.get("content", {})
                        if content.get("entryType") == "TimelineTimelineItem":
                            tweet_result = (
                                content.get("itemContent", {})
                                .get("tweet_results", {})
                                .get("result", {})
                            )
                            if tweet_result:
                                # 处理 TweetWithVisibilityResults 包装
                                if tweet_result.get("__typename") == "TweetWithVisibilityResults":
                                    tweet_result = tweet_result.get("tweet", {})
                                if tweet_result.get("__typename") == "Tweet":
                                    tweets.append(tweet_result)
        except (KeyError, TypeError):
            pass

        return tweets

    def _parse_tweet(self, raw: dict, cutoff_time: datetime) -> Tweet | None:
        """解析原始推文数据为 Tweet 对象"""
        try:
            legacy = raw.get("legacy", {})
            if not legacy:
                return None

            # 解析时间
            created_str = legacy.get("created_at", "")
            created_at = self._parse_time(created_str)
            if not created_at or created_at < cutoff_time:
                return None

            # 作者信息
            core = raw.get("core", {}).get("user_results", {}).get("result", {})
            author_legacy = core.get("legacy", {})
            author_username = author_legacy.get("screen_name", "")
            author_name = author_legacy.get("name", "")

            # 判断类型
            full_text = legacy.get("full_text", "")
            is_retweet = full_text.startswith("RT @")
            is_reply = bool(legacy.get("in_reply_to_status_id_str"))
            is_quote = bool(legacy.get("is_quote_status"))

            # 互动数据
            views_str = raw.get("views", {}).get("count", "0")
            views = int(views_str) if views_str else 0

            # hashtags
            entities = legacy.get("entities", {})
            hashtags = [h.get("text", "") for h in entities.get("hashtags", [])]

            tweet = Tweet(
                id=legacy.get("id_str", raw.get("rest_id", "")),
                text=full_text,
                author_username=author_username,
                author_name=author_name,
                created_at=created_at,
                likes=legacy.get("favorite_count", 0),
                retweets=legacy.get("retweet_count", 0),
                replies=legacy.get("reply_count", 0),
                views=views,
                quote_count=legacy.get("quote_count", 0),
                is_retweet=is_retweet,
                is_reply=is_reply,
                is_quote=is_quote,
                hashtags=hashtags,
                language=legacy.get("lang", ""),
            )
            tweet.url = tweet.tweet_url
            return tweet

        except Exception as e:
            logger.debug(f"解析推文失败: {e}")
            return None

    @staticmethod
    def _parse_time(time_str: str) -> datetime | None:
        """解析 Twitter 时间格式"""
        if not time_str:
            return None
        try:
            # Twitter 格式: "Mon May 11 20:45:59 +0000 2026"
            dt = datetime.strptime(time_str, "%a %b %d %H:%M:%S %z %Y")
            return dt
        except ValueError:
            return None

    async def fetch_user_tweets(
        self, username: str, since_hours: int | None = None
    ) -> list[Tweet]:
        """获取指定用户过去 N 小时的推文"""
        if since_hours is None:
            since_hours = self.time_window_hours

        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=since_hours)

        try:
            # 获取用户 ID
            user_id = await self._get_user_id(username)
            if not user_id:
                return []

            # 获取推文
            raw_tweets = await self._get_raw_tweets(user_id)

            # 解析并过滤
            tweets = []
            for raw in raw_tweets:
                tweet = self._parse_tweet(raw, cutoff_time)
                if tweet:
                    tweets.append(tweet)

            logger.info(f"@{username}: {len(tweets)} 条推文（{since_hours}h 内）")
            return tweets

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                logger.warning(f"@{username}: 触发 rate limit，等待后重试")
            else:
                logger.warning(f"@{username}: HTTP {e.response.status_code}")
            return []
        except Exception as e:
            logger.warning(f"@{username}: 采集失败 - {e}")
            return []

    async def fetch_all_sources(self, sources: list[SourceItem]) -> list[Tweet]:
        """批量采集所有启用信源的推文"""
        all_tweets: list[Tweet] = []
        success_count = 0
        fail_count = 0

        enabled_sources = [s for s in sources if s.enabled]
        total = len(enabled_sources)

        for i, source in enumerate(enabled_sources, 1):
            try:
                tweets = await self.fetch_user_tweets(source.username)
                all_tweets.extend(tweets)
                if tweets:
                    success_count += 1
                else:
                    fail_count += 1

                # 进度日志
                if i % 10 == 0:
                    logger.info(f"采集进度: {i}/{total}")

                # 请求间隔，避免 rate limit
                await asyncio.sleep(self.request_delay)

            except Exception as e:
                logger.error(f"@{source.username}: 异常 - {e}")
                fail_count += 1
                await asyncio.sleep(self.request_delay * 2)

        # 关闭客户端
        await self.close()

        logger.info(
            f"采集完成: {success_count} 成功, {fail_count} 失败, "
            f"共 {len(all_tweets)} 条推文"
        )
        return all_tweets
