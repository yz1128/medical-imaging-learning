"""One shared catalog of public root HTML pages."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = Path("content/site-pages.json")
COURSES_PATH = Path("content/courses.json")
PAGE_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*\.html$")
DIRECTION_PAGE_KEYS = (
    "overview_page",
    "topics_page",
    "foundation_page",
    "appendix_page",
)


def _load_json(root: Path, relative: Path) -> dict:
    try:
        data = json.loads((root / relative).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取页面注册表 {relative}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"页面注册表 {relative} 必须是 JSON 对象")
    return data


def _page_list(data: dict, key: str) -> frozenset[str]:
    items = data.get(key)
    if not isinstance(items, list) or not items or not all(
        isinstance(name, str) and PAGE_NAME_PATTERN.fullmatch(name)
        for name in items
    ):
        raise ValueError(f"页面注册表 {key} 必须是非空合法页面名列表")
    if len(set(items)) != len(items):
        raise ValueError(f"页面注册表 {key} 含重复页面")
    return frozenset(items)


def declared_pages(root: Path = ROOT) -> tuple[frozenset[str], frozenset[str]]:
    root = Path(root)
    registry = _load_json(root, REGISTRY_PATH)
    if registry.get("schema_version") != 1:
        raise ValueError("页面注册表 schema_version 必须为 1")
    return _page_list(registry, "static_pages"), _page_list(
        registry, "generated_pages"
    )


def course_ids(root: Path = ROOT) -> frozenset[str]:
    catalog = _load_json(Path(root), COURSES_PATH)
    if catalog.get("schema_version") != 1 or not isinstance(catalog.get("courses"), list):
        raise ValueError("课程目录格式无效")
    ids = [record.get("id") if isinstance(record, dict) else None for record in catalog["courses"]]
    if not all(isinstance(key, str) and key for key in ids) or len(set(ids)) != len(ids):
        raise ValueError("课程编号缺失或重复")
    return frozenset(ids)


def page_names(root: Path = ROOT) -> frozenset[str]:
    """Return public pages declared by the registry and course catalog."""
    root = Path(root)
    static, generated = declared_pages(root)
    return static | generated | _catalog_pages(_load_json(root, COURSES_PATH))


def _catalog_pages(catalog: dict) -> set[str]:
    if catalog.get("schema_version") != 1:
        raise ValueError("课程目录 schema_version 必须为 1")
    directions = catalog.get("directions")
    courses = catalog.get("courses")
    if not isinstance(directions, list) or not isinstance(courses, list):
        raise ValueError("课程目录必须包含 directions 与 courses 列表")
    pages = set()
    for direction in directions:
        if not isinstance(direction, dict):
            raise ValueError("课程目录方向记录必须是对象")
        for key in DIRECTION_PAGE_KEYS:
            name = direction.get(key)
            if not isinstance(name, str) or not PAGE_NAME_PATTERN.fullmatch(name):
                raise ValueError(f"方向页面名无效: {name!r}")
            pages.add(name)
    for course in courses:
        if not isinstance(course, dict):
            raise ValueError("课程目录课程记录必须是对象")
        name = course.get("page")
        if not isinstance(name, str) or not PAGE_NAME_PATTERN.fullmatch(name):
            raise ValueError(f"课程页面名无效: {name!r}")
        pages.add(name)
    return pages


def validate_page_registry(
    catalog: dict,
    generated_files: list[str],
    root: Path = ROOT,
) -> frozenset[str]:
    """Require catalog, build manifest, and declared pages to agree."""
    registered_pages = _catalog_pages(_load_json(Path(root), COURSES_PATH))
    supplied_pages = _catalog_pages(catalog)
    if supplied_pages != registered_pages:
        raise ValueError(
            f"页面注册表与构建清单不一致: missing={sorted(supplied_pages - registered_pages)}, "
            f"unexpected={sorted(registered_pages - supplied_pages)}"
        )
    return validate_generated_pages(catalog, generated_files, declared_pages(root))


def validate_generated_pages(
    catalog: dict,
    generated_files: list[str],
    registry: tuple[frozenset[str], frozenset[str]],
) -> frozenset[str]:
    """Check a manifest against the catalog and page lists from the same build."""
    static, generated = registry
    pages = static | generated | _catalog_pages(catalog)
    generated_html = {
        name for name in generated_files if name.endswith(".html")
    }
    missing = sorted(generated_html - pages)
    unexpected = sorted(pages - generated_html - static)
    if missing or unexpected:
        raise ValueError(
            f"页面注册表与构建清单不一致: missing={missing}, unexpected={unexpected}"
        )
    return pages


def is_page(value: object, pages: Iterable[str] | None = None) -> bool:
    """Validate a public page name, optionally followed by an anchor."""
    if not isinstance(value, str):
        return False
    value = value.strip()
    if not value:
        return False
    page = value.split("#", 1)[0]
    if not page or page != Path(page).name or page in (".", "..") or page.startswith("."):
        return False
    if "/" in page or "\\" in page or ":" in page:
        return False
    if pages is None:
        pages = page_names()
    return page in pages
