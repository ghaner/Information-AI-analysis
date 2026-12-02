# -*- coding: utf-8 -*-
"""RSS 2.0 Feed：main 每事件一条稳定 guid，updates 只推新增事实。"""
# 参数配置区
from datetime import datetime, timedelta
from email.utils import format_datetime
from xml.sax.saxutils import escape

from common import BJ, cfg, now_bj, path, rfc822, to_bj
from render import render_event


# 入口
def build_feed(events, touched=None):
    feed = cfg("settings.json")["feed"]
    site = path("site_dir")
    site.mkdir(parents=True, exist_ok=True)
    main_items = [main_item(e) for e in sorted(events, key=lambda x: x.get("updated_at", ""), reverse=True)[:feed["max_items"]]]
    update_items = collect_updates(events, feed)
    (site / feed["main_file"]).write_text(channel(feed, feed["main_file"], feed["title"], main_items), encoding="utf-8")
    (site / feed["updates_file"]).write_text(channel(feed, feed["updates_file"], feed["title"] + " · 增量更新", update_items), encoding="utf-8")
    return {"main_items": len(main_items), "update_items": len(update_items)}


# 代码
def cdata(text):
    return "<![CDATA[" + str(text).replace("]]>", "]]]]><![CDATA[>") + "]]>"


def channel(feed, filename, title, items):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>{escape(title)}</title><link>{escape(feed['base_url'])}</link>
<description>{escape(feed['description'])}</description>
<language>zh-CN</language><ttl>60</ttl>
<atom:self href="{escape(feed['base_url'] + filename)}"/>
<lastBuildDate>{rfc822(now_bj())}</lastBuildDate>
{''.join(items)}
</channel></rss>"""


def main_item(event):
    anchor = event.get("analysis", {}).get("event_anchor", {})
    category = "科研" if event.get("kind") == "research" else "新闻"
    return f"""<item>
<title>{escape(event['title'])}</title>
<link>{escape(feed_link(event))}</link>
<guid isPermaLink="false">evt:{escape(event['uid'])}</guid>
<pubDate>{rfc822(event.get('created_at'))}</pubDate>
<atom:updated>{rfc822(event.get('updated_at'))}</atom:updated>
<category>{category}</category>
{description(event)}
</item>"""


def feed_link(event):
    feed = cfg("settings.json")["feed"]
    return feed["base_url"] + "event/" + event["uid"] + ".html"


def description(event):
    return f"<description>{cdata(render_event(event))}</description>"


def collect_updates(events, feed):
    cutoff = datetime.now(BJ) - timedelta(hours=feed["updates_lookback_hours"])
    items = []
    for event in events:
        for fact in event.get("facts", []):
            try:
                if datetime.fromisoformat(fact["first_seen"]) < cutoff:
                    continue
            except (KeyError, ValueError):
                continue
            items.append({
                "title": f"【更新】{event['title'][:60]} · {fact['kind']}",
                "link": feed_link(event),
                "guid": f"upd:{event['uid']}:{fact['id']}",
                "pubDate": rfc822(fact["happened_at"]),
                "text": fact["text"],
                "source": fact["source"],
            })
    items.sort(key=lambda x: x["pubDate"], reverse=True)
    return [f"""<item>
<title>{escape(i['title'])}</title><link>{escape(i['link'])}</link>
<guid isPermaLink="false">{escape(i['guid'])}</guid><pubDate>{i['pubDate']}</pubDate>
<description>{cdata(f"<p>{escape(i['text'])}</p><p>节点时间：{escape(i['pubDate'])}（北京时间）</p><p><a href='{escape(i['source'])}'>原始来源</a></p>")}</description>
</item>""" for i in items[:feed["max_items"]]]


# 出口
if __name__ == "__main__":
    print("feed module ready")
