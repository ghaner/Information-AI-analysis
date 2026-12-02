# -*- coding: utf-8 -*-
"""发布：把站点产物复制到仓库根并提交推送到 GitHub Pages 源仓库。"""
# 参数配置区
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from common import ROOT, cfg, path

HTTPS_PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or ""


# 入口
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-push", action="store_true", help="只复制站点产物，不执行 git 提交推送")
    args = parser.parse_args()
    site = path("site_dir")
    for name in ("index.html", ".nojekyll", cfg("settings.json")["feed"]["main_file"], cfg("settings.json")["feed"]["updates_file"]):
        source = site / name
        if source.exists():
            shutil.copy2(source, ROOT / name)
    if (site / "event").exists():
        target = ROOT / "event"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(site / "event", target)
    if args.no_push:
        print("SITE_COPIED_NO_PUSH")
        return
    run(["git", "init", "-q"])
    run(["git", "symbolic-ref", "HEAD", "refs/heads/main"])
    ensure_remote()
    run(["git", "add", "-A"])
    changed = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode != 0
    if changed:
        run(["git", "commit", "-q", "-m", "ci: update feed and event timelines"])
        result = run(["git", "push", "-u", "origin", "main"], check=False)
        if result.returncode != 0:
            result = run(["git", "push", "-u", "origin", "main"], check=False)
        print("PUSH_EXIT=", result.returncode)
    else:
        print("NO_CHANGES")


# 代码
def run(command, check=True):
    if command[0] == "git" and HTTPS_PROXY:
        command = ["git", "-c", f"http.https://github.com.proxy={HTTPS_PROXY}"] + command[1:]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(command)} failed: {result.stderr[:500]}")
    if result.stdout.strip():
        print(result.stdout.strip()[:1000])
    if result.stderr.strip():
        print(result.stderr.strip()[:1000], file=sys.stderr)
    return result


def ensure_remote():
    remotes = subprocess.run(["git", "remote"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    if "origin" not in remotes:
        repo = cfg("settings.json")["feed"]["repo"]
        run(["git", "remote", "add", "origin", f"https://github.com/{repo}.git"])
    else:
        run(["git", "remote", "set-url", "origin", f"https://github.com/{cfg('settings.json')['feed']['repo']}.git"])


# 出口
if __name__ == "__main__":
    main()
