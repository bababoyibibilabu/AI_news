# X Daily Digest 📰

自动化 X（Twitter）资讯日报工具。每天定时采集指定博主和官方号的推文，经 LLM 生成中文摘要后推送到飞书群。

**开箱即用，配置驱动** — 换一套信源列表就能做任何领域的日报（AI、加密、前端、财经...）。

## 功能

- 📡 从 X 采集 130+ 信源的推文（直接调用 GraphQL API，免费无限制）
- 🧹 自动过滤纯转发、广告，相似内容去重
- 🔥 按互动数据加权排序，重要信息优先
- 🤖 LLM 生成中文摘要 + 分类 + 今日要点
- 📨 飞书 Webhook 富文本推送，支持链接跳转
- ⏰ 支持 GitHub Actions 定时执行或本地 cron

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 导出 X 的 Cookies

1. 用 Chrome 登录 x.com
2. 安装扩展 [Cookie-Editor](https://chromewebstore.google.com/detail/cookie-editor/hlkenndednhfkekhgcdicdfddnkalmdm)
3. 在 x.com 页面导出 cookies 为 JSON
4. 保存为项目根目录的 `cookies.json`

### 3. 配置环境变量

```bash
cp .env.example .env
```

填入：
- `HTTP_PROXY` — 代理地址（国内访问 X 需要）
- `LLM_API_KEY` — LLM API Key（OpenAI 兼容格式）
- `LLM_BASE_URL` — LLM API 地址
- `FEISHU_WEBHOOK_URL` — 飞书群机器人 Webhook

### 4. 运行

```bash
python -m src.main
```

## 部署

### GitHub Actions（推荐）

已内置 workflow，每天北京时间 8:00 自动执行。

1. Fork 本仓库
2. 在 Settings → Secrets 添加环境变量
3. 将 `cookies.json` 内容存为 Secret（或用 artifact）

### 本地 Cron

```bash
0 8 * * * cd /path/to/project && python -m src.main >> logs/digest.log 2>&1
```

## 自定义

### 换领域

只需修改三个文件：
- `config/sources.yaml` — 信源列表
- `config/settings.yaml` — 关键词、分类
- `prompts/digest_prompt.txt` — LLM 提示词

### 调整参数

`config/settings.yaml` 可配置：
- 推送时间、时间窗口
- 热度公式权重
- 过滤黑名单
- 日报条目数量
- LLM 模型

## 项目结构

```
├── config/
│   ├── settings.yaml      # 全局设置
│   └── sources.yaml       # 信源列表（130+ AI 领域信源）
├── prompts/
│   └── digest_prompt.txt  # LLM Prompt 模板
├── src/
│   ├── main.py            # 主入口
│   ├── config.py          # 配置加载
│   ├── fetcher.py         # X GraphQL API 采集
│   ├── filter.py          # 过滤去重
│   ├── ranker.py          # 热度排序
│   ├── summarizer.py      # LLM 摘要
│   ├── renderer.py        # 飞书消息渲染
│   └── sender.py          # 飞书推送
├── .github/workflows/     # GitHub Actions
├── cookies.json           # X 登录凭证（不入库）
├── .env                   # 环境变量（不入库）
└── requirements.txt
```

## 日报效果示例

```
📰 AI 日报 | 2026-05-13

🔥 今日要点
1. NVIDIA 发布新一代 AI 推理加速方案
2. Demis Hassabis 分享 AlphaFold 最新进展
3. Qwen 开源新版本模型

📦 模型发布
• Qwen 发布新版开源模型... — @Alibaba_Qwen 🔗原文

🛠 工具更新
• NVIDIA AI 推出新推理优化工具... — @NVIDIAAI 🔗原文

💡 行业观点
• Yann LeCun 讨论 AGI 路径... — @ylecun 🔗原文
```

## License

MIT
