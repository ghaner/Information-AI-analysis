# 信息 AI 分析代码库

16 个信息源 → 三层去重 → 新闻/科研分流分析 → 一事件一时间轴 → 双 Feed → GitHub Pages，定时自动更新。

## 目录

- `src/`：采集、去重、分析、聚类、渲染、Feed、发布、编排、报告
- `config/`：信息源、全局参数、LLM 参数占位符、密钥样例
- `tool/`：WorkBuddy 桥接、GitHub 初始化、报告打开脚本
- `test/`：探测脚本、结构检查、单元测试
- `build/`：运行时数据（articles.jsonl、events.json、pending、analysis、site）
- `report/`：HTML 交付报告
- `backup/`：重要文件备份
- `信息AI分析代码库.bat`：一键跑全流程并打开报告

## 快速开始

1. 双击 `信息AI分析代码库.bat`：采集 → 去重 → 分析 → 建轴 → 生成 Feed → 生成 HTML 报告 → 默认浏览器最大化打开，脚本窗口自动关闭。
2. 手动分步：`python src/pipeline.py --mode local`、`python src/report.py`、`python src/publish.py`。
3. 单元测试：`python test/test_core.py`。

## 信息源与分析方法

- 选股通两源走 JSON API：`config/settings.json` 的 `fetch.xgt_api` 配 base_url、请求头与端点；`config/sources.json` 用 `endpoint` 选 `latest` / `rank1` / `rank2`；API 异常时回退 HTML 并标注 `OK(HTML_FALLBACK)`。
- 事件聚类采用参考库四条件：实体锚点重叠、时间窗、动作不冲突、标题相似/包含，共享关键数字作为强信号。
- 新闻影响先写一般影响，再判断 A 股是否有可核查传导路径；不适用时 `a_share.applicable=false` 且板块个股留空。

## 分析引擎

- 默认 `auto`：`config/llm.json` 的 `openai_compatible.enabled=true`，但无密钥时自动降级规则引擎。
- 切换深度分析：设置环境变量 `LLM_API_KEY`，或复制 `config/local_secrets.json.example` 为 `local_secrets.json` 填入密钥（该文件已 gitignore）。
- 兼容协议：`base_url` + `model` 可改为 OpenAI、DeepSeek、通义、Moonshot。
- WorkBuddy 路径：定时任务「信息AI分析 · WorkBuddy LLM 精修与 Feed 同步」每日 08:00 运行；手动执行 `python tool/workbuddy_prepare.py` → 填 `build/analysis/<id>.json` → `python tool/workbuddy_apply.py`。

## 定时与发布

- `.github/workflows/update.yml`：每日北京时间 08:30 抓取并重建 Feed（GitHub Actions 用 UTC，故 `cron: '30 0 * * *'`），排在 WorkBuddy 08:00 精修任务之后，确保先分析再发布；有变更才提交推送。手动触发仍可用 `workflow_dispatch`。
- Pages：仓库 Settings → Pages → Source 选 Deploy from a branch，Branch 选 main / root。
- 首次若推送 403：`python tool/setup_github.py` 开启 workflow 写权限。
- 订阅地址：
  - `https://ghaner.github.io/Information-AI-analysis/main.xml`
  - `https://ghaner.github.io/Information-AI-analysis/updates.xml`

## 已知限制

- 选股通改用 JSON API（`api.xuangubao.com.cn`，`latest` / `rank/1`），可拿到标题、摘要、个股、板块与精确发布时间；API 失败时回退 HTML 并在源状态标注 `OK(HTML_FALLBACK)`。
- buzzing 站点偶发超时，采集器会串行重试一次。
- 百度热搜无可靠发布时间，按 first_seen + 跨轮次去重控制重复。
- 规则引擎不生成社会舆论、专业解读与推演，字段标注「待 WorkBuddy LLM 精修」。

## 参考方法论

见 `report/交付报告.html` 末尾 MLA 引用列表。
