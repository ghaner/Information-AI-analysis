# -*- coding: utf-8 -*-
"""事件聚类：一个事件一个 uid、一条时间轴、可迭代版本快照。"""
# 参数配置区
from datetime import datetime, timedelta
import re
import analyze
from common import cfg, jaccard, ngrams3, now_bj, path, read_json, short_hash, write_json, to_bj

# 参考方法论：动作对立表用于阻断"收购/被收购""加息/降息"等错误合并
ACTION_OPPOSITES = {
    "收购": ("被收购", "出售", "剥离"), "增持": ("减持",), "回购": ("减持",),
    "涨价": ("降价",), "获批": ("驳回", "否决"), "确认": ("否认", "辟谣"),
    "复产": ("停产",), "开工": ("停工",), "合作": ("诉讼", "起诉"),
    "中标": ("流标",), "加息": ("降息",), "制裁": ("豁免", "解除"),
    "量产": ("停产",), "上涨": ("下跌", "暴跌"),
}
ACTION_WORDS = tuple(sorted(set(ACTION_OPPOSITES) | {v for values in ACTION_OPPOSITES.values() for v in values} | {
    "并购", "分红", "上市", "退市", "定增", "签约", "投资", "扩产", "停业", "处罚",
    "立案", "判决", "发布", "推出", "交付", "裁员", "辞职", "任命", "管制", "关税",
    "降准", "降息", "出台", "印发", "突破", "发现", "发表",
}, key=len, reverse=True))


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
def detect_actions(text):
    return {word for word in ACTION_WORDS if word in (text or "")}


def actions_compatible(left, right):
    if not left or not right:
        return True
    return not any(y in ACTION_OPPOSITES.get(x, ()) or x in ACTION_OPPOSITES.get(y, ()) for x in left for y in right)


def extract_numbers(text):
    values = re.findall(r'\d+(?:\.\d+)?(?:%|亿|万|美元|元|人|岁)?', text or "")
    return {v for v in values if not re.fullmatch(r'20\d{2}|19\d{2}', v)}


def containment(left, right):
    a, b = ngrams3(left), ngrams3(right)
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def match_event(article, kind, analysis, events, settings, keyword_index):
    keywords = extra_keywords(article, analysis)
    related = set()
    for keyword in keywords:
        related |= keyword_index.get(keyword, set())
    candidates = [e for e in events if e["uid"] in related and e.get("kind") == kind and e.get("status") == "open" and within_window(article, e, settings)]
    article_text = article.get("title", "") + " " + article.get("body", "")[:600]
    article_actions = detect_actions(article_text)
    article_numbers = extract_numbers(article_text)
    threshold = settings["event_title_jaccard"]
    best, best_score = None, 0.0
    for event in candidates:
        event_text = event["title"] + " " + " ".join(a.get("title", "") for a in event.get("articles", [])[:5])
        event_actions = set(event.get("actions", [])) or detect_actions(event_text)
        event_numbers = set(event.get("numbers", [])) or extract_numbers(event_text)
        if not actions_compatible(article_actions, event_actions):
            continue
        shared = len(set(event.get("keywords", [])) & set(keywords))
        title_sim = jaccard(article["title"], event["title"])
        cover = containment(article["title"], event["title"])
        number_hit = bool(article_numbers & event_numbers)
        if shared >= 2:
            accepted = title_sim >= threshold or cover >= 0.5 or number_hit
        elif shared == 1:
            accepted = title_sim >= threshold or cover >= 0.55 or (number_hit and title_sim >= 0.1)
        else:
            accepted = title_sim >= 0.78 or cover >= 0.85 or (number_hit and title_sim >= threshold)
        if not accepted:
            continue
        score = max(title_sim, cover, min(1.0, shared / 2))
        if score > best_score:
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
        "actions": sorted(detect_actions(article.get("title", "") + " " + article.get("body", "")[:600])),
        "numbers": sorted(extract_numbers(article.get("title", "") + " " + article.get("body", "")[:600])),
        "articles": [],
        "facts": [],
        "analysis": {},
        "versions": [],
    }


def add_to_event(event, article, analysis):
    if article["id"] not in [a["id"] for a in event["articles"]]:
        event["articles"].append({"id": article["id"], "title": article["title"], "link": article["link"], "source": article["source_name"], "published_at": article["published_at"]})
        text = article.get("title", "") + " " + article.get("body", "")[:600]
        event.setdefault("actions", [])
        event.setdefault("numbers", [])
        event["actions"] = sorted(set(event["actions"]) | detect_actions(text))
        event["numbers"] = sorted(set(event["numbers"]) | extract_numbers(text))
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
