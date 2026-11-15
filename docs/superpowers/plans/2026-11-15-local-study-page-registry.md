# 显式页面注册表 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用声明式页面注册表和课程目录替代根目录 HTML 扫描，使后端与构建器共享同一份公开页面清单。

**Architecture:** `content/site-pages.json` 记录手工维护页面和通用生成页面；`content/courses.json` 提供课程页、方向概览、章节页和目录页。`site_catalog.page_names()` 和 `is_page()` 从这两份 JSON 计算页面集合，`study_store.py` 与 `ai_draft.py` 继续调用 `is_page()`。`build_site.build()` 在渲染前调用 `site_catalog.validate_page_registry()`，检查注册表、课程目录和 `generated_manifest()` 一致。

**Tech Stack:** Python 3.13、标准库 `json`/`pathlib`/`re`、`unittest`、现有 `build_site.py` 和 `course_catalog.py`。

**Spec:** `E:/idea/docs/superpowers/specs/2026-11-15-local-study-architecture-design.md`，阶段 1。

## Global Constraints

- 产品定位是个人本地学习工具；保留 `python server.py`、端口 8766、localhost 限制、SQLite 和现有 API。
- 保留 45 课、73 个 HTML 页面、现有 URL、`is_page()` 行为与 `page_names(root=ROOT)` 调用形式。
- 不读取或改动真实 `data/learning.sqlite3`、`data/ai-config.local.json` 或其他私人配置。
- 不运行 `build_site.py` 默认写盘命令；用 `build_site.py --check` 验证生成一致性。
- 不新增依赖、不联网调用 AI、不启动第二个常驻服务、不推送远程。
- 不改 `server.py`、`study_store.py`、`ai_draft.py`、`lesson_render.py`、`build_navigation.py`、`course_catalog.py`、`content/courses.json`、任何根目录生成 HTML/JS、任何 `docs/research-evidence/` 文件。
- 执行者不创建 Git 提交；主助手验收后按用户偏好做一次本地提交。
- 测试进程用临时 `STUDY_DB`、`STUDY_AI_CONFIG`；本机缺失的外部病例数据仍允许既有 `VolumeTests` 跳过。
-  prose 改动应用 `anti-defensive-writing`；实现决定应用 `stop-that-shit change` 的 Stop Ladder，不扩展范围。

## File Structure

- Create: `content/site-pages.json`：11 个手工页面 + 2 个通用生成页面。
- Modify: `site_catalog.py`：加载注册表和课程目录，提供 `page_names()`、`is_page()`、`validate_page_registry()`。
- Modify: `build_site.py:47`：在 `build()` 中调用注册表一致性校验。
- Modify: `test_site_catalog.py`：新增无 HTML 扫描、注册表覆盖、非法注册表测试。
- Modify: `test_build_site.py`：新增构建清单与注册表一致测试。
- Modify: `AGENTS.md:5`、`docs/course-authoring.md`：记录页面清单的维护位置。

## Interfaces

```python
# site_catalog.py
def page_names(root: Path = ROOT) -> frozenset[str]: ...
def is_page(value: object, pages: Iterable[str] | None = None) -> bool: ...
def validate_page_registry(catalog: dict, generated_files: list[str],
                           root: Path = ROOT) -> frozenset[str]: ...
```

`validate_page_registry()` 返回 `page_names(root)`；发现生成页面未登记、注册表出现生成清单之外的静态页面或课程目录页面缺失时抛 `ValueError`。

---

### Task 1: 建立页面注册表并接入构建校验

**Files:**
- Create: `content/site-pages.json`
- Modify: `site_catalog.py`
- Modify: `build_site.py:47`
- Test: `test_site_catalog.py`
- Test: `test_build_site.py`
- Modify: `AGENTS.md:5`
- Modify: `docs/course-authoring.md`

**Interfaces:**
- Consumes: `build_site.generated_manifest(catalog) -> list[str]`；`course_catalog.load_catalog()`。
- Produces: 上述 `site_catalog` 三个函数，供 `study_store.py`、`ai_draft.py` 和 `build_site.py` 使用。

- [ ] **Step 1: 写注册表内容**

创建 `content/site-pages.json`，内容如下。11 个手工页面对应现有根目录 HTML；`direction-courses.html` 和 `glossary.html` 是不属于单个课程记录的通用生成页面。

```json
{
  "schema_version": 1,
  "static_pages": [
    "direction-classification-topics.html",
    "direction-domain-generalization-topics.html",
    "direction-prognosis-topics.html",
    "direction-radiomics-topics.html",
    "direction-segmentation-topics.html",
    "evolution.html",
    "index.html",
    "library.html",
    "panorama.html",
    "roadmap.html",
    "viewer.html"
  ],
  "generated_pages": [
    "direction-courses.html",
    "glossary.html"
  ]
}
```

- [ ] **Step 2: 先写失败的回归测试**

在 `test_site_catalog.py` 的 `SiteCatalogTests` 中增加以下三个测试，并保留现有 `test_catalog_covers_all_root_html`、`test_accepts_public_pages_and_anchors`、`test_rejects_traversal_unknown_and_non_strings`。

```python
    def test_page_names_uses_declared_registry_without_html_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "content").mkdir()
            for name in ("site-pages.json", "courses.json"):
                (root / "content" / name).write_text(
                    (ROOT / "content" / name).read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
            self.assertEqual(list(root.glob("*.html")), [])
            self.assertEqual(page_names(root), page_names(ROOT))
            self.assertIn("direction-segmentation-1-1.html", page_names(root))
            self.assertIn("viewer.html", page_names(root))

    def test_registry_matches_generated_manifest(self):
        from build_site import generated_manifest
        from course_catalog import load_catalog
        from site_catalog import validate_page_registry

        catalog = load_catalog()
        declared = validate_page_registry(catalog, generated_manifest(catalog), ROOT)
        self.assertEqual(declared, page_names())
        self.assertEqual(declared, {path.name for path in ROOT.glob("*.html")})

    def test_invalid_registry_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "content").mkdir()
            (root / "content" / "courses.json").write_text(
                (ROOT / "content" / "courses.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            registry = json.loads(
                (ROOT / "content" / "site-pages.json").read_text(encoding="utf-8")
            )
            registry["static_pages"].append("../escape.html")
            (root / "content" / "site-pages.json").write_text(
                json.dumps(registry, ensure_ascii=False), encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                page_names(root)
```

在 `test_build_site.py` 的 `BuildTests` 中增加：

```python
    def test_generated_html_is_in_page_registry(self):
        from site_catalog import page_names

        generated_html = {
            name for name in build_site.generated_manifest(self.catalog)
            if name.endswith(".html")
        }
        self.assertTrue(generated_html <= page_names(ROOT))
```

运行：

```powershell
.venv\Scripts\python.exe -B -m unittest test_site_catalog.SiteCatalogTests.test_page_names_uses_declared_registry_without_html_files -v
```

预期：旧实现在空临时目录返回 `frozenset()`，断言失败。另两个新测试会因缺少 `content/site-pages.json` 或 `validate_page_registry` 失败。记录每个新测试的修前失败摘要。

- [ ] **Step 3: 实现 `site_catalog.py`**

用以下实现替换 `site_catalog.py`。`page_names()` 不再调用 `Path.glob("*.html")`；`is_page()` 保留现有路径穿越、锚点和非字符串检查。

```python
"""One shared catalog of public root HTML pages."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = Path("content/site-pages.json")
COURSES_PATH = Path("content/courses.json")
PAGE_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*\.html$")
DIRECTION_PAGE_KEYS = (
    "overview_page", "topics_page", "foundation_page", "appendix_page",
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
    return _page_list(registry, "static_pages"), _page_list(registry, "generated_pages")


def page_names(root: Path = ROOT) -> frozenset[str]:
    root = Path(root)
    static, generated = declared_pages(root)
    catalog = _load_json(root, COURSES_PATH)
    if catalog.get("schema_version") != 1:
        raise ValueError("课程目录 schema_version 必须为 1")
    directions = catalog.get("directions")
    courses = catalog.get("courses")
    if not isinstance(directions, list) or not isinstance(courses, list):
        raise ValueError("课程目录必须包含 directions 与 courses 列表")
    pages = set(static) | set(generated)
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
    return frozenset(pages)


def validate_page_registry(catalog: dict, generated_files: list[str],
                           root: Path = ROOT) -> frozenset[str]:
    pages = page_names(root)
    static, _ = declared_pages(root)
    generated_html = {
        name for name in generated_files if name.endswith(".html")
    }
    expected_catalog_pages = {
        course["page"] for course in catalog["courses"]
    } | {
        direction[key] for direction in catalog["directions"]
        for key in DIRECTION_PAGE_KEYS
    }
    missing = sorted(
        (generated_html | expected_catalog_pages) - pages
    )
    unexpected = sorted(pages - generated_html - static)
    if missing or unexpected:
        raise ValueError(
            f"页面注册表与构建清单不一致: missing={missing}, unexpected={unexpected}"
        )
    return pages


def is_page(value: object, pages: object = None) -> bool:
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
```

- [ ] **Step 4: 接入构建入口**

在 `build_site.py` 顶部加入 `from site_catalog import validate_page_registry`，并在 `build()` 里 `catalog = load_catalog(...)` 之后、`_copy_hand_site(...)` 之前插入：

```python
    validate_page_registry(catalog, generated_manifest(catalog), source_root)
```

`check()` 通过 `build()` 间接执行同一校验。不要修改 `generated_manifest()` 或默认输出目录。

- [ ] **Step 5: 同步维护说明**

在 `AGENTS.md` 的「硬事实」末尾加入：

```markdown
- 公开页面清单由 `content/site-pages.json`（11 个手工页面、2 个通用生成页面）与 `content/courses.json`（课程、方向概览、章节、目录页面）共同确定；`site_catalog.py` 不再扫描根目录 HTML。新增或删除公开页面时先改对应 JSON，再运行 `build_site.py --check`。
```

在 `docs/course-authoring.md` 的「1. 内容源层级」后加入一节：

```markdown
## 1.1 公开页面注册表

手工维护的 11 个页面与 2 个通用生成页面列在 `content/site-pages.json`；课程页、方向概览、章节和目录页面从 `content/courses.json` 派生。`site_catalog.page_names()` 合并两者，笔记、AI 草稿和构建校验使用同一页面集合。新增页面后运行 `.venv/Scripts/python.exe -B build_site.py --check`。
```

保留文档其余内容和全部历史状态说明，不改写证据等级或测试计数。

- [ ] **Step 6: 运行定向回归**

设置临时环境变量后运行：

```powershell
$env:STUDY_DB = Join-Path $env:TEMP 'study-page-registry-test.sqlite3'
$env:STUDY_AI_CONFIG = Join-Path $env:TEMP 'study-page-registry-ai.json'
.venv\Scripts\python.exe -B -m unittest test_site_catalog test_build_site -v
```

预期：全部通过。确认 `test_page_names_uses_declared_registry_without_html_files` 在没有 HTML 的临时目录仍返回 73 个页面。

- [ ] **Step 7: 运行完整验收**

```powershell
.venv\Scripts\python.exe -B build_site.py --check
.venv\Scripts\python.exe -B -m unittest discover -p "test_*.py"
```

预期：`check passed: 64 generated files match`；Python 全量测试通过，既有外部病例测试可跳过 1 项。JS 未改，不重跑 npm 测试。

- [ ] **Step 8: 核对范围并交给主助手**

运行 `git status --short` 和 `git diff --stat`，确认改动文件仅限本任务列出的 7 个文件。最终回复列出修改文件、修前失败摘要、修后测试输出、未提交状态和保留事项。主助手完成独立审查与本地 Git 提交。
