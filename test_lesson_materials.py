"""Tests for authored teaching paths, question banks, and evidence claims."""

from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

import build_site
from course_catalog import load_catalog
from lesson_materials import (
    classify_source_status,
    load_claims,
    load_course_materials,
    validate_questions,
    validate_teaching,
)

ROOT = Path(__file__).resolve().parent
OLD_GENERIC_QUESTION = "说清本课任务的输入、输出、标注条件和评价单位。"


def headings_in(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    return {re.sub(r"\s+", " ", item).strip()
            for item in re.findall(r"(?m)^### (.+)$", text)}


class MaterialValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()
        cls.courses = {course["id"]: course for course in cls.catalog["courses"]}
        cls.claims = load_claims(ROOT, set(cls.courses))

    def material(self, course_id: str) -> dict:
        course = self.courses[course_id]
        headings = headings_in(ROOT / course["extra_source"])
        return load_course_materials(course, ROOT, headings, self.claims)

    def test_teaching_layers_cover_every_extra_heading(self):
        for course_id in self.courses:
            course = self.courses[course_id]
            extra_headings = headings_in(ROOT / course["extra_source"])
            teaching = self.material(course_id)["teaching"]
            layer_headings = {
                heading for layer in teaching["layers"] for heading in layer["headings"]
            }
            self.assertEqual(layer_headings, extra_headings, course_id)
            self.assertEqual(len(teaching["layers"]), 3, course_id)

    def test_question_banks_cover_three_kinds(self):
        for course_id in self.courses:
            questions = self.material(course_id)["questions"]["questions"]
            self.assertEqual({question["kind"] for question in questions},
                             {"概念", "计算", "解释"}, course_id)
            self.assertEqual(len(questions), 3, course_id)
            for question in questions:
                self.assertTrue(question["steps"], question["id"])
                self.assertTrue(question["misconceptions"], question["id"])
                self.assertTrue(question["self_check"], question["id"])

    def test_all_45_courses_declare_teaching_questions_and_claims(self):
        self.assertEqual(len(self.catalog["courses"]), 45)
        for course in self.catalog["courses"]:
            for key in ("teaching_source", "questions_source", "claims_source"):
                self.assertTrue(course.get(key), f"{course['id']} 缺少 {key}")
            materials = self.material(course["id"])
            self.assertIsNotNone(materials["teaching"], course["id"])
            self.assertIsNotNone(materials["questions"], course["id"])
            self.assertGreaterEqual(len(materials["claims"]), 3, course["id"])

    def test_every_claim_location_resolves_to_an_existing_heading(self):
        for course_id, claims in self.claims["courses"].items():
            for claim in claims:
                parts = claim["location"].split(" · ")
                self.assertEqual(len(parts), 2, claim["id"])
                file_part = re.sub(r"\s+§.*$", "", parts[0]).strip()
                path = ROOT / file_part
                self.assertTrue(path.is_file(), (claim["id"], file_part))
                self.assertIn(re.sub(r"\s+", " ", parts[1]).strip(),
                              headings_in(path), claim["id"])

    def test_claims_never_upgrade_metadata_to_original_text(self):
        for course_id, claims in self.claims["courses"].items():
            for claim in claims:
                if claim["support"] != "原文已核":
                    continue
                statuses = []
                text = (ROOT / self.courses[course_id]["body_source"]).read_text(encoding="utf-8")
                for source in claim["sources"]:
                    line = next((line for line in text.splitlines()
                                 if line.startswith(f"| S{source} |")), None)
                    self.assertIsNotNone(line, (course_id, source))
                    statuses.append(classify_source_status(line.strip().strip("|").split("|")[-1].strip()))
                self.assertIn("原文已核", statuses, claim["id"])

    def test_evidence_ledger_counts_and_4_1_scope_split(self):
        all_claims = [claim for claims in self.claims["courses"].values()
                      for claim in claims]
        self.assertEqual(len(all_claims), 193)
        self.assertEqual(
            Counter(claim["support"] for claim in all_claims),
            {
                "原文已核": 7,
                "题录已核": 79,
                "项目约定": 51,
                "教学构造": 44,
                "待核": 9,
                "冲突": 2,
                "未找到": 1,
            },
        )

        claims = {claim["id"]: claim for claim in self.claims["courses"]["4.1"]}
        original_scope = claims["4.1-c1"]
        self.assertEqual(original_scope["support"], "原文已核")
        self.assertEqual(original_scope["sources"], [8])
        for project_term in ("失访", "行政删失", "退出"):
            self.assertNotIn(project_term, original_scope["claim"])

        project_scope = claims["4.1-c5"]
        self.assertEqual(project_scope["support"], "项目约定")
        self.assertEqual(project_scope["sources"], [])
        self.assertEqual(project_scope["claim"], "本站报告区分失访、行政删失与退出。")
        self.assertEqual(project_scope["location"], original_scope["location"])

    def test_dca_material_uses_count_formula_and_fixed_rule_scope(self):
        taxonomy = (ROOT / "docs" / "taxonomy" / "04-longitudinal.md").read_text(
            encoding="utf-8"
        )
        extra = (ROOT / "docs" / "lesson-extras" / "4-8.md").read_text(encoding="utf-8")
        question_data = json.loads(
            (ROOT / "content" / "questions" / "4-8.json").read_text(encoding="utf-8")
        )
        calculation = next(
            question for question in question_data["questions"]
            if question["kind"] == "计算"
        )
        claims = {claim["id"]: claim for claim in self.claims["courses"]["4.8"]}

        def compact(text: str) -> str:
            return re.sub(r"\s+", "", text)

        formula = compact(
            "净收益 NB = TP/N − FP/N × pt/(1−pt)"
        )
        denominator = compact(
            "TP/N、FP/N 不等于以阳性组或阴性组人数为分母的 TPR、FPR。"
        )
        fixed_scope = compact(
            "本例评估一条固定二元决策规则；改变阈值概率只改变假阳性代价权重，"
            "阳性判定和 TP/FP 保持不变。若评估输出风险概率的模型，需要在每个 pt "
            "按预测概率重新判阳性，并重新计算 TP/FP。"
        )
        formula_texts = (
            taxonomy,
            extra,
            calculation["explanation"],
            claims["4.8-c1"]["claim"],
        )
        for text in formula_texts:
            normalized = compact(text)
            self.assertIn(formula, normalized)
            self.assertIn(denominator, normalized)

        for text in (
            extra,
            calculation["prompt"],
            calculation["explanation"],
            claims["4.8-c4"]["note"],
        ):
            self.assertIn(fixed_scope, compact(text))

    def test_self_test_sections_are_migrated_out_of_extras(self):
        for name in ("1-1.md", "4-4.md"):
            text = (ROOT / "docs" / "lesson-extras" / name).read_text(encoding="utf-8")
            self.assertNotIn("### 自测与答案", text, name)

    def test_status_classifier_is_conservative(self):
        self.assertEqual(classify_source_status("✅"), "题录已核")
        self.assertEqual(classify_source_status("✅ Crossref 校验"), "题录已核")
        self.assertEqual(classify_source_status("AX ✅"), "题录已核")
        self.assertEqual(classify_source_status("✅ 页面原文抓取核对"), "原文已核")
        self.assertEqual(classify_source_status("✅ 源码逐行核对"), "原文已核")
        self.assertEqual(classify_source_status("✅ Crossref 校验（具体偏差数值 ⚠️ 待核）"),
                         "题录已核")
        self.assertEqual(classify_source_status("⚠️ 待核"), "待核")
        self.assertEqual(classify_source_status("⚡ 冲突"), "冲突")
        self.assertEqual(classify_source_status("❌ 未找到"), "未找到")

    def test_status_classifier_requires_positive_original_verification(self):
        metadata_only = (
            "✅ Crossref 核验，尚未核对原文",
            "✅ Crossref 核验，已取得 PDF，具体结论待核",
            "✅ Crossref 核验，已取得 PDF",
            "✅ 已取得 PDF，具体结论待核",
            "✅ 已取得 PDF",
            "✅ 已抓取页面，尚未核对结论",
            "✅ 已读源码，未逐条核对",
        )
        for status in metadata_only:
            self.assertEqual(classify_source_status(status), "题录已核", status)

        original_verified = (
            "✅ 页面原文抓取核对",
            "✅ 页面原文抓取核对（含脚注 11 的合规定义）",
            "✅ 源码逐行核对（master 分支）",
            "✅ 源码逐行核对",
            "✅ 58 条条目编号经 Europe PMC 全文 XML 逐条核对",
            "✅ 表 4 数值经原文 PDF 核对",
            "✅ 页面已抓取核对",
        )
        for status in original_verified:
            self.assertEqual(classify_source_status(status), "原文已核", status)

    def test_course_prerequisites_are_complete_and_acyclic(self):
        graph = {course["id"]: course.get("prerequisites", [])
                 for course in self.catalog["courses"]}
        self.assertEqual(graph["1.2"], ["1.1"])
        self.assertIn("3.7", graph["4.4"])
        visiting, done = set(), set()

        def visit(node):
            self.assertNotIn(node, visiting, f"先修关系成环: {node}")
            if node in done:
                return
            visiting.add(node)
            for parent in graph[node]:
                self.assertIn(parent, graph, f"{node} 的先修不存在: {parent}")
                visit(parent)
            visiting.remove(node)
            done.add(node)

        for node in graph:
            visit(node)

    def test_incomplete_starter_is_rejected(self):
        teaching = self.material("1.1")["teaching"]
        for field in ("title", "example", "terms", "related", "connection"):
            broken = copy.deepcopy(teaching)
            broken["starter"][field] = " "
            with self.assertRaisesRegex(ValueError, "starter." + field):
                validate_teaching(broken, "1.1")

    def test_teaching_heading_mismatch_is_rejected(self):
        course = self.courses["1.1"]
        headings = headings_in(ROOT / course["extra_source"])
        teaching = copy.deepcopy(self.material("1.1")["teaching"])
        teaching["layers"][0]["headings"] = ["不存在的标题"]
        with self.assertRaises(ValueError):
            validate_teaching(teaching, "1.1", headings)

    def test_duplicate_question_kinds_are_rejected(self):
        questions = copy.deepcopy(self.material("1.1")["questions"])
        questions["questions"][1]["kind"] = questions["questions"][0]["kind"]
        with self.assertRaises(ValueError):
            validate_questions(questions, "1.1")


class RenderedMaterialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="study-materials-test-")
        cls.out = Path(cls.temp.name)
        build_site.build(ROOT, cls.out)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def soup(self, page: str) -> BeautifulSoup:
        return BeautifulSoup((self.out / page).read_text(encoding="utf-8"), "html.parser")

    def test_all_lesson_pages_have_layers_questions_and_claims(self):
        course_map = self.soup("direction-courses.html")
        home = self.soup("index.html")
        by_id = {course["id"]: course for course in self.catalog["courses"]}
        self.assertEqual(len(home.select("[data-branch]")), 6)
        self.assertEqual(len(home.select("[data-preview]")), 54)
        self.assertEqual({a["href"][1:] for a in home.select("[data-topic]")},
                         {node["id"] for node in home.select("[data-preview]")})
        glossary = self.soup("glossary.html")
        for term in glossary.select(".term-card"):
            links = term.select(".term-topics a")
            self.assertTrue(links, term["id"])
            for link in links:
                preview = home.find(id=link["href"].split("#")[1])
                self.assertIsNotNone(preview.find("a", href="glossary.html#" + term["id"]))
        index = (self.out / "search-index.js").read_text(encoding="utf-8")
        for course in self.catalog["courses"]:
            soup = self.soup(course["page"])
            teaching = json.loads((ROOT / course["teaching_source"]).read_text(encoding="utf-8"))
            intro = teaching["starter"]
            starter = soup.select_one(".lesson-starter")
            self.assertIsNotNone(starter, course["id"])
            self.assertEqual(starter.h2.get_text(strip=True), intro["title"])
            self.assertIn(intro["example"], starter.p.get_text())
            backlink = soup.select_one(".lesson-breadcrumb a")["href"]
            preview = home.find(id=backlink.split("#")[1])
            self.assertEqual(preview.select_one(".map-read")["href"], course["page"])
            self.assertEqual(preview.p.get_text(), intro["example"])
            for panel in (starter, preview):
                self.assertEqual([a["href"] for a in panel.select(".map-terms a")],
                                 ["glossary.html#" + key for key in intro["terms"]])
            related = by_id[intro["related"]]
            self.assertNotEqual(related["direction"], course["direction"])
            self.assertEqual(starter.select_one(".topic-neighbors div:last-child a")["href"],
                             related["page"])
            other = preview.select_one("[data-map-related]")["href"][1:]
            self.assertEqual(home.find(id=other).select_one(".map-read")["href"], related["page"])
            self.assertIsNotNone(soup.select_one("details:not([open]) #lesson-check"))
            for answer in soup.select(".question-answer .answer-body, [data-self-check] p"):
                self.assertNotIn(answer.get_text(" ", strip=True), index, course["id"])
            prompt = course_map.select_one(f'[data-course-link][href="{course["page"]}"] ~ .course-prompt')
            self.assertEqual(prompt.get_text(strip=True), intro["title"])
            links = starter.select(".topic-jumps a")[:2]
            self.assertEqual(len(links), 2)
            first_headings = soup.select("#lesson-content h3")[:2]
            self.assertEqual([heading["id"] for heading in first_headings],
                             [link["href"][1:] for link in links], course["id"])
            for link, layer in zip(links, teaching["layers"]):
                target = soup.find("h3", id=link["href"][1:])
                self.assertIsNotNone(target, (course["id"], link["href"]))
                self.assertEqual(target.get_text(strip=True), layer["headings"][0])
            self.assertEqual(len(soup.select(".lesson-layer")), 3, course["id"])
            self.assertEqual(len(soup.select(".lesson-question")), 3, course["id"])
            self.assertGreaterEqual(len(soup.select(".claims-table tbody tr")), 3, course["id"])
            text = soup.get_text(" ", strip=True)
            self.assertNotIn(OLD_GENERIC_QUESTION, text, course["id"])
            self.assertNotIn("本课的分层教学导航尚未配置", text, course["id"])
            self.assertNotIn("本课的自测题库尚未配置", text, course["id"])
            for link in soup.select('.lesson-path a[href^="#"], #lesson-claims a[href^="#"]'):
                self.assertIsNotNone(soup.find(id=link["href"][1:]), (course["id"], link["href"]))

    def test_missing_material_renderers_show_honest_empty_states(self):
        from lesson_render import render_questions, render_teaching_path
        path_html = render_teaching_path({"id": "9.9"}, None, {})
        questions_html = render_questions({"id": "9.9"}, None)
        self.assertIn("本课的分层教学导航尚未配置", path_html)
        self.assertIn("本课的自测题库尚未配置", questions_html)
        self.assertNotIn(OLD_GENERIC_QUESTION, path_html + questions_html)

    def test_choice_questions_reuse_the_site_quiz_contract(self):
        soup = self.soup("direction-segmentation-1-1.html")
        quiz = soup.select_one(".quiz[data-quiz]")
        self.assertIsNotNone(quiz)
        self.assertRegex(quiz["data-answer"], r"^[A-D]$")
        options = quiz.select(".quiz-option[data-choice]")
        self.assertEqual(len(options), 4)
        self.assertIn(quiz["data-answer"], {option["data-choice"] for option in options})
        self.assertTrue(quiz.get("data-explain"))
        self.assertIsNotNone(quiz.select_one(".quiz-feedback"))

    def test_evidence_badges_are_not_all_generic(self):
        soup = self.soup("direction-radiomics-3-1.html")
        badges = {
            item["id"]: item.select_one(".evidence-badge").get_text(" ", strip=True)
            for item in soup.select("#lesson-sources li")
        }
        self.assertEqual(badges["source-s8"], "原文已核")
        self.assertEqual(badges["source-s6"], "题录已核")
        rows = soup.select(".claims-table tbody tr")
        supports = [row.select_one(".evidence-badge").get_text(" ", strip=True) for row in rows]
        self.assertIn("原文已核", supports)
        self.assertIn("题录已核", supports)

    def test_pvp_claim_is_marked_as_constructed(self):
        soup = self.soup("direction-classification-2-1.html")
        text = soup.get_text(" ", strip=True)
        self.assertIn("PPV 随目标人群患病率变化", text)
        row = next(row for row in soup.select(".claims-table tbody tr")
                   if "PPV 随目标人群患病率变化" in row.get_text(" ", strip=True))
        self.assertEqual(row.select_one(".evidence-badge").get_text(" ", strip=True), "教学构造")

    def test_search_index_has_subsection_targets_and_excludes_rewritten_items(self):
        text = (self.out / "search-index.js").read_text(encoding="utf-8")
        index = json.loads(text.split("=", 1)[1].strip().rstrip(";"))
        self.assertGreater(len(index), 500)
        urls = {item["url"] for item in index}
        self.assertIn("direction-classification-2-1.html#section-2-1-1", urls)
        self.assertIn("direction-segmentation-1-1.html#topic-1-5", urls)
        self.assertFalse(any("写死项" in item["title"] for item in index))
        self.assertFalse(any("自测与答案" in item["title"] for item in index))
        self.assertTrue(any(item.get("level") == "subsection" for item in index))

    def test_progress_controls_and_course_map_badges_are_rendered(self):
        lesson = self.soup("direction-segmentation-1-1.html")
        panel = lesson.select_one('[data-course-progress][data-course-id="1.1"]')
        self.assertIsNotNone(panel)
        self.assertEqual(
            {button["data-progress-status"] for button in panel.select("[data-progress-status]")},
            {"in_progress", "completed", "not_started"},
        )
        self.assertIsNotNone(lesson.select_one(".lesson-next"))
        course_map = self.soup("direction-courses.html")
        badge = course_map.select_one('[data-course-progress-badge="1.1"]')
        self.assertIsNotNone(badge)
        self.assertEqual(len(course_map.select(".course-prereq")), 40)
        self.assertEqual(len(course_map.select("[data-course-link]")), 45)
        continue_box = course_map.select_one("[data-continue-learning]")
        self.assertIsNotNone(continue_box)
        self.assertEqual(continue_box.select_one("[data-continue-link]")["href"],
                         "direction-segmentation-1-1.html")
        section = course_map.select_one("#direction-prognosis")
        self.assertRegex(section.get_text(" ", strip=True),
                         r"先修 4\.3\s*,\s*3\.7\s*,\s*4\.1")

    def test_all_lessons_remove_the_old_template_questions(self):
        for course in self.catalog["courses"]:
            soup = self.soup(course["page"])
            self.assertNotIn(OLD_GENERIC_QUESTION, soup.get_text(" ", strip=True), course["id"])


if __name__ == "__main__":
    unittest.main()
