# -*- coding: utf-8 -*-
"""信息源可达性探测：抓原始 HTML、记录状态码/编码/体量/结构线索。"""
# 参数配置区
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import re
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
SOURCES = [
    ("baidu_realtime", "https://top.baidu.com/board?tab=realtime"),
    ("baidu_finance", "https://top.baidu.com/board?tab=finance"),
    ("baidu_international", "https://top.baidu.com/board?tab=internation_news"),
    ("buzzing_news", "https://news.buzzing.cc/"),
    ("buzzing_finance", "https://finance.buzzing.cc/"),
    ("buzzing_sciencealert", "https://sciencealert.buzzing.cc/"),
    ("buzzing_livescience", "https://livescience.buzzing.cc/"),
    ("buzzing_nature", "https://nature.buzzing.cc/"),
    ("xuangutong_jingxuan", "https://xuangutong.com.cn/jingxuan"),
    ("xuangutong_jihui", "https://xuangutong.com.cn/jihui"),
    ("cls_1151", "https://www.cls.cn/subject/1151"),
    ("cls_1141", "https://www.cls.cn/subject/1141"),
    ("cls_1161", "https://www.cls.cn/subject/1161"),
    ("cls_1160", "https://www.cls.cn/subject/1160"),
    ("cls_1139", "https://www.cls.cn/subject/1139"),
    ("cls_1135", "https://www.cls.cn/subject/1135"),
]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (Chrome/131.0.0.0) Safari/537.36"
TIMEOUT = 25


# 入口
def main():
    RAW.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(probe, sid, url): sid for sid, url in SOURCES}
        for f in as_completed(futures):
            sid = futures[f]
            try:
                print(f[sid] if isinstance(f.result(), dict) else f.result(), flush=True)
            except Exception as exc:
                print(f"[ERROR] {sid}: {exc}", flush=True)


# 代码
def probe(sid, url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read()
            status = resp.status
            final = resp.geturl()
            ctype = resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
        final = url
        ctype = exc.headers.get("Content-Type", "")
    except Exception as exc:
        return f"[FAIL] {sid}: {type(exc).__name__}: {exc}"

    text = raw.decode("utf-8", errors="replace")
    (RAW / f"{sid}.html").write_text(text, encoding="utf-8")
    hits = {
        "has_jsonld": bool(re.search(r'application/ld\+json', text, re.I)),
        "has_next_data": "__NEXT_DATA__" in text,
        "has_api_hint": bool(re.search(r'(api/|graphql|/subject/|list\?|ajax)', text, re.I)),
        "article_tags": len(re.findall(r'<article\b', text, re.I)),
        "li_tags": len(re.findall(r'<li\b', text, re.I)),
        "itemprop": len(re.findall(r'itemprop=', text, re.I)),
    }
    title = re.search(r'<title[^>]*>(.*?)</title>', text, re.I | re.S)
    title = re.sub(r'\s+', ' ', title.group(1)).strip()[:80] if title else ""
    return f"[OK] {sid}: status={status} bytes={len(raw)} final={final[:90]} ctype={ctype[:40]} title={title!r} hints={hits}"


# 出口
if __name__ == "__main__":
    main()
