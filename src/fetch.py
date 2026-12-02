# -*- coding: utf-8 -*-
"""信息源采集：按水位增量抓取，四类站点适配器归一为 article。"""
# 参数配置区
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
import json
import re
import urllib.error
import urllib.request

from common import ROOT, BJ, cfg, canonical_url, clean_text, now_bj, path, read_json, short_hash, to_bj, write_json


# 入口
def fetch_all():
    settings = cfg("settings.json")["fetch"]
    sources = [s for s in cfg("sources.json")["sources"] if s.get("enabled", True)]
    watermarks = read_json(path("data_dir") / "watermarks.json", {})
    results = []
    with ThreadPoolExecutor(max_workers=settings["max_workers"]) as pool:
        futures = {pool.submit(fetch_source, s, settings): s for s in sources}
        for future in as_completed(futures):
            source = futures[future]
            try:
                articles, status = future.result()
                watermark = watermarks.get(source["id"])
                fresh = [a for a in articles if is_fresh(a, watermark, settings)]
                results.append({"source": source, "articles": fresh, "status": status, "raw_count": len(articles)})
            except Exception as exc:
                results.append({"source": source, "articles": [], "status": f"FAIL:{type(exc).__name__}:{exc}", "raw_count": 0})
    for item in results:
        if item["status"].startswith("FAIL"):
            retry_settings = dict(settings, timeout_seconds=settings["timeout_seconds"] * 2)
            try:
                articles, status = fetch_source(item["source"], retry_settings)
                watermark = watermarks.get(item["source"]["id"])
                item.update({"articles": [a for a in articles if is_fresh(a, watermark, settings)], "status": status + "(retry)", "raw_count": len(articles)})
            except Exception as exc:
                item["status"] += f";RETRY_FAIL:{type(exc).__name__}"
    save_watermarks(results, watermarks)
    return results


# 代码
def fetch_source(source, settings):
    if source.get("type") == "xuangutong" and source.get("endpoint"):
        return fetch_xuangutong_api(source, settings)
    request = urllib.request.Request(source["url"], headers={
        "User-Agent": settings["user_agent"],
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    })
    with urllib.request.urlopen(request, timeout=settings["timeout_seconds"]) as response:
        content = response.read().decode("utf-8", errors="replace")
    parsers = {"baidu": parse_baidu, "buzzing": parse_buzzing, "cls": parse_cls, "xuangutong": parse_xuangutong}
    parser = parsers.get(source["type"])
    if not parser:
        return [], "NO_PARSER"
    rows = parser(content, source)
    articles = [normalize(row, source) for row in rows]
    return articles, "OK"


def fetch_xuangutong_api(source, settings):
    """选股通 JSON API 优先；失败时回退旧 HTML 解析并标注降级。"""
    api = settings["xgt_api"]
    path_name = api["endpoints"].get(source.get("endpoint"), api["endpoints"]["latest"])
    headers = {"User-Agent": settings["user_agent"], "Accept-Language": "zh-CN,zh;q=0.9"}
    headers.update(api.get("headers", {}))
    request = urllib.request.Request(api["base_url"].rstrip("/") + path_name, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=settings["timeout_seconds"]) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
        rows = parse_xuangutong_api(payload, source)
        return [normalize(row, source) for row in rows], "OK(API)"
    except (urllib.error.URLError, ValueError, json.JSONDecodeError):
        request = urllib.request.Request(source["url"], headers={
            "User-Agent": settings["user_agent"],
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })
        with urllib.request.urlopen(request, timeout=settings["timeout_seconds"]) as response:
            content = response.read().decode("utf-8", "replace")
        rows = parse_xuangutong(content, source)
        return [normalize(row, source) for row in rows], "OK(HTML_FALLBACK)"


def is_fresh(article, watermark, settings):
    """水位线过滤：有可信时间则按时间窗过滤；无时间（榜单类）交给去重层拦截。"""
    if article.get("pub_conf", 0) < 0.5:
        return True
    hours = settings["watermark_fallback_hours"] if watermark else settings["lookback_hours_first_run"]
    since = datetime.fromisoformat(to_bj(watermark)) - timedelta(hours=hours) if watermark else datetime.now(BJ) - timedelta(hours=hours)
    try:
        return datetime.fromisoformat(article["published_at"]) >= since
    except (KeyError, ValueError):
        return True


def save_watermarks(results, watermarks):
    for item in results:
        times = [a["published_at"] for a in item["articles"] if a.get("pub_conf", 0) >= 0.5]
        if times:
            watermarks[item["source"]["id"]] = max(times)
    write_json(path("data_dir") / "watermarks.json", watermarks)


def normalize(row, source):
    link = row.get("link") or source["url"]
    canonical = canonical_url(link) or canonical_url(source["url"]) + "#" + short_hash(row.get("title", ""))
    return {
        "id": short_hash(canonical),
        "source_id": source["id"],
        "source_name": source["name"],
        "tier": source.get("tier", 3),
        "kind_hint": source.get("kind_hint", "news"),
        "degraded": bool(source.get("degraded", False)),
        "url": canonical,
        "link": link,
        "original_link": row.get("original_link", ""),
        "title": clean_text(row.get("title", "")),
        "body": clean_text(row.get("body", "")),
        "image": row.get("image", ""),
        "stocks": row.get("stocks", []),
        "plates": row.get("plates", []),
        "published_at": to_bj(row.get("published_at")),
        "pub_conf": row.get("pub_conf", 0.7),
        "first_seen_at": now_bj(),
        "hot_score": row.get("hot_score", ""),
    }


def parse_baidu(content, source):
    match = re.search(r'<!--s-data:(.*?)-->', content, re.S)
    if not match:
        return []
    cards = json.loads(match.group(1)).get("data", {}).get("cards", [])
    rows = []
    for card in cards:
        for item in card.get("content", []):
            title = item.get("word") or item.get("query") or ""
            if not title:
                continue
            rows.append({
                "title": title,
                "body": item.get("desc", ""),
                "link": item.get("rawUrl") or item.get("url") or source["url"],
                "image": item.get("img", ""),
                "published_at": None,
                "pub_conf": 0.3,
                "hot_score": item.get("hotScore", ""),
            })
    return rows


def parse_buzzing(content, source):
    rows = []
    for block in re.findall(r'<article\b[^>]*>.*?</article>', content, re.S):
        title_match = re.search(r'class="[^"]*p-name[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not title_match:
            continue
        original_link = title_match.group(1)
        time_match = re.search(r'<time[^>]*datetime="([^"]+)"', block, re.S)
        image_match = re.search(r'class="u-photo"[^>]*src="([^"]+)"', block, re.S)
        permalink_match = re.search(r'<footer><a href="([^"]+)"', block, re.S)
        summary_match = re.search(r'class="[^"]*p-summary[^"]*">(.*?)</div>\s*</div>', block, re.S)
        rows.append({
            "title": clean_text(title_match.group(2)),
            "body": clean_text(summary_match.group(1)) if summary_match else "",
            "link": permalink_match.group(1) if permalink_match else original_link,
            "original_link": original_link,
            "image": image_match.group(1) if image_match else "",
            "published_at": time_match.group(1) if time_match else None,
            "pub_conf": 0.9 if time_match else 0.3,
        })
    return rows


def parse_cls(content, source):
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', content, re.S)
    if not match:
        return []
    data = json.loads(match.group(1)).get("props", {}).get("pageProps", {}).get("data", {})
    rows = []
    for item in data.get("articles", []):
        article_id = item.get("article_id")
        if not article_id:
            continue
        rows.append({
            "title": item.get("article_title", ""),
            "body": item.get("article_brief", ""),
            "link": f"https://www.cls.cn/detail/{article_id}",
            "image": item.get("article_img", ""),
            "published_at": item.get("article_time"),
            "pub_conf": 0.95,
        })
    return rows


def parse_xuangutong_api(payload, source):
    """把选股通 API 条目归一为统一 article 行。"""
    data = payload if isinstance(payload, list) else (payload.get("data") or [])
    rows = []
    for item in data:
        if not isinstance(item, dict):
            continue
        item_id = item.get("Id") or item.get("id")
        title = clean_text(item.get("Title") or item.get("title"))
        if not item_id or not title:
            continue
        stocks = [s.get("Name") for s in (item.get("Stocks") or []) if isinstance(s, dict) and s.get("Name")]
        plates = [b.get("Name") for b in (item.get("BkjInfoArr") or []) if isinstance(b, dict) and b.get("Name")]
        image = clean_text(item.get("Image") or "")
        rows.append({
            "title": title,
            "body": clean_text(item.get("Summary") or ""),
            "link": "https://xuangutong.com.cn/article/" + str(item_id),
            "original_link": "https://xuangutong.com.cn/article/" + str(item_id),
            "image": image,
            "published_at": item.get("CreatedAt"),
            "pub_conf": 0.95,
            "stocks": stocks,
            "plates": plates,
        })
    return rows


def parse_xuangutong(content, source):
    rows = []
    patterns = [r'<li class="article_[^"]*".*?</li>', r'<div class="opportunity_[^"]*".*?</div></div></div>']
    for pattern in patterns:
        for block in re.findall(pattern, content, re.S):
            link_match = re.search(r'<a href="(/article/\d+)"[^>]*>(.*?)</a>', block, re.S)
            time_match = re.search(r'<time[^>]*>(.*?)</time>', block, re.S)
            if not link_match:
                continue
            rows.append({
                "title": clean_text(link_match.group(2)),
                "body": "仅标题（源站匿名可读内容有限）",
                "link": "https://xuangutong.com.cn" + link_match.group(1),
                "published_at": clean_text(time_match.group(1)) if time_match else None,
                "pub_conf": 0.5 if time_match else 0.3,
            })
    return rows


# 出口
if __name__ == "__main__":
    for result in fetch_all():
        print(result["source"]["id"], result["status"], result["raw_count"], "->", len(result["articles"]))
