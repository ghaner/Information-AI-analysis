# -*- coding: utf-8 -*-
"""三层去重：L1 URL 归一、L2 标题/正文指纹、L3 语义近似；含跨轮次历史比对。"""
# 参数配置区
from datetime import datetime
from common import cfg, hamming, jaccard, path, read_jsonl, semantic_similarity, simhash64, write_jsonl


# 入口
def dedupe(incoming):
    settings = cfg("settings.json")["dedupe"]
    history = read_jsonl(path("data_dir") / "articles.jsonl")
    history_index = build_index(history)
    kept, dups = [], []
    for article in incoming:
        reason, anchor = check_layers(article, history_index, kept, settings)
        if reason:
            dups.append({"id": article["id"], "title": article["title"], "dup_of": anchor["id"] if anchor else "", "reason": reason})
        else:
            body = article.get("body", "")
            article["simhash"] = simhash64(body) if len(body) >= 30 else None
            kept.append(article)
            add_index(history_index, article)
    return kept, dups


# 代码
def build_index(history):
    index = {"urls": set(), "titles": [], "semantic": []}
    for article in history:
        add_index(index, article)
    return index


def add_index(index, article):
    index["urls"].add(article.get("url", ""))
    body = article.get("body", "")
    digest = article.get("simhash") if len(body) >= 30 else None
    index["titles"].append((article.get("title", ""), digest, body, article["id"]))
    index["semantic"].append((article.get("title", ""), article["id"]))


def check_layers(article, index, kept, settings):
    """返回 (拦截原因, 首发文章)；无重复返回 (None, None)。"""
    if article.get("url") in index["urls"]:
        return "L1_URL", next((a for a in kept if a["id"] == article["id"]), None)
    for title, digest, body, anchor_id in index["titles"]:
        if jaccard(article["title"], title) >= settings["title_jaccard"]:
            return "L2_TITLE", {"id": anchor_id}
        incoming_body = article.get("body", "")
        if body and digest and len(body) >= 30 and len(incoming_body) >= 30 and hamming(simhash64(incoming_body), digest) <= settings["simhash_hamming"]:
            return "L2_SIMHASH", {"id": anchor_id}
    for title, anchor_id in index["semantic"]:
        if semantic_similarity(article["title"], title) >= settings["semantic_similarity"]:
            return "L3_SEMANTIC", {"id": anchor_id}
    return None, None


def append_history(articles, dups=None):
    target = path("data_dir") / "articles.jsonl"
    existing = read_jsonl(target)
    known = {a["id"] for a in existing}
    fresh = [a for a in articles if a["id"] not in known]
    write_jsonl(target, existing + fresh)
    log = read_jsonl(path("data_dir") / "dedupe_log.jsonl")
    write_jsonl(path("data_dir") / "dedupe_log.jsonl", log + (dups or []))
    return len(fresh)


# 出口
if __name__ == "__main__":
    sample = [{
        "id": "t1", "url": "https://a.cn/1", "title": "某公司发布新品",
        "body": "某公司今日发布新一代产品，价格不变。", "published_at": "2026-12-02T08:00:00+08:00",
    }]
    print(dedupe(sample))
