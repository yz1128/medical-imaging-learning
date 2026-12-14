"""Regression tests for the declarative course build pipeline."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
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
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in ("pages", "static")
        for path in sorted((ROOT / folder).rglob("*"))
        if path.is_file()
    }


def topic_source_hashes() -> dict[str, str]:
    source_root = ROOT / "content" / "topic-pages"
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(source_root.glob("*.html"))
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
            soup = BeautifulSoup((self.out / direction["topics_page"]).read_text(encoding="utf-8"),
                                 "html.parser")
            links = {a["href"] for a in soup.select("#subdir-details .lesson-start a")}
            expected = {course["page"] for course in self.catalog["courses"]
                        if course["direction_number"] == direction["number"]}
            self.assertEqual(links, expected, direction["topics_page"])

    def test_catalog_title_propagates_to_every_course_view(self):
        with tempfile.TemporaryDirectory(prefix="study-catalog-change-") as temp:
            source = Path(temp)
            for name in ("content", "docs", "templates", "pages", "static"):
                shutil.copytree(ROOT / name, source / name)
            catalog_path = source / "content" / "courses.json"
            data = json.loads(catalog_path.read_text(encoding="utf-8"))
            course = next(item for item in data["courses"] if item["id"] == "1.1")
            course["title"] = "器官与解剖结构分割（目录测试）"
            course["scope"] = "测试用范围提示"
            course["summary"]["position"] = "测试用一句话定位。"
            catalog_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            manuscript = source / "docs" / "taxonomy" / "01-spatial.md"
            manuscript.write_text(
                manuscript.read_text(encoding="utf-8").replace(
                    "## 1.1 器官与解剖结构分割",
                    "## 1.1 器官与解剖结构分割（目录测试）",
                    1,
                ),
                encoding="utf-8",
            )
            out = Path(tempfile.mkdtemp(prefix="study-catalog-output-"))
            try:
                build_site.build(source, out)
                topics = (out / "direction-segmentation-topics.html").read_text(
                    encoding="utf-8"
                )
                self.assertIn("器官与解剖结构分割（目录测试）", topics)
                self.assertIn("范围提示：测试用范围提示", topics)
                self.assertIn("测试用一句话定位。", topics)
                lesson = (out / course["page"]).read_text(encoding="utf-8")
                self.assertIn("器官与解剖结构分割（目录测试）", lesson)
                course_map = (out / "direction-courses.html").read_text(
                    encoding="utf-8"
                )
                self.assertIn("器官与解剖结构分割（目录测试）", course_map)
                search = (out / "search-index.js").read_text(encoding="utf-8")
                self.assertIn("器官与解剖结构分割（目录测试）", search)
            finally:
                shutil.rmtree(out)
        original = (ROOT / "content" / "courses.json").read_text(encoding="utf-8")
        self.assertNotIn("目录测试", original)

    def test_topics_pages_are_in_generated_manifest(self):
        topics = {
            direction["topics_page"] for direction in self.catalog["directions"]
        }
        self.assertTrue(topics <= set(build_site.generated_manifest(self.catalog)))

    def test_page_registry_rejects_catalog_from_another_root(self):
        from site_catalog import validate_page_registry

        broken = copy.deepcopy(self.catalog)
        broken["courses"][0]["page"] = "direction-segmentation-1-10.html"
        with self.assertRaisesRegex(ValueError, "页面注册表与构建清单不一致"):
            validate_page_registry(
                broken, build_site.generated_manifest(broken), ROOT
            )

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
        before = topic_source_hashes()
        self.assertEqual(len(before), 5)
        with (
            tempfile.TemporaryDirectory(prefix="study-build-repeat-a-") as first_temp,
            tempfile.TemporaryDirectory(prefix="study-build-repeat-b-") as second_temp,
        ):
            first, second = Path(first_temp), Path(second_temp)
            build_site.build(ROOT, first)
            build_site.build(ROOT, second)
            for name in build_site.generated_manifest(self.catalog):
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes(), name)
            for name in ("style.css", "app.js", "assets/dice.png"):
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes(), name)
        self.assertEqual(before, topic_source_hashes())

    def test_build_from_empty_output_creates_the_whole_site(self):
        self.assertTrue((ROOT / "pages").is_dir())
        self.assertTrue((ROOT / "static").is_dir())
        with tempfile.TemporaryDirectory(prefix="study-dist-empty-") as temp:
            out = Path(temp) / "dist"
            build_site.build(ROOT, out)
            self.assertTrue((out / "index.html").is_file())
            self.assertTrue((out / "style.css").is_file())
            self.assertTrue((out / "app.js").is_file())
            self.assertTrue((out / "assets" / "dice.png").is_file())
            self.assertEqual(len(list(out.glob("*.html"))), 73)
            for name in build_site.generated_manifest(self.catalog):
                self.assertTrue((out / name).is_file(), name)

    def test_build_does_not_modify_maintained_sources(self):
        source_files = [
            path
            for directory in ("pages", "static", "content", "docs", "templates")
            for path in (ROOT / directory).rglob("*")
            if path.is_file()
        ]
        before = {
            path.relative_to(ROOT): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_files
        }
        with tempfile.TemporaryDirectory(prefix="study-dist-sources-") as temp:
            build_site.build(ROOT, Path(temp))
        after = {
            path.relative_to(ROOT): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_files
        }
        self.assertEqual(before, after)

    def test_build_protects_existing_files_and_project_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "project"
            source.mkdir()
            custom = Path(temp) / "custom"
            custom.mkdir()
            note = custom / "notes.txt"
            note.write_text("keep", encoding="utf-8")
            for out in (custom, source, source.parent, source / "data", source / "static" / "out"):
                with self.subTest(out=out), self.assertRaisesRegex(ValueError, "output must"):
                    build_site.build(source, out)
            self.assertEqual(note.read_text(encoding="utf-8"), "keep")

    def test_page_shell_is_complete(self):
        from site_shell import build_nav
        for page in self.out.glob("*.html"):
            text = page.read_text("utf-8")
            self.assertEqual(text.count(build_nav(page.name)), 1, page.name)
            for asset in ("learning.js", "learning.css"):
                self.assertEqual(text.count(asset), 1, page.name)
            self.assertNotIn("{{nav}}", text)

    def test_glossary_changes_reach_all_views(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            for folder in ("content", "templates", "docs", "pages", "static"):
                shutil.copytree(ROOT / folder, source / folder)
            path = source / "content/glossary.json"
            data = json.loads(path.read_text("utf-8"))
            item = data["terms"][0]
            key = item["id"]
            item.update(name="A & B", definition="3 < 5")
            data["aliases"]["测试缩写"] = key
            path.write_text(json.dumps(data), encoding="utf-8")
            out = source / "dist"
            build_site.build(source, out)
            soup = BeautifulSoup((out / "glossary.html").read_text("utf-8"), "html.parser")
            self.assertEqual(soup.find(id=key).h3.text, item["name"])
            self.assertEqual(soup.find(id=key).p.contents[0].strip(), item["definition"])
            lines = (out / "glossary-data.js").read_text("utf-8").splitlines()
            terms, aliases = [json.loads(line.split(" = ", 1)[1][:-1]) for line in lines]
            self.assertEqual(terms[key]["definition"], item["definition"])
            self.assertEqual(aliases["测试缩写"], key)
            graph = json.loads((out / "glossary-graph.json").read_text("utf-8"))
            node = next(node for node in graph["nodes"] if node["id"] == key)
            self.assertEqual(node["label"], item["name"])
            index = json.loads((out / "search-index.js").read_text("utf-8").split(" = ", 1)[1].strip()[:-1])
            entry = next(e for e in index if e["url"] == node["anchor"])
            self.assertEqual(entry["text"], item["definition"])
            self.assertIn("测试缩写", entry["aliases"])

    def test_invalid_glossary_fails_before_publication(self):
        from build_navigation import build_glossary
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            (source / "content").mkdir()
            path = source / "content/glossary.json"
            original = json.loads((ROOT / "content/glossary.json").read_text("utf-8"))
            for case in ("duplicate", "alias"):
                data = copy.deepcopy(original)
                if case == "duplicate":
                    data["terms"].append(data["terms"][0])
                else:
                    data["aliases"]["无目标"] = "missing"
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "glossary"):
                    build_glossary(source, source)
                self.assertFalse((source / "glossary.html").exists())

    def test_check_passes_after_dist_build(self):
        self.assertEqual(build_site.check(ROOT), 0)


if __name__ == "__main__":
    unittest.main()
