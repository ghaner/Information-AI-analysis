# -*- coding: utf-8 -*-
"""渲染：事件详情页与 Pages 首页，时间轴 + 结构化分析 + A 股影响（涨红跌绿）。"""
# 参数配置区
import html
from pathlib import Path

from common import cfg, now_bj, path


# 入口
def render_all(events, touched=None):
    site = path("site_dir")
    (site / "event").mkdir(parents=True, exist_ok=True)
    for event in events:
        if touched and event["uid"] not in touched:
            continue
        (site / "event" / f"{event['uid']}.html").write_text(render_event(event), encoding="utf-8")
    (site / "index.html").write_text(render_index(events), encoding="utf-8")
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return site


# 代码
def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def section(title, body):
    if isinstance(body, dict):
        rows = "".join(f"<li><b>{esc(k)}</b>：{esc(v)}</li>" for k, v in body.items())
        body = f"<ul>{rows}</ul>"
    elif isinstance(body, list):
        rows = "".join(f"<li>{esc(item if not isinstance(item, dict) else item.get('text', item))}</li>" for item in body)
        body = f"<ul>{rows}</ul>"
    else:
        body = f"<p>{esc(body)}</p>"
    return f"<section><h3>{esc(title)}</h3>{body}</section>"


NEWS_SECTIONS = [("five_w_one_h", "新闻六要素"), ("stakeholder_voices", "相关方声音"), ("social_commentary", "社会评论"),
                 ("professional_interpretation", "专业解读"), ("related_research", "相关专业研究"), ("impact", "事件影响"),
                 ("source_analysis", "信源溯源"), ("forecast", "事件推演")]
RESEARCH_SECTIONS = [("background", "研究背景"), ("literature_review", "文献综述"), ("research_question", "研究问题"),
                     ("objectives", "研究目标"), ("contents", "研究内容"), ("subjects", "研究对象"), ("methods", "研究方法"),
                     ("key_points", "关键点"), ("difficulties", "难点"), ("innovations", "创新点"), ("results", "研究结果"),
                     ("conclusions", "研究结论"), ("progress", "研究进度"), ("expected_outputs", "预期成果"), ("significance", "研究意义")]


def render_event(event):
    analysis = event.get("analysis", {})
    specs = NEWS_SECTIONS if event.get("kind") == "news" else RESEARCH_SECTIONS
    sections = "".join(section(label, analysis.get(key, "待 LLM 精修")) for key, label in specs)
    a_share = analysis.get("impact", {}).get("a_share", {}) if isinstance(analysis.get("impact"), dict) else {}
    direction = "up" if any(word in str(a_share.get("price_effect", "")) for word in ("利好", "上涨", "走强")) else "down"
    rows = "".join(f"<tr><td>{esc(s)}</td><td class='{direction}'>{esc(a_share.get('price_effect', ''))}</td></tr>" for s in a_share.get("sectors", []) + a_share.get("stocks", []))
    a_share_html = f"<section><h3>A 股影响</h3><table><tr><th>板块/个股</th><th>价格影响预期</th></tr>{rows}</table><p class='note'>{esc(a_share.get('market_note', ''))}</p></section>" if rows else ""
    nodes = "".join(
        f"<li><time>{esc(f['happened_at'])}</time> <span class='kind {esc(f['kind'])}'>{esc(f['kind'])}</span> {esc(f['text'])} <a href='{esc(f['source'])}' target='_blank'>[来源]</a></li>"
        for f in event.get("facts", []))
    versions = "".join(f"<li>{esc(v['at'])} · {v['articles']} 篇 · {v['facts']} 节点</li>" for v in event.get("versions", [])[-5:])
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>{esc(event['title'])}</title><style>
body{{background:#16181d;color:#e6e8ee;font-family:system-ui,"Microsoft YaHei",sans-serif;max-width:900px;margin:0 auto;padding:24px;line-height:1.7}}
h1{{font-size:22px}} h2{{font-size:18px;border-bottom:1px solid #3a3f4b;padding-bottom:6px}} h3{{font-size:15px;margin:14px 0 4px}}
section{{margin:14px 0;padding:12px 16px;background:#1e2128;border-radius:10px}}
ul{{padding-left:20px;margin:6px 0}} li{{margin:4px 0}} .kind{{font-size:12px;padding:1px 6px;border-radius:4px;background:#2f3542}}
.up{{color:#ff6b6b}} .down{{color:#5ddb8a}} .note{{color:#9aa2b1;font-size:13px}} a{{color:#7ab7ff}}
time{{color:#9aa2b1;font-size:13px}} table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #3a3f4b;padding:6px;text-align:left}}
</style></head><body><h1>{esc(event['title'])}</h1><p class="note">{esc(event['uid'])} · {esc(event['kind'])} · 更新 {esc(event['updated_at'])}</p>
<h2>事件时间轴</h2><ul>{nodes}</ul>{a_share_html}{sections}
<h2>版本快照</h2><ul>{versions}</ul></body></html>"""


def render_index(events):
    feed = cfg("settings.json")["feed"]
    rows = "".join(
        f"<tr><td><a href='event/{esc(e['uid'])}.html'>{esc(e['title'])}</a></td><td>{esc(e['kind'])}</td><td>{esc(e['updated_at'])}</td><td>{len(e.get('facts', []))}</td></tr>"
        for e in sorted(events, key=lambda x: x.get("updated_at", ""), reverse=True)[:80])
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>{esc(feed['title'])}</title><style>
body{{background:#16181d;color:#e6e8ee;font-family:system-ui,"Microsoft YaHei",sans-serif;max-width:900px;margin:0 auto;padding:24px;line-height:1.7}}
a{{color:#7ab7ff}} h1{{font-size:22px}} table{{border-collapse:collapse;width:100%;margin-top:16px}} td,th{{border:1px solid #3a3f4b;padding:7px;text-align:left}}
code{{background:#1e2128;padding:3px 7px;border-radius:5px}} .note{{color:#9aa2b1;font-size:13px}}
</style></head><body><h1>{esc(feed['title'])}</h1><p>{esc(feed['description'])}</p>
<p>主 Feed：<a href="{esc(feed['main_file'])}">{esc(feed['main_file'])}</a> · 更新流：<a href="{esc(feed['updates_file'])}">{esc(feed['updates_file'])}</a></p>
<p class="note">订阅地址：<code>{esc(feed['base_url'])}{esc(feed['main_file'])}</code> / <code>{esc(feed['base_url'])}{esc(feed['updates_file'])}</code></p>
<table><tr><th>事件</th><th>类型</th><th>更新时间</th><th>节点数</th></tr>{rows}</table>
<p class="note">生成于 {esc(now_bj())}（北京时间 UTC+8）</p></body></html>"""


# 出口
if __name__ == "__main__":
    print("render module ready")
