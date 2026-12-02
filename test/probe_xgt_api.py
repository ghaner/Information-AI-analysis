# -*- coding: utf-8 -*-
"""验证选股通 JSON API 的真实响应与字段。"""
# 参数配置区
import json
import urllib.request

BASE = "https://api.xuangubao.com.cn"
PATHS = ("/api/pc/original/msg/latest", "/api/pc/original/msg/rank/1", "/api/pc/original/msg/rank/2")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://xuangutong.com.cn/",
    "X-Appgo-Platform": "device=pc",
    "X-Track-Info": '{"AppId":"com.xuangutong.web","AppVersion":"1.0.0"}',
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


# 入口
def main():
    for path in PATHS:
        probe(path)


# 代码
def probe(path):
    url = BASE + path
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read().decode("utf-8", "replace")
            print("STATUS", resp.status, "PATH", path, "LEN", len(raw))
    except Exception as exc:
        print("FAIL", path, repr(exc))
        return
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        print("NOT_JSON", path, repr(exc), raw[:200])
        return
    print("TOP_KEYS", list(data.keys()) if isinstance(data, dict) else type(data).__name__)
    body = data.get("data") if isinstance(data, dict) else data
    if isinstance(body, dict):
        print("DATA_KEYS", list(body.keys()))
        for key, value in body.items():
            if isinstance(value, list) and value:
                print("LIST_KEY", key, "COUNT", len(value))
                body = value
                break
    if isinstance(body, list) and body:
        first = body[0]
        print("SAMPLE_KEYS", sorted(first.keys()) if isinstance(first, dict) else type(first).__name__)
        print("SAMPLE", json.dumps(first, ensure_ascii=False)[:1800])
    else:
        print("EMPTY_BODY", json.dumps(data, ensure_ascii=False)[:300])


# 出口
if __name__ == "__main__":
    main()
