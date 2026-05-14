"""飞书消息渲染模块 - 生成飞书 post 富文本结构"""

import logging
from collections import defaultdict

from .summarizer import DigestContent, DigestItem

logger = logging.getLogger(__name__)

# 分类对应的 emoji
CATEGORY_EMOJI = {
    "模型发布": "📦",
    "工具更新": "🛠",
    "行业观点": "💡",
    "技术解读": "🔬",
    "创业动态": "🚀",
    "其他": "📌",
}

# 飞书单条消息内容长度限制（字符数，保守估计）
MAX_MESSAGE_LENGTH = 4000


class FeishuRenderer:
    """飞书消息渲染器"""

    def render(self, content: DigestContent) -> list[dict]:
        """
        生成飞书 post 类型富文本消息体
        如果内容过长会自动拆分为多条消息
        """
        # 构建完整的消息内容行
        all_lines = []

        # 今日要点
        all_lines.append([{"tag": "text", "text": "🔥 今日要点\n"}])
        for i, highlight in enumerate(content.highlights, 1):
            all_lines.append([{"tag": "text", "text": f"{i}. {highlight}\n"}])
        all_lines.append([{"tag": "text", "text": "\n"}])

        # 按分类分组
        grouped = self._group_by_category(content.items)

        for category, items in grouped.items():
            emoji = CATEGORY_EMOJI.get(category, "📌")
            all_lines.append([{"tag": "text", "text": f"{emoji} {category}\n"}])

            for item in items:
                # 摘要行
                line = [
                    {"tag": "text", "text": f"• {item.summary}"},
                ]
                all_lines.append(line)

                # 来源和链接行
                source_line = [
                    {"tag": "text", "text": f"  — @{item.source_username} "},
                    {"tag": "a", "text": "🔗原文", "href": item.tweet_url},
                    {"tag": "text", "text": "\n"},
                ]
                all_lines.append(source_line)

            all_lines.append([{"tag": "text", "text": "\n"}])

        # 检查是否需要拆分
        messages = self._split_into_messages(content, all_lines)
        return messages

    def _split_into_messages(
        self, content: DigestContent, all_lines: list[list[dict]]
    ) -> list[dict]:
        """将内容拆分为多条飞书消息（如果超长）"""
        messages = []
        current_lines = []
        current_length = 0
        part_num = 1

        for line in all_lines:
            line_length = sum(len(elem.get("text", "")) for elem in line)

            if current_length + line_length > MAX_MESSAGE_LENGTH and current_lines:
                # 当前消息已满，生成一条消息
                title = self._make_title(content.date, part_num if len(all_lines) > MAX_MESSAGE_LENGTH else None)
                messages.append(self._build_message(title, current_lines))
                current_lines = []
                current_length = 0
                part_num += 1

            current_lines.append(line)
            current_length += line_length

        # 最后一批
        if current_lines:
            title = self._make_title(content.date, part_num if part_num > 1 else None)
            messages.append(self._build_message(title, current_lines))

        return messages

    @staticmethod
    def _make_title(date: str, part: int | None = None) -> str:
        """生成消息标题"""
        title = f"📰 AI 日报 | {date}"
        if part:
            title += f" (第{part}部分)"
        return title

    @staticmethod
    def _build_message(title: str, content_lines: list[list[dict]]) -> dict:
        """构建飞书 post 消息体"""
        return {
            "msg_type": "post",
            "content": {
                "post": {
                    "zh_cn": {
                        "title": title,
                        "content": content_lines,
                    }
                }
            }
        }

    @staticmethod
    def _group_by_category(items: list[DigestItem]) -> dict[str, list[DigestItem]]:
        """按分类分组，保持分类顺序"""
        # 使用有序的分类列表
        category_order = ["模型发布", "工具更新", "行业观点", "技术解读", "创业动态", "其他"]
        grouped: dict[str, list[DigestItem]] = defaultdict(list)

        for item in items:
            cat = item.category if item.category in category_order else "其他"
            grouped[cat].append(item)

        # 按预定义顺序返回，跳过空分类
        result = {}
        for cat in category_order:
            if cat in grouped and grouped[cat]:
                result[cat] = grouped[cat]

        return result
