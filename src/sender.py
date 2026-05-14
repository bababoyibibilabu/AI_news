"""飞书 Webhook 推送模块"""

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)


class FeishuSender:
    """飞书 Webhook 消息发送器"""

    def __init__(self, webhook_url: str, max_retries: int = 3, retry_interval: int = 30):
        self.webhook_url = webhook_url
        self.max_retries = max_retries
        self.retry_interval = retry_interval

    async def send(self, message: dict) -> bool:
        """
        发送单条消息到飞书 Webhook
        失败时重试，最多 max_retries 次
        """
        for attempt in range(1, self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    resp = await client.post(
                        self.webhook_url,
                        json=message,
                        headers={"Content-Type": "application/json"},
                    )
                    resp.raise_for_status()
                    result = resp.json()

                    # 飞书返回 code=0 表示成功
                    if result.get("code") == 0 or result.get("StatusCode") == 0:
                        logger.info("飞书消息发送成功")
                        return True
                    else:
                        error_msg = result.get("msg", result.get("StatusMessage", "未知错误"))
                        logger.warning(
                            f"飞书返回错误 (尝试 {attempt}/{self.max_retries}): {error_msg}"
                        )

            except httpx.HTTPStatusError as e:
                logger.warning(
                    f"飞书 HTTP 错误 (尝试 {attempt}/{self.max_retries}): "
                    f"status={e.response.status_code}"
                )
            except httpx.RequestError as e:
                logger.warning(
                    f"飞书网络错误 (尝试 {attempt}/{self.max_retries}): {e}"
                )
            except Exception as e:
                logger.error(f"飞书发送未知错误: {e}")

            # 等待后重试
            if attempt < self.max_retries:
                logger.info(f"等待 {self.retry_interval}s 后重试...")
                await asyncio.sleep(self.retry_interval)

        logger.error(f"飞书消息发送失败，已重试 {self.max_retries} 次")
        return False

    async def send_digest(self, messages: list[dict]) -> bool:
        """发送日报（可能包含多条消息）"""
        if not messages:
            logger.warning("没有消息需要发送")
            return False

        success_count = 0
        for i, msg in enumerate(messages, 1):
            logger.info(f"发送消息 {i}/{len(messages)}...")
            if await self.send(msg):
                success_count += 1
            else:
                logger.error(f"消息 {i}/{len(messages)} 发送失败")

            # 多条消息之间间隔 1s，避免触发限流
            if i < len(messages):
                await asyncio.sleep(1)

        all_success = success_count == len(messages)
        if all_success:
            logger.info(f"日报推送完成: {success_count}/{len(messages)} 条消息全部成功")
        else:
            logger.warning(f"日报推送部分失败: {success_count}/{len(messages)} 条成功")

        return all_success

    async def send_error_notification(self, error_msg: str) -> None:
        """发送异常通知"""
        message = {
            "msg_type": "text",
            "content": {
                "text": f"⚠️ AI 日报生成异常\n\n{error_msg}\n\n请检查日志排查问题。"
            }
        }
        await self.send(message)
