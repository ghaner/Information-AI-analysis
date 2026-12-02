# -*- coding: utf-8 -*-
"""LLM 精修批次生成器：把逐条人工研判的紧凑记录展开为完整 schema JSON。"""
# 参数配置区
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from common import read_json  # noqa: E402

PENDING = ROOT / "build" / "pending"
OUT = ROOT / "build" / "analysis"
DATA_FILES = [ROOT / "test" / "llm_batch_data_1.py",
              ROOT / "test" / "llm_batch_data_2.py",
              ROOT / "test" / "llm_batch_data_3.py"]
UNVERIFIED = "未证实"


# 代码
def split_ashare(raw):
    raw = (raw or "").strip()
    if not raw or raw == "-":
        return {"applicable": False, "reason": "条目未提供可核查的业务敞口、产业链订单或政策约束传导路径，与A股无直接关联。",
                "sectors": [], "stocks": [], "price_effect": "", "market_note": "不列标的；相关影响均为推测，未证实。"}
    parts = raw.split(";")
    sectors = [x.strip() for x in parts[0].split(",") if x.strip()] if parts else []
    stocks = [x.strip() for x in parts[1].split(",") if x.strip()] if len(parts) > 1 else []
    reason = parts[2].strip() if len(parts) > 2 else "条目原文出现相关产业或公司信息，构成可核查的关联线索。"
    effect = parts[3].strip() if len(parts) > 3 else "原文未给出价格或成交数据，市场影响未证实。"
    note = parts[4].strip() if len(parts) > 4 else "仅为信息关联，不构成投资建议。"
    return {"applicable": True, "reason": reason, "sectors": sectors, "stocks": stocks,
            "price_effect": effect, "market_note": note}


def news_obj(art, rec):
    _id, kind, what, whyhow, comment, interpret, impact, ashare, forecast, keywords = rec
    title = art.get("title", "")
    link = art.get("link", "")
    orig = art.get("original_link", "")
    pub = art.get("published_at", "")
    keywords_list = [k.strip() for k in keywords.split(",") if k.strip()]
    return {
        "five_w_one_h": {
            "who": [UNVERIFIED if "未证实" in what else "条目原文未逐一点名主体，主体身份未证实"],
            "what": what or title,
            "when": pub,
            "where": ["条目原文未标注地点" if "未证实" in what else (art.get("source_name", "") or UNVERIFIED)],
            "why": [whyhow or UNVERIFIED],
            "how": ["具体过程原文未展开，" + UNVERIFIED]
        },
        "stakeholder_voices": [{"text": "原文未载相关方直接引语；如有表态仅按标题转述，归属与上下文" + UNVERIFIED, "source": orig or link}],
        "social_commentary": [{"text": comment or "原文未提供社交媒体或公众反应，舆论影响" + UNVERIFIED, "source": link}],
        "professional_interpretation": [{"text": interpret or "原文为短讯摘要，仅能判断信息面变化，因果与量级" + UNVERIFIED, "source": orig or link}],
        "related_research": [{"text": "原文未列研究文献或第三方数据，学术关联" + UNVERIFIED, "source": ""}],
        "impact": {
            "direct": what or title,
            "indirect": impact or "后续影响需观察，原文未给出量化结论。",
            "scope": ["信息传播层面", "相关行业预期层面"],
            "a_share": split_ashare(ashare)
        },
        "source_analysis": {
            "first_source": art.get("source_name", ""),
            "source_type": "news" if art.get("kind_hint", "news") == "news" else "research",
            "original_links": [orig] if orig else [],
            "cross_checks": [],
            "reliability": "tier" + str(art.get("tier", "")),
            "note": "仅使用条目原文出现的链接；未做外部核验。"
        },
        "forecast": forecast or "待跟踪；原文信息不足以形成方向性判断。",
        "event_anchor": {"subject": title[:40], "keywords": keywords_list, "start_hint": pub},
        "delta": [{"kind": "claim", "text": what or title, "happened_at": pub, "reported_at": pub, "source": link}],
        "analysis_engine": "workbuddy",
        "kind": "news",
        "article_id": _id,
        "disclaimer": "本分析为信息整理与观点归纳，不构成投资建议。"
    }


def research_obj(art, rec):
    _id, kind, topic, finding, method, significance, keywords = rec
    link = art.get("link", "")
    orig = art.get("original_link", "")
    pub = art.get("published_at", "")
    kw = [k.strip() for k in keywords.split(",") if k.strip()]
    results = finding or ("条目仅给出题名，具体结果" + UNVERIFIED)
    return {
        "background": "条目报道主题为" + topic + "；原文为媒体摘要，完整研究背景" + UNVERIFIED + "。",
        "literature_review": "原文未给出参考文献与既有结论对照，文献综述" + UNVERIFIED + "。",
        "research_question": "围绕" + topic + "，原文所述问题可概括为：该现象或机制是否如报道所述存在并可被验证？",
        "objectives": "描述或检验" + topic + "相关发现；具体研究目标" + UNVERIFIED + "。",
        "contents": [topic, results],
        "subjects": "原文未披露样本量、物种/人群或材料细节，" + UNVERIFIED + "。",
        "methods": method if method and method != "-" else "原文未披露实验设计或数据来源，方法细节" + UNVERIFIED + "。",
        "key_points": [results],
        "difficulties": "原文未讨论混杂因素、统计局限与可重复性，" + UNVERIFIED + "。",
        "innovations": "报道强调的新信息为" + results + "；是否属首次发现" + UNVERIFIED + "。",
        "results": [results],
        "conclusions": "据条目原文，研究提示" + results + "；因果解释强度受摘要信息限制，" + UNVERIFIED + "。",
        "progress": "条目发布时点（北京时间 UTC+8：" + pub + "）对应结果已被媒体报道，同行评议状态" + UNVERIFIED + "。",
        "expected_outputs": "原文未说明论文、数据集或后续试验计划，" + UNVERIFIED + "。",
        "significance": significance if significance and significance != "-" else "科学意义需待完整论文验证，当前仅作线索记录。",
        "event_anchor": {"subject": art.get("title", "")[:40], "keywords": kw, "start_hint": pub},
        "delta": [{"kind": "claim", "text": results, "happened_at": pub, "reported_at": pub, "source": link}],
        "analysis_engine": "workbuddy",
        "kind": "research",
        "article_id": _id,
        "source_analysis": {"first_source": art.get("source_name", ""), "source_type": "research",
                            "original_links": [orig] if orig else [], "cross_checks": [], "reliability": "tier" + str(art.get("tier", ""))},
        "disclaimer": "本分析基于条目原文摘要，不代表医学或投资建议。"
    }


# 入口
def main():
    records = {}
    for f in DATA_FILES:
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            rec = line.split("|")
            records[rec[0]] = rec
    OUT.mkdir(parents=True, exist_ok=True)
    done = 0
    for p in sorted(PENDING.glob("*.json")):
        art = read_json(p, {}).get("article", {})
        aid = art.get("id", "")
        if (OUT / (aid + ".json")).exists():
            continue
        if aid not in records:
            print("MISSING", aid)
            continue
        rec = records[aid]
        obj = news_obj(art, rec) if rec[1] == "N" else research_obj(art, rec)
        (OUT / (aid + ".json")).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        done += 1
    print("ANALYSIS_WRITTEN=", done)


# 出口
if __name__ == "__main__":
    main()
