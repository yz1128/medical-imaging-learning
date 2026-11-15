"""Regression tests for the declarative course build pipeline."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

import build_site
from course_catalog import load_catalog, validate_catalog

ROOT = Path(__file__).resolve().parent


def tree_hashes() -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(ROOT.iterdir())
        if path.is_file() and path.suffix in (".html", ".js", ".css")
    }


class CatalogTests(unittest.TestCase):
    def test_catalog_has_five_directions_and_45_courses(self):
        catalog = load_catalog()
        self.assertEqual(len(catalog["directions"]), 5)
        self.assertEqual(len(catalog["courses"]), 45)
        self.assertEqual(len({course["page"] for course in catalog["courses"]}), 45)

    def test_titles_are_normalized(self):
        for course in load_catalog()["courses"]:
            self.assertNotIn("**", course["title"])
            self.assertNotIn("子方向", course["title"])

    def test_missing_manuscript_section_is_rejected(self):
        catalog = load_catalog()
        broken = copy.deepcopy(catalog)
        broken["courses"][0]["body_section"] = "9.9"
        with self.assertRaises(ValueError):
            validate_catalog(broken)

    def test_unnormalized_title_is_rejected(self):
        catalog = load_catalog()
        broken = copy.deepcopy(catalog)
        broken["courses"][0]["title"] = "**坏标题**"
        with self.assertRaises(ValueError):
            validate_catalog(broken)


class ImportSafetyTests(unittest.TestCase):
    def test_importing_builders_does_not_write_the_site(self):
        before = tree_hashes()
        subprocess.run(
            [sys.executable, "-c", "import build_navigation, build_direction_lessons, build_site"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        self.assertEqual(before, tree_hashes())


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="study-build-test-")
        cls.out = Path(cls.temp.name)
        build_site.build(ROOT, cls.out)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_lesson_and_chapter_pages_exist(self):
        for course in self.catalog["courses"]:
            self.assertTrue((self.out / course["page"]).is_file(), course["page"])
        for direction in self.catalog["directions"]:
            for key in ("foundation_page", "appendix_page", "overview_page"):
                self.assertTrue((self.out / direction[key]).is_file(), direction[key])

    def test_generated_html_is_in_page_registry(self):
        from site_catalog import page_names

        generated_html = {
            name for name in build_site.generated_manifest(self.catalog)
            if name.endswith(".html")
        }
        self.assertTrue(generated_html <= page_names(ROOT))

    def test_lesson_anchors_and_internal_links_resolve(self):
        pages = {
            path.name: BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
            for path in self.out.glob("direction-*.html")
        }
        for course in self.catalog["courses"]:
            soup = pages[course["page"]]
            for anchor in ("lesson-overview", "lesson-content", "lesson-check", "lesson-sources"):
                self.assertIsNotNone(soup.find(id=anchor), (course["page"], anchor))
            for link in soup.select('a[href*=".html#"]'):
                target, anchor = link["href"].split("#", 1)
                if target not in pages:
                    continue
                self.assertIsNotNone(pages[target].find(id=anchor),
                                     (course["page"], link["href"]))

    def test_course_map_uses_normalized_titles_and_all_lessons(self):
        soup = BeautifulSoup((self.out / "direction-courses.html").read_text(encoding="utf-8"),
                             "html.parser")
        links = [item.find("a") for item in soup.select('section[id^="direction-"] ol > li')]
        self.assertEqual(len(links), 45)
        self.assertTrue(all(link is not None for link in links))
        text = soup.get_text(" ", strip=True)
        self.assertNotIn("**", text)
        self.assertIn("3.7 delta 与纵向影像组学", text)
        self.assertNotIn("子方向七", text)

    def test_topic_cards_still_link_every_lesson(self):
        for direction in self.catalog["directions"]:
            soup = BeautifulSoup((ROOT / direction["topics_page"]).read_text(encoding="utf-8"),
                                 "html.parser")
            links = {a["href"] for a in soup.select("#subdir-details .lesson-start a")}
            expected = {course["page"] for course in self.catalog["courses"]
                        if course["direction_number"] == direction["number"]}
            self.assertEqual(links, expected, direction["topics_page"])

    def test_search_index_contains_courses_and_chapters(self):
        text = (self.out / "search-index.js").read_text(encoding="utf-8")
        index = json.loads(text.split("=", 1)[1].strip().rstrip(";"))
        urls = {item["url"] for item in index}
        for course in self.catalog["courses"]:
            self.assertIn(f'{course["page"]}#lesson-content', urls)
        for direction in self.catalog["directions"]:
            self.assertTrue(any(url.startswith(f'{direction["foundation_page"]}#') for url in urls))
            self.assertTrue(any(url.startswith(f'{direction["appendix_page"]}#') for url in urls))
        self.assertIn("direction-courses.html#direction-segmentation", urls)

    def test_two_builds_are_byte_identical(self):
        with tempfile.TemporaryDirectory(prefix="study-build-repeat-") as temp:
            other = Path(temp)
            build_site.build(ROOT, other)
            for name in build_site.generated_manifest(self.catalog):
                self.assertEqual((self.out / name).read_bytes(), (other / name).read_bytes(), name)

    def test_check_passes_after_root_build(self):
        self.assertEqual(build_site.check(ROOT), 0)


if __name__ == "__main__":
    unittest.main()
