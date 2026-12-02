# -*- coding: utf-8 -*-
"""事件聚类：一个事件一个 uid、一条时间轴、可迭代版本快照。"""
# 参数配置区
from datetime import datetime, timedelta
import analyze
from common import cfg, jaccard, now_bj, path, read_json, short_hash, write_json, to_bj


# 入口
def build_events(articles, analyses):
    settings = cfg("settings.json")["dedupe"]
    store = path("data_dir") / "events.json"
    events = read_json(store, {"events": []})["events"]
    keyword_index = {}
    for event in events:
        for keyword in event.get("keywords", []):
            keyword_index.setdefault(keyword, set()).add(event["uid"])
    touched = []
    for article in articles:
        analysis = analyses.get(article["id"], {})
        kind = analysis.get("kind", article.get("kind_hint", "news"))
        event = match_event(article, kind, analysis, events, settings, keyword_index)
        if event is None:
            event = new_event(article, kind, analysis)
            events.append(event)
        for keyword in event.get("keywords", []):
            keyword_index.setdefault(keyword, set()).add(event["uid"])
        add_to_event(event, article, analysis)
        if event["uid"] not in touched:
            touched.append(event["uid"])
    for event in events:
        if event["uid"] in touched:
            snapshot(event)
    write_json(store, {"events": events, "updated_at": now_bj()})
    return events, touched


# 代码
def match_event(article, kind, analysis, events, settings, keyword_index):
    keywords = extra_keywords(article, analysis)
    related = set()
    for keyword in keywords:
        related |= keyword_index.get(keyword, set())
    candidates = [e for e in events if e["uid"] in related and e.get("kind") == kind and e.get("status") == "open" and within_window(article, e, settings)]
    best, best_score = None, 0.0
    for event in candidates:
        shared = len(set(event.get("keywords", [])) & set(keywords))
        score = max(jaccard(article["title"], event["title"]), min(1.0, shared / 2))
        if score >= settings["event_title_jaccard"] and score > best_score:
            best, best_score = event, score
    return best


def within_window(article, event, settings):
    try:
        last = datetime.fromisoformat(event["updated_at"])
        current = datetime.fromisoformat(article["published_at"])
        return -timedelta(hours=12) <= current - last <= timedelta(hours=settings["event_window_hours"])
    except (KeyError, ValueError):
        return True


def extra_keywords(article, analysis=None):
    analysis = analysis or {}
    anchor = analysis.get("event_anchor", {})
    keywords = [str(k) for k in anchor.get("keywords", []) if k]
    keywords += analyze.extract_entities(article.get("title", "") + " " + article.get("body", ""))
    return list(dict.fromkeys(keywords))


def new_event(article, kind, analysis):
    anchor = analysis.get("event_anchor", {})
    keywords = [str(k) for k in anchor.get("keywords", []) if k][:8]
    return {
        "uid": "E-" + short_hash(article["url"]),
        "title": article["title"][:100],
        "kind": kind,
        "status": "open",
        "created_at": article["published_at"],
        "updated_at": now_bj(),
        "keywords": keywords,
        "articles": [],
        "facts": [],
        "analysis": {},
        "versions": [],
    }


def add_to_event(event, article, analysis):
    if article["id"] not in [a["id"] for a in event["articles"]]:
        event["articles"].append({"id": article["id"], "title": article["title"], "link": article["link"], "source": article["source_name"], "published_at": article["published_at"]})
    if not event.get("analysis"):
        event["analysis"] = analysis
    elif analysis.get("analysis_engine") == "openai_compatible" or event["analysis"].get("analysis_engine") == "rule":
        event["analysis"] = analysis
    for fact in analysis.get("delta", []):
        text = fact.get("text") or article["title"]
        fid = short_hash(event["uid"] + text)
        if any(f["id"] == fid for f in event["facts"]):
            continue
        event["facts"].append({
            "id": fid,
            "kind": fact.get("kind", "claim"),
            "text": text[:300],
            "happened_at": to_bj(fact.get("happened_at") or article["published_at"]),
            "reported_at": to_bj(fact.get("reported_at") or article["published_at"]),
            "source": fact.get("source") or article["link"],
            "first_seen": now_bj(),
        })
    event["updated_at"] = now_bj()


def snapshot(event):
    event["facts"].sort(key=lambda f: (f["happened_at"], f["id"]))
    event["versions"].append({"at": now_bj(), "articles": len(event["articles"]), "facts": len(event["facts"])})
    event["versions"] = event["versions"][-20:]


# 出口
if __name__ == "__main__":
    print("cluster module ready")
