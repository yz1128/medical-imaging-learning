"""Load and validate the author-maintained course catalog."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "content" / "courses.json"
PAGE_PATTERN = re.compile(r"^direction-[a-z0-9-]+-\d-\d\.html$")
SUMMARY_KEYS = ("position", "metrics", "implementation")


def normalize_title(text: str) -> str:
    text = text.replace("**", "").strip()
    return re.sub(r"^子方向[一二三四五六七八九十]+[：:]\s*", "", text).strip()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load_catalog(path: Path = CATALOG, root: Path = ROOT) -> dict:
    catalog, _ = load_catalog_with_sources(path, root)
    return catalog


def load_catalog_with_sources(path: Path, root: Path) -> tuple[dict, dict[int, str]]:
    """Read and validate the catalog and return the manuscripts used for validation."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取课程目录 {path}: {exc}") from exc
    return data, _validate_catalog(data, root)


def validate_catalog(data: dict, root: Path = ROOT) -> dict:
    _validate_catalog(data, root)
    return data


def _validate_catalog(data: dict, root: Path) -> dict[int, str]:
    _require(isinstance(data, dict), "课程目录必须是 JSON 对象")
    _require(data.get("schema_version") == 1, "课程目录 schema_version 必须为 1")
    directions = data.get("directions")
    courses = data.get("courses")
    _require(isinstance(directions, list) and len(directions) == 5,
             "课程目录必须声明五个方向")
    _require(isinstance(courses, list) and len(courses) == 45,
             "课程目录必须包含 45 门课程")

    direction_by_number = {}
    slugs = set()
    for direction in directions:
        _require(isinstance(direction, dict), "方向记录必须是对象")
        number = direction.get("number")
        _require(isinstance(number, int) and 1 <= number <= 5, f"非法方向编号: {number!r}")
        _require(number not in direction_by_number, f"重复方向编号: {number}")
        slug = direction.get("slug")
        _require(isinstance(slug, str) and re.fullmatch(r"[a-z][a-z0-9-]*", slug),
                 f"非法方向 slug: {slug!r}")
        _require(slug not in slugs, f"重复方向 slug: {slug}")
        slugs.add(slug)
        for key in ("name", "source", "overview_page", "topics_page",
                    "foundation_page", "appendix_page"):
            _require(isinstance(direction.get(key), str) and direction[key].strip(),
                     f"方向 {number} 缺少 {key}")
        _require((root / direction["source"]).is_file(),
                 f"方向 {number} 的源稿不存在: {direction['source']}")
        overview_source = root / "pages" / direction["overview_page"]
        _require(overview_source.is_file(),
                 f"方向 {number} 的概览维护源不存在: {overview_source}")
        topics_source = root / "content" / "topic-pages" / direction["topics_page"]
        _require(topics_source.is_file(),
                 f"方向 {number} 的九课目录维护源不存在: {topics_source}")
        direction_by_number[number] = direction

    seen_ids = set()
    orders = {number: set() for number in direction_by_number}
    pages = set()
    manuscripts = {
        number: (root / direction["source"]).read_text(encoding="utf-8")
        for number, direction in direction_by_number.items()
    }
    sections = {
        number: set(re.findall(rf"(?m)^## ({number}\.[1-9]) ", text))
        for number, text in manuscripts.items()
    }
    for course in courses:
        _require(isinstance(course, dict), "课程记录必须是对象")
        course_id = course.get("id")
        _require(isinstance(course_id, str) and re.fullmatch(r"[1-5]\.[1-9]", course_id),
                 f"非法课程 ID: {course_id!r}")
        _require(course_id not in seen_ids, f"重复课程 ID: {course_id}")
        seen_ids.add(course_id)
        number = int(course_id.split(".", 1)[0])
        _require(number in direction_by_number, f"{course_id} 的方向不存在")
        _require(course.get("direction") == direction_by_number[number]["slug"],
                 f"{course_id} 的 direction 与方向编号不一致")
        _require(course.get("direction_number") == number,
                 f"{course_id} 的 direction_number 不一致")
        _require(course.get("direction_name") == direction_by_number[number]["name"],
                 f"{course_id} 的 direction_name 不一致")
        order = course.get("order")
        _require(isinstance(order, int) and 1 <= order <= 9, f"{course_id} 的 order 非法")
        _require(order not in orders[number], f"方向 {number} 的 order 重复: {order}")
        orders[number].add(order)
        _require(course_id == f"{number}.{order}",
                 f"{course_id} 必须与方向编号和顺序一致")
        page = course.get("page")
        _require(isinstance(page, str) and PAGE_PATTERN.fullmatch(page),
                 f"{course_id} 的 page 非法: {page!r}")
        _require(page not in pages, f"重复课程页面: {page}")
        pages.add(page)
        for key in ("title", "scope"):
            _require(isinstance(course.get(key), str) and course[key].strip(),
                     f"{course_id} 缺少 {key}")
            _require("<" not in course[key] and ">" not in course[key],
                     f"{course_id} 的 {key} 必须是纯文本")
        _require(course["title"] == normalize_title(course["title"]),
                 f"{course_id} 的标题未规范化: {course['title']!r}")
        summary = course.get("summary")
        _require(isinstance(summary, dict), f"{course_id} 缺少 summary")
        for key in SUMMARY_KEYS:
            _require(isinstance(summary.get(key), str) and summary[key].strip(),
                     f"{course_id} 的 summary.{key} 为空")
            _require("<" not in summary[key] and ">" not in summary[key],
                     f"{course_id} 的 summary.{key} 必须是纯文本")
        body_source = course.get("body_source")
        _require(body_source == direction_by_number[number]["source"],
                 f"{course_id} 的 body_source 必须与方向源稿一致")
        section = course.get("body_section")
        _require(section == course_id, f"{course_id} 的 body_section 必须等于课程 ID")
        _require(section in sections[number], f"源稿缺少 {course_id} 章节")
        extra = course.get("extra_source")
        _require(extra is None or (isinstance(extra, str) and (root / extra).is_file()),
                 f"{course_id} 的 extra_source 不存在: {extra!r}")
        prerequisites = course.get("prerequisites")
        _require(isinstance(prerequisites, list), f"{course_id} 的 prerequisites 必须是列表")
        _require(all(isinstance(item, str) and re.fullmatch(r"[1-5]\.[1-9]", item)
                     for item in prerequisites),
                 f"{course_id} 的 prerequisites 含非法课程 ID")
        _require(course_id not in prerequisites, f"{course_id} 不能依赖自身")

    for number, direction in direction_by_number.items():
        _require(orders[number] == set(range(1, 10)),
                 f"方向 {number} 必须覆盖 1–9 课")
    return manuscripts


def course_index(data: dict) -> dict[str, dict]:
    return {course["id"]: course for course in data["courses"]}


def courses_for(data: dict, direction_number: int) -> list[dict]:
    return sorted(
        (course for course in data["courses"]
         if course["direction_number"] == direction_number),
        key=lambda course: course["order"],
    )
