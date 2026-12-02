# -*- coding: utf-8 -*-
"""GitHub 初始化：读取本机 git 凭据（不输出），开启 Pages 与 Actions 写权限。"""
# 参数配置区
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from common import cfg  # noqa: E402

REPO = cfg("settings.json")["feed"]["repo"]
API = "https://api.github.com"


# 入口
def main():
    token = git_token()
    if not token:
        print("NO_TOKEN: 请先在本机配置 GitHub 凭据或设置 GITHUB_TOKEN")
        return
    status("pages_get", request_api(f"/repos/{REPO}/pages", token))
    status("pages_set", request_api(f"/repos/{REPO}/pages", token, "POST", {"source": {"branch": "main", "path": "/"}}))
    status("workflow_perms", request_api(f"/repos/{REPO}/actions/permissions/workflow", token, "PUT", {"default_workflow_permissions": "write", "can_approve_pull_request_reviews": False}))


# 代码
def git_token():
    result = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    return ""


def request_api(endpoint, token, method="GET", payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(API + endpoint, data=data, method=method, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read().decode("utf-8", errors="replace")[:160]
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")[:160]
    except urllib.error.URLError as exc:
        return -1, str(exc)[:160]


def status(label, result):
    print(f"{label}: HTTP {result[0]} {result[1]}")


# 出口
if __name__ == "__main__":
    main()
