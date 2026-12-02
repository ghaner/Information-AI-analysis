# -*- coding: utf-8 -*-
"""WorkBuddy LLM 桥接·合并：把精修结果并入事件时间轴与 Feed。"""
# 参数配置区
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import feed  # noqa: E402
import render  # noqa: E402
from common import now_bj, path, read_json, short_hash, to_bj, write_json  # noqa: E402


# 入口
def main():
    store = path("data_dir") / "events.json"
    data = read_json(store, {"events": []})
    analyses = {p.stem: read_json(p, {}) for p in path("analysis_dir").glob("*.json")}
    touched = []
    for event in data["events"]:
        article_ids = {a["id"] for a in event.get("articles", [])}
        matched = [value for key, value in analyses.items() if key in article_ids]
        if not matched:
            continue
        best = max(matched, key=lambda x: 1 if x.get("analysis_engine") == "workbuddy" else 0)
        event["analysis"] = best
        event["status"] = "refined"
        for fact in best.get("delta", []):
            text = fact.get("text") or ""
            fid = short_hash(event["uid"] + text)
            if any(f["id"] == fid for f in event["facts"]):
                continue
            event["facts"].append({
                "id": fid, "kind": fact.get("kind", "claim"), "text": text[:300],
                "happened_at": to_bj(fact.get("happened_at")), "reported_at": to_bj(fact.get("reported_at")),
                "source": fact.get("source", ""), "first_seen": now_bj(),
            })
        event["facts"].sort(key=lambda f: (f["happened_at"], f["id"]))
        event["versions"].append({"at": now_bj(), "articles": len(event["articles"]), "facts": len(event["facts"]), "engine": "workbuddy"})
        event["updated_at"] = now_bj()
        touched.append(event["uid"])
    write_json(store, data)
    render.render_all(data["events"], touched)
    stats = feed.build_feed(data["events"], touched)
    write_json(path("data_dir") / "last_workbuddy.json", {"at": now_bj(), "matched": len(touched), "feed": stats})
    print(f"REFINED={len(touched)} FEED={stats}")


# 代码
if __name__ == "__main__":
    main()
