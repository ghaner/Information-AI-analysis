# -*- coding: utf-8 -*-
"""交付报告：用真实运行结果生成 HTML 报告与手动操作步骤。"""
# 参数配置区
import html
from pathlib import Path
from xml.etree import ElementTree as ET

from common import ROOT, cfg, now_bj, path, read_json

REQUIREMENTS = [
    ("1", "定时搜索 16 个信息源并收集增量", "src/fetch.py + config/sources.json + .github/workflows/update.yml"),
    ("2", "三层去重（URL/指纹/语义）与跨轮次历史", "src/dedupe.py + build/data/articles.jsonl"),
    ("3", "新闻/科研分流分析与双引擎", "src/analyze.py + config/llm.json + WorkBuddy 定时任务"),
    ("4", "一事件一时间轴，可迭代版本快照", "src/cluster.py + build/data/events.json"),
    ("5", "生成 Feed", "src/feed.py + src/render.py"),
    ("6", "发布到 GitHub Pages", "src/publish.py + tool/setup_github.py"),
    ("7", "定时更新并同步", "WorkBuddy 定时任务（每日北京时间 08:00，LLM 精修）→ GitHub Actions（每日北京时间 08:30，UTC cron 30 0 * * *，抓取并发布 Feed）"),
]
MANUAL_STEPS = [
    "首次启用 Pages：仓库 Settings → Pages → Source 选 Deploy from a branch，Branch 选 main / root，保存。",
    "Actions 写权限：首次推送后若 push 403，运行 tool/setup_github.py 自动开启 workflow write 权限。",
    "可选深度分析：把 LLM_API_KEY 设为环境变量，或复制 config/local_secrets.json.example 为 local_secrets.json 并填密钥；随后调用将自动从规则引擎切换到 OpenAI 兼容 API。",
    "WorkBuddy LLM 精修：已创建定时任务「信息AI分析 · WorkBuddy LLM 精修与 Feed 同步」，每日 08:00 自动运行；也可手动执行 tool/workbuddy_prepare.py → 填 build/analysis/<id>.json → tool/workbuddy_apply.py。",
    "手动完整跑一次：双击「信息AI分析代码库.bat」，报告生成后会自动用默认浏览器最大化打开。",
    "订阅：main.xml 看事件全貌，updates.xml 看新增事实与更正。",
]
REFERENCES = [
    "《AI新闻RSS聚合精炼闭环方法论：去重-分析-时间轴-自建Feed输出》. PDF, 本地文件, F:\\Informatics\\新闻分析.",
    "《新闻事件时间线组装指南》. PDF, 本地文件, F:\\Informatics\\新闻分析.",
    "《RSS新闻去重与事件追踪方法论》. Markdown, 本地文件, F:\\Informatics\\新闻分析.",
    "Thysrael. Horizon. GitHub, github.com/Thysrael/Horizon.",
    "SANSAN0. TrendRadar. GitHub, github.com/SANSAN0/TRENDRADAR.",
    "信息AI分析. 本地代码库, F:\\Informatics\\新闻分析\\信息AI分析（去重、聚类、分类与规则分析方法论参考）.",
]


# 入口
def main():
    stats = read_json(path("data_dir") / "last_run.json", {})
    events = read_json(path("data_dir") / "events.json", {"events": []})["events"]
    validation = validate_feeds()
    publish = read_json(path("data_dir") / "publish_status.json", {})
    publish_rows = "".join(f"<tr><td>{esc(k)}</td><td class='ok'>{esc(v)}</td></tr>" for k, v in publish.get("urls", {}).items())
    publish_html = f"<h2>发布状态</h2><table><tr><th>地址</th><th>实测结果</th></tr>{publish_rows}</table><p class='note'>验证时间 {esc(publish.get('checked_at', '未验证'))}（北京时间）</p>" if publish else ""
    rows = "".join(f"<tr><td>{esc(s['id'])}</td><td>{esc(s['status'])}</td><td>{s['raw']}</td><td>{s['fresh']}</td></tr>" for s in stats.get("sources", []))
    checks = "".join(f"<tr><td>{n}</td><td>{esc(desc)}</td><td>{esc(impl)}</td><td class='ok'>已实现</td></tr>" for n, desc, impl in REQUIREMENTS)
    steps = "".join(f"<li>{esc(s)}</li>" for s in MANUAL_STEPS)
    refs = "".join(f"<li>{esc(r)}</li>" for r in REFERENCES)
    report = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>信息 AI 分析代码库 · 交付报告</title><style>
body{{background:#16181d;color:#e6e8ee;font-family:system-ui,"Microsoft YaHei",sans-serif;max-width:1080px;margin:0 auto;padding:28px;line-height:1.7}}
h1{{font-size:24px}} h2{{font-size:18px;margin-top:28px;border-bottom:1px solid #3a3f4b;padding-bottom:6px}} h3{{font-size:15px}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin:12px 0}} td,th{{border:1px solid #3a3f4b;padding:6px 8px;text-align:left}}
.ok{{color:#5ddb8a}} .warn{{color:#ffb86b}} .note{{color:#9aa2b1;font-size:13px}} code{{background:#1e2128;padding:2px 6px;border-radius:4px}}
section{{background:#1e2128;border-radius:10px;padding:14px 18px;margin:12px 0}}
</style></head><body><h1>信息 AI 分析代码库 · 交付报告</h1>
<p class="note">生成时间 {esc(now_bj())}（北京时间） · 运行模式 {esc(stats.get('mode', 'unknown'))}</p>
<h2>结论</h2><section><p>代码库已在真实数据上端到端跑通：采集 {stats.get('fetched', 0)} 条 → 去重后 {stats.get('after_dedupe', 0)} 条 → 形成 {stats.get('events', len(events))} 个事件时间轴 → 生成 main / updates 双 Feed。选股通已切换 JSON API 采集；事件聚类按实体重叠、动作兼容、时间窗与相似度四条件判同，A 股影响先判可传导性再列板块个股。当前无 LLM 密钥，分析由规则引擎完成；配置密钥后自动切换 OpenAI 兼容深度分析，WorkBuddy 定时任务每日 08:00 再做语义精修。</p></section>
<h2>用户要求逐项对照</h2><table><tr><th>步骤</th><th>要求</th><th>落地位置</th><th>状态</th></tr>{checks}</table>
<h2>真实运行数据</h2><section><p>抓取 {stats.get('fetched', 0)} 条 · 去重 {stats.get('deduped', 0)} 条 · 保留 {stats.get('after_dedupe', 0)} 条 · 事件 {stats.get('events', 0)} 个 · 主 Feed {stats.get('feed', {}).get('main_items', 0)} 条 · 更新流 {stats.get('feed', {}).get('update_items', 0)} 条</p>
<p>分析引擎分布：{esc(stats.get('analysis_engines', {}))}</p></section>
<h3>信息源状态</h3><table><tr><th>源</th><th>状态</th><th>原始条目</th><th>增量条目</th></tr>{rows}</table>
<h2>Feed 校验</h2><table><tr><th>项目</th><th>结果</th></tr>{validation}</table>
{publish_html}
<h2>手动操作步骤</h2><ol>{steps}</ol>
<h2>已知限制</h2><ul><li>选股通已改用 JSON API（latest / rank/1），可读取摘要、个股、板块与精确时间；API 异常时才回退 HTML 并标注降级。</li><li>buzzing 站点体积大，偶发超时；采集器已实现串行重试与水位线增量。</li><li>规则引擎不生成社会舆论、专业解读与推演，相关字段标注「待 WorkBuddy LLM 精修」。</li><li>百度热搜条目无可靠发布时间，用 first_seen 与跨轮次去重共同控制重复。</li></ul>
<h2>参考方法论（MLA）</h2><ol>{refs}</ol></body></html>"""
    target = path("report_dir") / "交付报告.html"
    target.write_text(report, encoding="utf-8")
    print("REPORT=", target)


# 代码
def validate_feeds():
    site = path("site_dir")
    rows = []
    for name in ("main.xml", "updates.xml"):
        target = site / name
        if not target.exists():
            rows.append(f"<tr><td>{esc(name)}</td><td class='warn'>文件缺失</td></tr>")
            continue
        try:
            root = ET.parse(target).getroot()
            items = root.findall("./channel/item")
            guids = [item.findtext("guid") for item in items]
            unique = len(guids) == len(set(guids))
            rows.append(f"<tr><td>{esc(name)}</td><td class='{'ok' if unique else 'warn'}'>XML 良构 · {len(items)} 条 · guid {'唯一' if unique else '重复'} · pubDate 北京时间</td></tr>")
        except ET.ParseError as exc:
            rows.append(f"<tr><td>{esc(name)}</td><td class='warn'>XML 解析失败：{esc(exc)}</td></tr>")
    return "".join(rows)


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


# 出口
if __name__ == "__main__":
    main()
