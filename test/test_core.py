# -*- coding: utf-8 -*-
"""核心逻辑单元测试：URL 归一、时间、指纹、去重、Feed 良构。"""
# 参数配置区
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from common import canonical_url, hamming, jaccard, simhash64, to_bj  # noqa: E402
from dedupe import check_layers  # noqa: E402


# 入口
class TestCore(unittest.TestCase):
    def test_canonical_url(self):
        a = canonical_url("https://www.baidu.com/s?wd=abc&utm_source=x&spm=1")
        b = canonical_url("https://baidu.com/s?wd=abc")
        self.assertEqual(a, b)

    def test_to_bj_relative(self):
        self.assertTrue(to_bj("13 小时前").startswith("2026-"))

    def test_jaccard_and_simhash(self):
        self.assertGreater(jaccard("某公司发布新产品", "某公司发布新产品啦"), 0.7)
        self.assertEqual(hamming(simhash64("同一段正文内容足够长用于指纹计算"), simhash64("同一段正文内容足够长用于指纹计算")), 0)

    def test_dedupe_simhash_empty_body(self):
        index = {"urls": set(), "titles": [("标题A", None, "", "x")], "semantic": []}
        article = {"id": "y", "url": "https://a.cn/2", "title": "完全不同标题", "body": ""}
        self.assertEqual(check_layers(article, index, [], {"title_jaccard": 0.78, "simhash_hamming": 3, "semantic_similarity": 0.85})[0], None)

    def test_feed_xml(self):
        for name in ("main.xml", "updates.xml"):
            target = ROOT / "build" / "site" / name
            if target.exists():
                root = ET.parse(target).getroot()
                guids = [item.findtext("guid") for item in root.findall("./channel/item")]
                self.assertEqual(len(guids), len(set(guids)))


# 代码
if __name__ == "__main__":
    unittest.main(verbosity=2)
