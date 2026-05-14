"""AI 资讯日报 - 主流程编排"""

import asyncio
import logging
import os
import sys
import time
from datetime import datetime, timezone, timedelta

from .config import load_settings, load_sources, ROOT_DIR
from .fetcher import TwitterFetcher
from .filter import TweetFilter
from .ranker import TweetRanker
from .summarizer import DigestSummarizer
from .renderer import FeishuRenderer
from .sender import FeishuSender

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("ai-daily-digest")


async def run_daily_digest() -> None:
    """主流程：采集 → 过滤 → 排序 → 摘要 → 渲染 → 推送"""
    start_time = time.time()
    logger.info("=" * 50)
    logger.info("AI 日报生成开始")
    logger.info("=" * 50)

    # ===== 1. 加载配置 =====
    settings = load_settings()
    sources = load_sources()
    logger.info(f"配置加载完成: {len(sources)} 个信源")

    # 环境变量检查
    llm_api_key = os.getenv("LLM_API_KEY")
    llm_base_url = os.getenv("LLM_BASE_URL", settings.llm_base_url)
    feishu_webhook_url = os.getenv("FEISHU_WEBHOOK_URL")

    if not llm_api_key:
        logger.error("缺少环境变量 LLM_API_KEY")
        return
    if not feishu_webhook_url:
        logger.error("缺少环境变量 FEISHU_WEBHOOK_URL")
        return

    # 初始化飞书发送器（用于异常通知）
    sender = FeishuSender(
        webhook_url=feishu_webhook_url,
        max_retries=settings.feishu_max_retries,
        retry_interval=settings.feishu_retry_interval,
    )

    try:
        # ===== 2. 采集推文 =====
        logger.info("开始采集推文...")
        fetcher = TwitterFetcher(settings=settings)
        tweets = await fetcher.fetch_all_sources(sources)
        logger.info(f"采集完成: 共 {len(tweets)} 条原始推文")

        if not tweets:
            logger.warning("未采集到任何推文，发送异常通知")
            await sender.send_error_notification(
                "今日未采集到任何推文，可能是 API 异常或所有信源均无更新。"
            )
            return

        # ===== 3. 过滤去重 =====
        logger.info("开始过滤与去重...")
        tweet_filter = TweetFilter(settings)
        tweets = tweet_filter.filter_tweets(tweets)
        tweets = tweet_filter.deduplicate(tweets)
        logger.info(f"过滤去重后: {len(tweets)} 条")

        if not tweets:
            logger.warning("过滤后无有效推文")
            await sender.send_error_notification("今日过滤后无有效 AI 资讯内容。")
            return

        # ===== 4. 热度排序 =====
        logger.info("开始热度排序...")
        ranker = TweetRanker(settings, sources)
        tweets = ranker.rank(tweets, top_n=settings.max_items)
        logger.info(f"排序后取 top {len(tweets)} 条")

        # ===== 5. LLM 摘要 =====
        logger.info("开始 LLM 摘要生成...")
        summarizer = DigestSummarizer(
            api_key=llm_api_key,
            base_url=llm_base_url,
            model=settings.llm_model,
            settings=settings,
        )

        # 日期字符串（北京时间）
        tz_cn = timezone(timedelta(hours=8))
        date_str = datetime.now(tz_cn).strftime("%Y-%m-%d")

        digest = await summarizer.summarize_tweets(tweets, date_str)
        logger.info(
            f"摘要生成完成: {len(digest.highlights)} 条要点, "
            f"{len(digest.items)} 条详情"
        )

        # ===== 6. 渲染飞书消息 =====
        logger.info("渲染飞书消息...")
        renderer = FeishuRenderer()
        messages = renderer.render(digest)
        logger.info(f"渲染完成: {len(messages)} 条消息")

        # ===== 7. 推送 =====
        logger.info("推送到飞书...")
        success = await sender.send_digest(messages)

        if success:
            logger.info("✅ 日报推送成功！")
        else:
            logger.error("❌ 日报推送部分失败")

    except Exception as e:
        logger.exception(f"日报生成过程中发生异常: {e}")
        try:
            await sender.send_error_notification(f"日报生成异常: {str(e)[:200]}")
        except Exception:
            pass

    # 统计耗时
    elapsed = time.time() - start_time
    logger.info(f"总耗时: {elapsed:.1f}s")
    logger.info("=" * 50)


def cli():
    """命令行入口"""
    asyncio.run(run_daily_digest())


if __name__ == "__main__":
    cli()
