# -*- coding: utf-8 -*-
"""参考 PDF 纯文本抽取：只读原 PDF，输出文本文件到项目库 test/raw。"""
# 参数配置区
from pathlib import Path
from pypdf import PdfReader

BASE = Path(r"F:\Informatics\新闻分析")
OUT = Path(__file__).resolve().parent / "raw"
FILES = [
    ("rss闭环方法论.txt", BASE / "AI新闻RSS聚合精炼闭环方法论：去重-分析-时间轴-自建Feed输出.pdf"),
    ("时间线组装指南.txt", BASE / "新闻事件时间线组装指南.pdf"),
]


# 入口
def main():
    OUT.mkdir(exist_ok=True)
    for name, src in FILES:
        extract(name, src)


# 代码
def extract(name, src):
    reader = PdfReader(str(src))
    chunks = []
    for i, page in enumerate(reader.pages, 1):
        chunks.append(f"\n===== PAGE {i} =====\n" + (page.extract_text() or ""))
    text = "".join(chunks)
    (OUT / name).write_text(text, encoding="utf-8")
    print(f"{name}: pages={len(reader.pages)} chars={len(text)}")


# 出口
if __name__ == "__main__":
    main()
