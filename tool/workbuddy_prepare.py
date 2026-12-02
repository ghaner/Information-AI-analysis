# -*- coding: utf-8 -*-
"""WorkBuddy LLM 桥接·准备：列出尚未精修的条目与 schema。"""
# 参数配置区
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from common import path, read_json  # noqa: E402

NEWS_SCHEMA = "five_w_one_h, stakeholder_voices, social_commentary, professional_interpretation, related_research, impact(含a_share), source_analysis, forecast, event_anchor, delta"
RESEARCH_SCHEMA = "background, literature_review, research_question, objectives, contents, subjects, methods, key_points, difficulties, innovations, results, conclusions, progress, expected_outputs, significance, event_anchor, delta"


# 入口
def main():
    pending = sorted(path("pending_dir").glob("*.json"))
    analysis_dir = path("analysis_dir")
    todo = [p for p in pending if not (analysis_dir / p.name).exists()]
    lines = ["# WorkBuddy LLM 精修任务包", "", f"待分析条目：{len(todo)}", "",
             "对每条 JSON：先判断新闻/科研，再输出单个 JSON 对象到 build/analysis/<文件名>。",
             f"- 新闻字段：{NEWS_SCHEMA}", f"- 科研字段：{RESEARCH_SCHEMA}",
             "", "纪律：引用只能来自条目原文，未查证写「未证实」，A 股无关联不硬凑，时间一律北京时间 UTC+8。", ""]
    for item in todo:
        data = read_json(item, {})
        article = data.get("article", {})
        lines.append(f"- `{item}` | {article.get('title', '')[:80]} | {article.get('link', '')}")
    (path("data_dir") / "workbuddy_prompt.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"PENDING={len(todo)} PROMPT={path('data_dir') / 'workbuddy_prompt.md'}")


# 代码
if __name__ == "__main__":
    main()
