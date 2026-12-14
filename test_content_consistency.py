"""Guard the reviewed 1.2 Dice wording against source/generated-page drift."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

import build_site

ROOT = Path(__file__).resolve().parent
STALE = "Dice 对 3 mm 病灶几乎无感知"
SCOPE = (
    "小目标、边界模糊；pooled Dice 在病灶体积占前景比例小时对漏灶不敏感，"
    "必须并列 lesion-wise recall 与 FP/case"
)


def read(name: str) -> str:
    path = ROOT / name
    if path.suffix in {".html", ".js"} and name.startswith(
        ("direction-", "search-index.js")
    ):
        path = ROOT / "dist" / name
    return path.read_text(encoding="utf-8")


class DiceConsistencyTests(unittest.TestCase):
    def test_stale_unqualified_claim_is_absent_from_current_artifacts(self):
        for name in (
            "content/courses.json",
            "build_subdirections.py",
            "direction-segmentation-topics.html",
            "direction-segmentation-1-2.html",
            "search-index.js",
        ):
            self.assertNotIn(STALE, read(name), name)

    def test_catalog_uses_the_qualified_scope(self):
        catalog = json.loads(read("content/courses.json"))
        course = next(item for item in catalog["courses"] if item["id"] == "1.2")
        self.assertEqual(course["scope"], SCOPE)

    def test_topics_card_and_generated_lesson_share_the_same_scope(self):
        with tempfile.TemporaryDirectory(prefix="study-scope-build-") as temp:
            out = Path(temp)
            build_site.build(ROOT, out)
            topics = (out / "direction-segmentation-topics.html").read_text(encoding="utf-8")
            card = re.search(
                r'<article class="subdir" id="sub-1-2">[\s\S]*?'
                r'<p class="subdir-scope">范围提示：([^<]+)</p>',
                topics,
            )
            self.assertIsNotNone(card)
            self.assertEqual(card.group(1), SCOPE)

            lesson = (out / "direction-segmentation-1-2.html").read_text(encoding="utf-8")
            scope = re.search(r'<p class="lesson-scope">范围提示：([^<]+)</p>', lesson)
            self.assertIsNotNone(scope)
            self.assertEqual(scope.group(1), SCOPE)

    def test_reviewed_worked_example_remains_in_the_manuscript(self):
        manuscript = (ROOT / "docs" / "taxonomy" / "01-spatial.md").read_text(encoding="utf-8")
        self.assertIn("0.99942", manuscript)
        self.assertIn("该小病灶自身 Dice = 0", manuscript)
        self.assertIn("pooled foreground Dice", manuscript)


if __name__ == "__main__":
    unittest.main()
