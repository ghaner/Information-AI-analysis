# -*- coding: utf-8 -*-
"""检查四类信息源的 HTML 结构，输出可写的解析线索。"""
# 参数配置区
from pathlib import Path
import json
import re

RAW = Path(__file__).resolve().parent / "raw"
LIMIT = 1400


# 入口
def main():
    inspect_baidu()
    inspect_cls()
    inspect_xuangutong()
    inspect_buzzing()


# 代码
def show(tag, text):
    print(f"\n===== {tag} =====")
    print(text[:LIMIT])


def inspect_baidu():
    text = (RAW / "baidu_realtime.html").read_text(encoding="utf-8")
    m = re.search(r'<!--s-data:(.*?)-->', text, re.S)
    if not m:
        show("baidu:s-data", "NOT FOUND")
        return
    data = json.loads(m.group(1))
    cards = data.get("data", {}).get("cards", [])
    show("baidu:cards", str([(c.get("component"), len(c.get("content", []))) for c in cards]))
    if cards:
        show("baidu:first item", json.dumps(cards[0]["content"][0], ensure_ascii=False)[:LIMIT])


def inspect_cls():
    text = (RAW / "cls_1151.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', text, re.S)
    if not m:
        show("cls:NEXT_DATA", "NOT FOUND")
        return
    data = json.loads(m.group(1))
    props = data.get("props", {}).get("pageProps", {})
    payload = props.get("data")
    show("cls:data type/keys", f"{type(payload).__name__}: {list(payload.keys()) if isinstance(payload, dict) else str(payload)[:400]}")
    if isinstance(payload, dict):
        for key, value in payload.items():
            show(f"cls:data[{key}]", json.dumps(value, ensure_ascii=False)[:LIMIT] if isinstance(value, (list, dict)) else str(value)[:LIMIT])
    initial = props.get("initialState")
    show("cls:initialState keys", str(list(initial.keys()))[:LIMIT] if isinstance(initial, dict) else str(initial)[:LIMIT])


def inspect_xuangutong():
    text = (RAW / "xuangutong_jingxuan.html").read_text(encoding="utf-8")
    for pat in (r'<div[^>]+class="[^"]*(?:article|news|item|list)[^"]*"[^>]*>', r'href="(/jingxuan/[^"]+)"'):
        ms = list(re.finditer(pat, text, re.I))
        show(f"xuangutong:pattern {pat}", f"count={len(ms)} first={ms[0].group(0) if ms else 'NONE'}")
    pos = text.find("/jingxuan/")
    show("xuangutong:around link", text[max(0, pos - 500):pos + 700] if pos >= 0 else "NOT FOUND")


def inspect_buzzing():
    text = (RAW / "buzzing_nature.html").read_text(encoding="utf-8")
    m = re.search(r'<article\b[^>]*>.*?</article>', text, re.S)
    show("buzzing:first article", m.group(0) if m else "NOT FOUND")


# 出口
if __name__ == "__main__":
    main()
