"""Regression checks for generated course pages and source links."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote

from bs4 import BeautifulSoup

from build_direction_lessons import DIRECTIONS, ROOT, SOURCES, source_catalog


class DirectionLessonTests(unittest.TestCase):
    def test_sample_lesson_code_runs(self):
        for name in ("1-1", "4-4"):
            source = (ROOT / "docs" / "lesson-extras" / f"{name}.md").read_text(encoding="utf-8")
            snippets = re.findall(r"```python\n(.*?)\n```", source, re.S)
            self.assertTrue(snippets, name)
            for snippet in snippets:
                with self.subTest(lesson=name):
                    exec(compile(snippet, f"lesson-{name}", "exec"), {"__name__": "__lesson_test__"})

    def test_doi_parser_preserves_wiley_semicolon_and_stops_at_chinese_punctuation(self):
        expected = {
            "02-decision.md": {29: "10.1007/s11263-019-01228-7"},
            "03-quantification.md": {45: "10.1186/s13244-023-01415-8"},
            "04-longitudinal.md": {
                3: "10.1016/S1470-2045(15)70057-4",
                6: "10.1016/S0140-6736(13)62422-8",
                7: "10.1093/annonc/mdv106",
                31: "10.1002/(SICI)1097-0258(19960229)15:4<361::AID-SIM168>3.0.CO;2-4",
                36: "10.1002/1097-0258(20001230)19:24<3401::AID-SIM554>3.0.CO;2-2",
            },
        }
        for filename, sources in expected.items():
            catalog = source_catalog((SOURCES / filename).read_text(encoding="utf-8"))
            for source, doi in sources.items():
                with self.subTest(filename=filename, source=source):
                    self.assertEqual(unquote(catalog[source][1]), "https://doi.org/" + doi)

        affected_pages = {
            "direction-classification-2-8.html": ("s11263-019-01228-7",),
            "direction-radiomics-3-1.html": ("s13244-023-01415-8",),
            "direction-radiomics-3-6.html": ("s13244-023-01415-8",),
            "direction-radiomics-3-8.html": ("s13244-023-01415-8",),
            "direction-radiomics-3-9.html": ("s13244-023-01415-8",),
            "direction-prognosis-4-1.html": ("AID-SIM168", "AID-SIM554"),
            "direction-prognosis-4-2.html": ("70057-4", "mdv106"),
            "direction-prognosis-4-3.html": ("70057-4", "62422-8"),
            "direction-prognosis-4-7.html": ("AID-SIM554",),
            "direction-prognosis-4-9.html": ("62422-8",),
        }
        for page, suffixes in affected_pages.items():
            soup = BeautifulSoup((ROOT / "dist" / page).read_text(encoding="utf-8"), "html.parser")
            links = [unquote(a["href"]) for a in soup.select('section#lesson-sources a[href^="https://doi.org/"]')]
            for suffix in suffixes:
                with self.subTest(page=page, doi_suffix=suffix):
                    self.assertTrue(any(suffix in link for link in links))

    def test_generated_pages_have_chapters_working_anchors_and_save_section(self):
        pages = list((ROOT / "dist").glob("direction-*.html"))
        soups = {page.name: BeautifulSoup(page.read_text(encoding="utf-8"), "html.parser")
                 for page in pages}
        self.assertEqual(len([name for name in soups if re.search(r"-\d-\d\.html$", name)]), 45)
        outside = 0
        for number, slug, _ in DIRECTIONS:
            foundation = soups[f"direction-{slug}-foundation.html"]
            appendix = soups[f"direction-{slug}-appendix.html"]
            outside += len(foundation.select("section.lesson-content h3")) + len(appendix.select("section.lesson-content h3"))
            for item in range(1, 10):
                lesson = soups[f"direction-{slug}-{number}-{item}.html"]
                self.assertIsNotNone(lesson.select_one("section#lesson-content"))
                crumbs = [a["href"] for a in lesson.select(".lesson-breadcrumb a")]
                self.assertTrue(any(slug in href for href in crumbs), (slug, crumbs))
        self.assertEqual(outside, 86)
        for name, soup in soups.items():
            for a in soup.select('a[href*=".html#"]'):
                page, anchor = a["href"].split("#", 1)
                if page.startswith("direction-"):
                    self.assertIn(page, soups, (name, page))
                    self.assertIsNotNone(soups[page].find(id=anchor), (name, a["href"]))
            for a in soup.select('a[href^="https://doi.org/"]'):
                self.assertNotRegex(a["href"], r"[，；（）\s]")


if __name__ == "__main__":
    unittest.main()
