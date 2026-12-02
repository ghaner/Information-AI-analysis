# -*- coding: utf-8 -*-
"""新闻/科研分流分析：规则引擎兜底 + OpenAI 兼容 API 可切换深度分析。"""
# 参数配置区
import json
import os
import re
import urllib.error
import urllib.request

from common import CONFIG, cfg, clean_text, read_json, to_bj

RESEARCH_HINTS = ("研究", "论文", "科学家", "期刊", "实验", "发现", "Nature", "Science", "实验室", "团队", "观测")
A_SHARE_HINTS = ("A股", "沪指", "创业板", "科创板", "板块", "上市公司", "回购", "股价", "涨停", "跌停", "券商", "证监会", "英伟达", "昇腾")
WHERE_WORDS = ("中国", "美国", "欧洲", "日本", "印度", "俄罗斯", "英国", "法国", "德国", "北京", "上海", "深圳", "广州", "香港", "台湾", "韩国", "中东")
GENERIC_ENTITIES = {"中国", "美国", "全球", "世界", "国际", "今日", "最新", "新闻", "报道", "表示", "发布", "将", "一", "市场", "经济"}
ENTITY_DICT = ("巴菲特", "马斯克", "特朗普", "拜登", "普京", "小米", "华为", "苹果", "特斯拉", "英伟达", "OpenAI", "DeepSeek", "谷歌", "微软", "亚马逊", "腾讯", "阿里巴巴", "百度", "字节跳动", "证监会", "央行", "美联储", "联合国", "以色列", "伊朗", "巴勒斯坦", "乌克兰", "俄罗斯", "欧盟", "日本", "韩国", "印度", "法国", "德国", "英国", "诺贝尔", "Nature", "Science")
SECTOR_MAP = {"芯片": "半导体", "算力": "算力", "昇腾": "国产算力", "光通信": "光模块", "电力": "电力设备", "免签": "旅游出行", "原油": "石油石化", "黄金": "贵金属"}
NEWS_SCHEMA = "five_w_one_h, stakeholder_voices, social_commentary, professional_interpretation, related_research, impact(含a_share), source_analysis, forecast, event_anchor, delta"
RESEARCH_SCHEMA = "background, literature_review, research_question, objectives, contents, subjects, methods, key_points, difficulties, innovations, results, conclusions, progress, expected_outputs, significance, event_anchor, delta"


# 入口
def analyze(article):
    llm_cfg = cfg("llm.json")
    kind = classify(article)
    active = llm_cfg.get("active", "auto")
    use_deep = active == "openai_compatible" or (active == "auto" and llm_cfg.get("openai_compatible", {}).get("enabled"))
    result = deep_analyze(article, kind, llm_cfg) if use_deep else None
    if result is None:
        result = rule_analyze(article, kind)
        result["analysis_engine"] = "rule"
        result["fallback_reason"] = "未提供可用 LLM 密钥或调用失败"
    result["kind"] = kind
    result["article_id"] = article["id"]
    return result


# 代码
def classify(article):
    """保守判别：行情/公告词汇优先判新闻；科研频道也要有研究要素才判科研。"""
    text = article.get("title", "") + " " + article.get("body", "")[:1500]
    research_hits = sum(1 for word in RESEARCH_HINTS if word in text)
    market_hits = sum(1 for word in ("涨停", "跌停", "收盘", "成交额", "股价", "公告", "回购", "增持", "中标") if word in text)
    if market_hits >= 2:
        return "news"
    if article.get("kind_hint") == "research":
        return "research" if research_hits >= 2 else "news"
    return "research" if research_hits >= 3 else "news"


def rule_analyze(article, kind):
    if kind == "research":
        return research_rule(article)
    return news_rule(article)


def extract_entities(text):
    """事件锚点实体：词典命中 + 组织名模式 + 英文专名，剔除泛词。"""
    found = set()
    for word in ENTITY_DICT + tuple(cfg("settings.json")["analysis"]["a_share_watchlist"]):
        if word in text:
            found.add(word)
    found.update(re.findall(r'[A-Za-z][A-Za-z0-9]{2,}', text))
    found.update(re.findall(r'[\u4e00-\u9fff]{2,8}(?:公司|集团|银行|科技|大学|研究所|委员会|政府|组织)', text))
    return [word for word in found if word not in GENERIC_ENTITIES and len(word) >= 2]


def news_rule(article):
    text = article.get("title", "") + " " + article.get("body", "")
    who = re.findall(r'[\u4e00-\u9fff]{2,10}(?:公司|集团|银行|科技|大学|研究所|委员会|政府|组织)', text)
    where = [word for word in WHERE_WORDS if word in text]
    why = [s for s in re.split(r'[。！？\n]', text) if any(k in s for k in ("因", "由于", "受", "原因"))]
    how = [s for s in re.split(r'[。！？\n]', text) if any(k in s for k in ("通过", "表示", "宣布", "计划", "将", "启动"))]
    quotes = re.findall(r'[「“]([^」”]{6,120})[」”]', text)
    watchlist = cfg("settings.json")["analysis"]["a_share_watchlist"]
    reported_stocks = [str(name) for name in article.get("stocks", []) if name]
    stocks = list(dict.fromkeys(reported_stocks + [name for name in watchlist if name in text]))
    plates = [str(name) for name in article.get("plates", []) if name]
    sectors = list(dict.fromkeys([name for key, name in SECTOR_MAP.items() if key in text] + plates))
    a_share_hit = any(word in text for word in A_SHARE_HINTS) or bool(stocks)
    applicable = bool(stocks or sectors or a_share_hit)
    a_share = {
        "applicable": applicable,
        "reason": "报道直接标注 A 股个股/板块" if reported_stocks or plates else ("文本命中市场词汇，存在情绪层面传导" if a_share_hit else "无可核查的 A 股业务映射，不构成可交易影响"),
        "sectors": sectors[:5] if applicable else [],
        "stocks": stocks[:5] if applicable else [],
        "price_effect": "预期/可能：事件或影响相关板块情绪，尚无行情证据" if applicable else "",
        "observed_move": "",
        "market_note": "以上为事件影响分析，不构成投资建议" if applicable else "与 A 股无可核查关联，未硬凑标的",
    }
    return {
        "five_w_one_h": {"who": who[:5] or ["未证实"], "what": article["title"], "when": article["published_at"], "where": where[:5] or ["未标注"], "why": why[:2] or ["未证实"], "how": how[:2] or ["未证实"]},
        "stakeholder_voices": [{"text": q, "source": article["link"]} for q in quotes[:5]] or [{"text": "未检索到相关方发言", "source": ""}],
        "social_commentary": [{"text": "规则引擎不生成社会舆论，待 WorkBuddy LLM 精修", "source": ""}],
        "professional_interpretation": [{"text": "规则引擎不生成专业解读，待 WorkBuddy LLM 精修", "source": ""}],
        "related_research": [],
        "impact": {"direct": article["title"][:120], "indirect": "待 LLM 精修", "scope": where[:3] or ["未标注"], "a_share": a_share},
        "source_analysis": {"first_source": article["source_name"], "source_type": "公共媒体/平台" if article.get("tier", 3) <= 2 else "聚合/热榜", "original_links": [article.get("original_link") or article["link"]], "cross_checks": [], "reliability": "tier" + str(article.get("tier", 3))},
        "forecast": "待跟踪（规则引擎不生成推演）",
        "event_anchor": {"subject": who[0] if who else article["title"][:12], "keywords": list(dict.fromkeys(extract_entities(text) + stocks + where[:2])), "start_hint": article["published_at"]},
        "delta": [{"kind": "claim", "text": article["title"], "happened_at": article["published_at"], "reported_at": article["published_at"], "source": article["link"]}],
    }


def research_rule(article):
    text = article.get("title", "") + " " + article.get("body", "")
    return {
        "background": clean_text(text[:200]) or "未证实",
        "literature_review": "规则引擎不生成文献综述，待 WorkBuddy LLM 精修",
        "research_question": article["title"],
        "objectives": "待 LLM 精修",
        "contents": "待 LLM 精修",
        "subjects": "待 LLM 精修",
        "methods": "待 LLM 精修",
        "key_points": "待 LLM 精修",
        "difficulties": "待 LLM 精修",
        "innovations": "待 LLM 精修",
        "results": "待 LLM 精修",
        "conclusions": "待 LLM 精修",
        "progress": article["published_at"],
        "expected_outputs": "待 LLM 精修",
        "significance": "待 LLM 精修",
        "event_anchor": {"subject": article["title"][:12], "keywords": list(dict.fromkeys(extract_entities(text)))[:8], "start_hint": article["published_at"]},
        "delta": [{"kind": "claim", "text": article["title"], "happened_at": article["published_at"], "reported_at": article["published_at"], "source": article["link"]}],
    }


def deep_analyze(article, kind, llm_cfg):
    provider = llm_cfg.get("openai_compatible", {})
    if not provider.get("enabled"):
        return None
    api_key = os.environ.get(provider.get("api_key_env", ""), "") or read_json(CONFIG / "local_secrets.json", {}).get(provider.get("api_key_env", ""), "")
    if not api_key:
        return None
    schema = NEWS_SCHEMA if kind == "news" else RESEARCH_SCHEMA
    payload = {
        "model": provider.get("model", "deepseek-chat"),
        "temperature": provider.get("temperature", 0.2),
        "max_tokens": provider.get("max_tokens", 3000),
        "messages": [
            {"role": "system", "content": f"你是新闻与科研分析师。只输出 JSON，不要 Markdown。字段：{schema}。事实与观点分离，引用只能来自给定条目，未查证写「未证实」。"},
            {"role": "user", "content": json.dumps(article, ensure_ascii=False)[:8000]},
        ],
    }
    request = urllib.request.Request(
        provider.get("base_url", "https://api.deepseek.com/v1").rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
        text = body["choices"][0]["message"]["content"]
        text = re.sub(r'^```(?:json)?|```$', '', text.strip(), flags=re.M)
        result = json.loads(text)
        result["analysis_engine"] = "openai_compatible"
        return result
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError):
        return None


# 出口
if __name__ == "__main__":
    demo = {"id": "x", "title": "某公司发布AI芯片，A股算力板块受关注", "body": "因算力需求增长，公司表示将通过新品切入市场。", "link": "https://a.cn/1", "source_name": "测试", "tier": 1, "published_at": to_bj(None), "kind_hint": "news"}
    print(json.dumps(analyze(demo), ensure_ascii=False)[:600])
