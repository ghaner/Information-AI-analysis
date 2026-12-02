# -*- coding: utf-8 -*-
"""公共工具：路径、配置、时间、文本指纹、JSONL 读写。"""
# 参数配置区
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from hashlib import sha1
from pathlib import Path
from urllib.parse import urlparse, parse_qsl, urlencode, urlunsplit
import html
import json
import re

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
BJ = timezone(timedelta(hours=8))
TRACKING = re.compile(r'^(utm_|fbclid|gclid|spm|from|ref|source|share_|_hs|mc_)', re.I)


# 入口（供其他模块调用）
def cfg(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def path(key):
    return ROOT / cfg("settings.json")["paths"][key]


def ensure_dirs():
    for key in ("data_dir", "pending_dir", "analysis_dir", "site_dir", "report_dir"):
        path(key).mkdir(parents=True, exist_ok=True)


# 代码
def now_bj():
    return datetime.now(BJ).replace(microsecond=0).isoformat()


def to_bj(value):
    """把 epoch / ISO / 相对时间统一成北京时间 ISO 字符串。"""
    if not value:
        return now_bj()
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).astimezone(BJ).replace(microsecond=0).isoformat()
    text = str(value).strip()
    if text.isdigit():
        return datetime.fromtimestamp(int(text), tz=timezone.utc).astimezone(BJ).replace(microsecond=0).isoformat()
    relative = re.match(r'^(\d+)\s*(小时|分钟|天)前$', text)
    if relative:
        amount = int(relative.group(1))
        unit = {"小时": timedelta(hours=amount), "分钟": timedelta(minutes=amount), "天": timedelta(days=amount)}[relative.group(2)]
        return (datetime.now(BJ) - unit).replace(microsecond=0).isoformat()
    if re.match(r'^\d{2}-\d{2}\s+\d{2}:\d{2}$', text):
        text = f"{datetime.now(BJ).year}-{text}"
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=BJ)
        return dt.astimezone(BJ).replace(microsecond=0).isoformat()
    except ValueError:
        return now_bj()


def rfc822(value):
    return format_datetime(datetime.fromisoformat(to_bj(value)))


def canonical_url(url):
    """L1 去重：剥离追踪参数、统一 host 与尾斜杠。"""
    if not url:
        return ""
    p = urlparse(url.strip())
    host = p.netloc.lower().removeprefix("www.")
    host = re.sub(r'^(m|mobile|amp)\.', '', host)
    item_path = p.path.rstrip("/")
    item_path = re.sub(r'/amp$', '', item_path)
    query = [(k, v) for k, v in parse_qsl(p.query) if not TRACKING.match(k) and k.lower() != "amp"]
    return urlunsplit((p.scheme or "https", host, item_path, urlencode(sorted(query)), ""))


def clean_text(text):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', str(text or "")))).strip()


def ngrams3(text):
    s = re.sub(r'[^\w\u4e00-\u9fff]', '', clean_text(text))
    return {s[i:i + 3] for i in range(max(0, len(s) - 2))}


def jaccard(a, b):
    A, B = ngrams3(a), ngrams3(b)
    return len(A & B) / len(A | B) if A or B else 0.0


def simhash64(text):
    tokens = re.findall(r'[\u4e00-\u9fff]{2,}|[a-zA-Z0-9]{3,}', clean_text(text).lower())
    weights = {}
    for token in tokens:
        h = int(sha1(token.encode("utf-8")).hexdigest()[:16], 16)
        for i in range(64):
            weights[i] = weights.get(i, 0) + (1 if h >> i & 1 else -1)
    return sum(1 << i for i in range(64) if weights.get(i, 0) > 0)


def hamming(a, b):
    return bin(a ^ b).count("1")


def semantic_similarity(a, b):
    """零依赖语义近似：字符 2-gram 的 Dice 系数，用于同义改写粗判。"""
    def grams(text):
        s = re.sub(r'[^\w\u4e00-\u9fff]', '', clean_text(text))
        return {s[i:i + 2] for i in range(max(0, len(s) - 1))}
    A, B = grams(a), grams(b)
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0.0


def short_hash(text):
    return sha1(str(text).encode("utf-8")).hexdigest()[:12]


def read_jsonl(file_path):
    if not Path(file_path).exists():
        return []
    return [json.loads(line) for line in Path(file_path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(file_path, rows):
    target = Path(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""), encoding="utf-8")


def write_json(file_path, data):
    target = Path(file_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(file_path, default=None):
    target = Path(file_path)
    if not target.exists():
        return default
    return json.loads(target.read_text(encoding="utf-8"))


# 出口
if __name__ == "__main__":
    print("common utils ready:", now_bj())
