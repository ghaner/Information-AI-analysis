# -*- coding: utf-8 -*-
"""全流程编排：采集 → 去重 → 分析 → 事件时间轴 → Feed → 站点。"""
# 参数配置区
import argparse
import json
from pathlib import Path

import analyze
import cluster
import dedupe
import fetch
import feed
import render
from common import ROOT, cfg, ensure_dirs, now_bj, path, read_json, write_json

LOG = None


# 入口
def main():
    global LOG
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["local", "ci"], default="local")
    args = parser.parse_args()
    ensure_dirs()
    LOG = {"started_at": now_bj(), "mode": args.mode, "sources": []}

    results = fetch.fetch_all()
    for item in results:
        LOG["sources"].append({"id": item["source"]["id"], "status": item["status"], "raw": item["raw_count"], "fresh": len(item["articles"])})
    incoming = [a for item in results for a in item["articles"]]
    LOG["fetched"] = len(incoming)

    kept, dups = dedupe.dedupe(incoming)
    LOG["after_dedupe"] = len(kept)
    LOG["deduped"] = len(dups)
    dedupe.append_history(kept, dups)

    analyses = {}
    for article in kept:
        result = analyze.analyze(article)
        analyses[article["id"]] = result
        write_json(path("pending_dir") / f"{article['id']}.json", {"article": article, "analysis": result})
    LOG["analysis_engines"] = {engine: sum(1 for a in analyses.values() if a.get("analysis_engine") == engine) for engine in {a.get("analysis_engine") for a in analyses.values()}}

    events, touched = cluster.build_events(kept, analyses)
    render.render_all(events, touched)
    feed_stats = feed.build_feed(events, touched)
    LOG.update({"events": len(events), "touched": len(touched), "feed": feed_stats, "finished_at": now_bj()})
    write_json(path("data_dir") / "last_run.json", LOG)
    print(json.dumps(LOG, ensure_ascii=False, indent=2))


# 代码
if __name__ == "__main__":
    main()
