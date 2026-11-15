# 课程目录单一内容源 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `content/courses.json` 驱动课程页、课程地图、搜索索引及五个 topics 页的索引和课程卡片，使修改一门课的标题或摘要只改一处内容源。

**Architecture:** `content/course-cards.json` 保存每门课卡片独有的「特有坑 / 最小复现 / 参考来源」；`content/topic-pages/` 保存五个 topics 页的手工正文，`<!-- course-cards:start -->` / `<!-- course-cards:end -->` 标出生成区域。`lesson_render` 从课程目录与卡片内容生成 `subdir-index` 和 `subdir-grid`，写入输出目录中五个 `direction-*-topics.html`。根目录五个 topics HTML 是纯生成产物。独立的教学说明、对照表和「最容易踩的坑」继续由手工正文维护。

**Tech Stack:** Python 3.13、标准库 `json`/`pathlib`/`html`/`re`/`shutil`、`unittest`、BeautifulSoup、现有 `build_site.py`、`lesson_render.py`、`course_catalog.py` 和 `build_navigation.py`。

**Spec:** `E:/idea/docs/superpowers/specs/2026-11-15-local-study-architecture-design.md`，阶段 2。

## Global Constraints

- 产品定位是个人本地学习工具；保留 Python、SQLite、原生前端、localhost、端口 8766 和双击启动方式。
- 保留 45 课 ID、课程 URL、五个 topics 页 URL、`#sub-1-1`…`#sub-5-9`、`#subdir-details`、73 个公开页面和现有 API。
- `content/courses.json` 仍是课程标题、范围、摘要、页面和顺序的唯一来源；课程正文仍来自 `docs/taxonomy/` 与 `docs/lesson-extras/`。
- 五个 topics 页的导言、对照表、「先记住三件事」「最容易踩的坑」及文档说明保持现有文字与 HTML。
- 课程卡片现有的 45 组「特有坑 / 最小复现 / 参考来源」逐字搬入结构化内容源，不新增或改写医学论断。
- `build_site.py --check` 必须仍通过；根目录生成 HTML 由构建入口重建，执行者不得手工编辑生成后的卡片区域。
- 不读取或改动真实 `data/learning.sqlite3`、`data/ai-config.local.json` 或其他私人配置。
- 测试进程设置临时 `STUDY_DB` 与 `STUDY_AI_CONFIG`；本机缺失的外部病例数据仍允许既有 `VolumeTests` 跳过。
- 不新增依赖、不联网调用 AI、不启动常驻服务、不推送远程、不创建 Git 提交。主助手负责独立验收和本地提交。
- prose 改动应用 `anti-defensive-writing`；实现决定应用 `stop-that-shit change` 的 Stop Ladder，不扩展范围。

## File Structure

- Create: `content/course-cards.json`：45 门课卡片独有字段，键为课程 ID。
- Create: `content/topic-pages/direction-*-topics.html`：五个 topics 页手工正文与生成标记。
- Create: `course_cards.py`：加载并校验卡片内容，提供 `load_course_cards(root) -> dict`、`render_course_cards(catalog, cards, direction_number) -> str`。
- Modify: `lesson_render.py`：移除 `validate_topics()` 对 HTML 卡片的重复比对；新增 `build_topics_page()` 与 `render_topics_sections()`，由 `build_all()` 从 `content/topic-pages/` 生成五个 topics 页。
- Modify: `build_site.py`：`generated_manifest()` 加入五个 `topics_page`。
- Modify: `content/site-pages.json`：五个 topics 页从 `static_pages` 移入 `generated_pages`。
- Modify: `course_catalog.py`：保留现有课程与源稿校验；把 topics 页存在性检查指向 `content/topic-pages/`；删除「课程标题必须匹配源稿章节标题」的重复校验，使只改 `courses.json` 的展示标题能够构建。
- Modify: 五个根目录 `direction-*-topics.html`：作为纯生成产物由构建入口重建。
- Modify: `test_build_site.py`、`test_content_consistency.py`：增加临时内容副本传播测试，并把原有 topics 范围检查改为读取构建输出。
- Modify: `AGENTS.md`、`docs/course-authoring.md`、`docs/research-evidence/README.md`：记录课程卡片内容源、生成区域和新的生成文件数量。

## Interfaces

```python
# course_cards.py
def load_course_cards(root: Path) -> dict[str, dict]: ...
def render_course_cards(catalog: dict, cards: dict[str, dict],
                        direction_number: int) -> str: ...

# lesson_render.py
def render_topics_sections(catalog: dict, cards: dict[str, dict],
                           direction_number: int) -> str: ...
def build_topics_page(direction: dict, catalog: dict, cards: dict[str, dict],
                      source_root: Path, out_root: Path) -> None: ...
```

`render_course_cards()` 输出九张卡片的 HTML；`render_topics_sections()` 输出索引导航和包含九张卡片的 `subdir-grid`；`build_topics_page()` 读取 `source_root / "content" / "topic-pages" / direction["topics_page"]`，替换生成标记，写入 `out_root / direction["topics_page"]`，不回写维护源。

---

### Task 1: 先写能暴露双处维护的回归测试

**Files:**
- Test: `test_build_site.py`
- Test: `test_content_consistency.py`

**Interfaces:**
- Consumes: `build_site.build(source_root, out_root)`、`build_site.check(source_root)`、`course_catalog.load_catalog()`。
- Produces: 阶段 2 的行为验收测试，供 Task 3 实现后运行。

- [ ] **Step 1: 在 `test_build_site.py` 增加临时内容副本测试**

在文件顶部加入 `import shutil`，并在 `BuildTests` 中增加以下两个方法。测试复制构建所需的 `content/`、`docs/`、`templates/`、`assets/`、根 HTML/JS/CSS 和 Python 模块到临时目录；修改临时 `courses.json` 中 `1.1` 的标题、范围和摘要，同时把对应 taxonomy 稿中的 `## 1.1` 标题同步修改，使课程目录仍自洽。随后在临时目录构建，并断言标题同时出现在 topics 卡片、课程页、课程地图和搜索索引中；原项目文件哈希保持不变。

```python
    def test_catalog_title_propagates_to_every_course_view(self):
        with tempfile.TemporaryDirectory(prefix="study-catalog-change-") as temp:
            source = Path(temp)
            for name in ("content", "docs", "templates", "assets"):
                shutil.copytree(ROOT / name, source / name)
            for path in ROOT.iterdir():
                if path.is_file() and path.suffix in (".py", ".html", ".js", ".css"):
                    shutil.copy2(path, source / path.name)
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

    def test_repeated_builds_leave_topic_sources_unchanged(self):
        source_dir = ROOT / "content" / "topic-pages"
        before = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(source_dir.glob("*.html"))
        }
        with tempfile.TemporaryDirectory(prefix="study-repeat-first-") as first, \
                tempfile.TemporaryDirectory(prefix="study-repeat-second-") as second:
            build_site.build(ROOT, Path(first))
            build_site.build(ROOT, Path(second))
            for name in build_site.generated_manifest(self.catalog):
                self.assertEqual((Path(first) / name).read_bytes(),
                                 (Path(second) / name).read_bytes(), name)
        after = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(source_dir.glob("*.html"))
        }
        self.assertEqual(before, after)
```

把现有 `test_topic_cards_still_link_every_lesson` 的读取路径由 `ROOT / direction["topics_page"]` 改为 `self.out / direction["topics_page"]`。保留其断言。

- [ ] **Step 2: 修改 `test_content_consistency.py` 的范围检查读取位置**

把 `test_topics_card_and_generated_lesson_share_the_same_scope` 中读取 topics HTML 的语句改为在临时目录构建一次并读取构建输出；保留原有四段断言文字和 `SCOPE` 常量。用 `build_site.build(ROOT, out)`，在 `tempfile.TemporaryDirectory()` 中检查 `out / "direction-segmentation-topics.html"` 与 `out / "direction-segmentation-1-2.html"`。其余三个检查仍读取 `ROOT` 中的维护源和当前生成页。

- [ ] **Step 3: 记录修前失败**

运行：

```powershell
$env:STUDY_DB = Join-Path $env:TEMP 'study-stage2-test.sqlite3'
$env:STUDY_AI_CONFIG = Join-Path $env:TEMP 'study-stage2-ai.json'
.venv\Scripts\python.exe -B -m unittest test_build_site.BuildTests.test_catalog_title_propagates_to_every_course_view -v
```

预期：构建报 `direction-segmentation-topics.html#sub-1-1: title differs from courses.json`，证明现有 `validate_topics()` 依赖手维护 HTML。再运行新增的 manifest 测试，预期因五个 topics 页未列入生成清单而失败；第三次构建一致性测试预期因 `content/topic-pages/` 尚不存在而失败。记录三条真实失败摘要。

- [ ] **Step 4: 不提交，交给实现者**

这一步只写测试并记录失败；主助手会在提交计划后把 Task 2 与 Task 3 派给实现模型。执行者继续从现有工作树完成实现。

### Task 2: 建立课程卡片结构化内容源

**Files:**
- Create: `content/course-cards.json`
- Create: `course_cards.py`

**Interfaces:**
- Consumes: `course_catalog.courses_for(catalog, direction_number)`。
- Produces: `load_course_cards(root)` 与 `render_course_cards(catalog, cards, direction_number)`。

- [ ] **Step 1: 生成 `content/course-cards.json`**

从当前五个 topics HTML 的 `#subdir-details article.subdir` 提取每课的 `特有坑`、`最小复现` 和 `.subdir-sources .sources a`。使用现有 `.task-backups/course-cards-draft.json` 作为提取结果的核对样本；把其中 `cards` 对象写成 `content/course-cards.json`，格式保持：

```json
{
  "schema_version": 1,
  "cards": {
    "1.1": {
      "pitfall": "……",
      "reproduction": "……",
      "sources": [
        {"label": "[S1]", "href": "direction-segmentation.html#ref-s1"}
      ]
    }
  }
}
```

确认恰好 45 个课程 ID，且每个条目的文本与当前 HTML 去掉标签后的文本完全一致。`href` 保持当前值，`label` 保持 `[S#]`。不要改写任何医学内容、数字或来源顺序。

- [ ] **Step 2: 实现 `course_cards.py`**

模块校验 schema、45 个键、三个非空文本字段、来源列表非空及每项 `label` / `href` 合法。`render_course_cards()` 从 `courses_for(catalog, direction_number)` 读取标题、ID、范围、摘要与页面，生成九张卡片。HTML 结构、文字、换行与当前 topics 页卡片逐字一致；文本用 `html.escape(..., quote=False)`，链接的 `href` 用 `html.escape(..., quote=True)`。锚点格式为 `sub-<id 中的点替换为连字符>`，CTA 为 `完整学习 <id> →`。

- [ ] **Step 3: 用现有 HTML 校验生成卡片**

在临时 Python 检查中调用 `render_course_cards()`，把九张卡片的拼接结果与当前五个 topics 页中对应的九个 `<article class="subdir">…</article>` 字符串比较。五个方向共 45 张卡片必须全部一致。检查脚本放 `.task-backups/`，不加入 Git。

### Task 3: 把 topics 页接入统一构建

**Files:**
- Modify: `lesson_render.py`
- Modify: `build_site.py`
- Modify: `content/site-pages.json`
- Modify: `course_catalog.py`
- Create: 五个 `content/topic-pages/direction-*-topics.html`
- Modify: 五个根目录 `direction-*-topics.html`

**Interfaces:**
- Consumes: `course_cards.load_course_cards()`、`course_cards.render_course_cards()`、`course_catalog.load_catalog()`、`build_site.generated_manifest()`。
- Produces: `lesson_render.render_topics_sections()`、`lesson_render.build_topics_page()` 及五个生成 topics 页。

- [ ] **Step 1: 把五个 topics 页手工正文移入 `content/topic-pages/`**

把当前根目录五个 `direction-*-topics.html` 复制到 `content/topic-pages/`。在每个维护源的 `<section id="subdir-details" class="deep-lesson">` 内，保留 `<div class="section-head">…</div>`，把其后的 `<nav class="subdir-index">…</nav>` 与 `<div class="subdir-grid">…</div>` 替换为：

```html
<!-- course-cards:start -->
<!-- course-cards:end -->
```

页面其余字节保持原样。五个维护源中每对标记恰好出现一次，且顺序正确。根目录五个 topics HTML 保持当前生成状态，直到 Task 4 重建。

- [ ] **Step 2: 实现 `lesson_render.render_topics_sections()`**

生成 `<nav class="subdir-index" aria-label="细分方向索引">` 和 `<div class="subdir-grid">`。索引的九个链接从课程目录的 `id` 与 `title` 生成，锚点从 ID 派生，文字格式为 `<id> <title>`。卡片调用 `render_course_cards()`。输出与当前五个页面的索引 HTML 和卡片 HTML 保持一致。

- [ ] **Step 3: 实现 `lesson_render.build_topics_page()`**

读取 `source_root / "content" / "topic-pages" / direction["topics_page"]`，用正则把 `<!-- course-cards:start -->[\s\S]*?<!-- course-cards:end -->` 替换为内容由 `render_topics_sections()` 生成的区块。标记缺失、重复或顺序错误时抛 `ValueError`。结果写入 `out_root / direction["topics_page"]`。构建不得回写 `source_root`；输出中不保留生成标记。

- [ ] **Step 4: 修改 `build_all()`**

在 `lesson_render.build_all()` 中加载 `load_course_cards(source_root)`，删除 `validate_topics(catalog, source_root)` 调用及函数定义，遍历五个方向调用 `build_topics_page()`。其余课程页、章节页、课程地图生成流程保持不变。

- [ ] **Step 5: 更新构建清单与页面注册表**

在 `build_site.generated_manifest()` 中把每个方向的 `topics_page` 加入返回列表；在 `content/site-pages.json` 中把五个 topics 页从 `static_pages` 移到 `generated_pages`。`static_pages` 剩 6 项，`generated_pages` 共 7 项，公开页面总数仍为 73。

- [ ] **Step 6: 解除课程展示标题与源稿章节标题的重复绑定**

在 `course_catalog.validate_catalog()` 中把 `(root / direction["topics_page"]).is_file()` 改为 `(root / "content" / "topic-pages" / direction["topics_page"]).is_file()`，错误信息给出新路径。删除 `_manuscript_sections()`、`title_key()` 以及读取五份 manuscript 来比较标题的代码块。保留课程 ID、`body_section`、课程记录数量、正文文件存在性、额外教学文件和所有其他字段校验。`normalize_title()` 保留，供现有标题规范化检查使用。

- [ ] **Step 7: 同步维护文档**

在 `AGENTS.md` 的「课程构建与内容源」段加入：

```markdown
- 五个 topics 页的课程索引和九张课程卡片由 `content/courses.json` 与 `content/course-cards.json` 生成；`content/topic-pages/direction-*-topics.html` 中只手工维护导言、对照表和其他教学说明。改课程标题、范围或摘要后重建即可，不用同步修改卡片 HTML。
```

在 `docs/course-authoring.md` 的「1. 内容源层级」后加入：

```markdown
## 1.2 课程目录与 topics 页

`content/courses.json` 决定课程标题、范围、摘要、页面、顺序及课程页、课程地图、搜索索引中的课程名。`content/course-cards.json` 保存每门课卡片独有的「特有坑 / 最小复现 / 参考来源」。`content/topic-pages/` 中五个 topics 页的 `course-cards:start` / `course-cards:end` 标记之间是生成区域；标记之外保留各页手工维护的教学说明。构建从维护源生成根目录五个 `direction-*-topics.html`，因此修改课程元数据后运行 `.venv/Scripts/python.exe -B build_site.py --check`。
```

把 `AGENTS.md` 中「不要手改生成的 64 个页面」改为「不要手改生成的 69 个页面」；把 `AGENTS.md`、`docs/course-authoring.md` 和 `docs/research-evidence/README.md` 中 `64 generated files match` 或「64 个生成文件一致」改为 69；把 `AGENTS.md` 与 `docs/course-authoring.md` 中「11 个手工页面 + 2 个通用生成页面」改为「6 个手工页面 + 7 个通用生成页面」。其余内容保持原样，不改写证据等级、测试计数或历史状态。

### Task 4: 重建生成页并完成验收

**Files:**
- Modify: 69 个根目录生成文件（64 个原生成文件 + 5 个 topics 页）
- Test: `test_build_site.py`、`test_content_consistency.py`

**Interfaces:**
- Consumes: Task 1 的回归测试与 Task 3 的构建入口。
- Produces: 与本阶段实现一致的生成页和完整验收输出。

- [ ] **Step 1: 重建根目录生成页**

运行：

```powershell
.venv\Scripts\python.exe -B build_site.py --out E:\idea\medical-imaging-learning
```

预期：`Built 45 lessons, 10 chapter pages, 1 course map, 865 search destinations`。确认五个根目录 topics 页包含完整课程卡片，五个 `content/topic-pages/` 维护源仍保留生成标记和手工教学说明。

- [ ] **Step 2: 运行定向回归**

运行：

```powershell
.venv\Scripts\python.exe -B -m unittest test_build_site test_content_consistency test_direction_lessons test_site_catalog -v
```

预期全部通过；记录测试项数和跳过项。

- [ ] **Step 3: 运行完整验收**

运行：

```powershell
.venv\Scripts\python.exe -B build_site.py --check
.venv\Scripts\python.exe -B -m unittest discover -p "test_*.py"
```

预期：`check passed: 69 generated files match`；Python 全量测试通过，既有外部病例测试可跳过 1 项。JS 未改，不重跑 npm 测试。

- [ ] **Step 4: 审计链接、卡片与内容边界**

运行 `check_subdirs.py`，预期 `5/5 页通过`。再检查 73 个 HTML 页面中的本地链接与锚点，预期 0 失败。确认 `content/course-cards.json` 中 45 条内容与实现前 HTML 的文本、来源顺序一致，且 `git diff --check` 通过。

- [ ] **Step 5: 核对范围并交给主助手**

运行 `git status --short` 和 `git diff --stat`。最终回复列出修改文件、修前失败摘要、修后测试输出、生成文件数量、未提交状态。主助手完成独立审查与本地 Git 提交。

## Self-Review

- **Spec coverage:** Task 2 建立卡片独有内容源；Task 3 让课程目录从独立维护源生成索引和卡片；Task 1 证明标题传播及重复构建稳定；Task 4 验证构建与页面兼容。
- **Placeholder scan:** 计划中的具体提取数据来自 `.task-backups/course-cards-draft.json`，实现代码用已列明的字段、函数和 HTML 结构；没有留待猜测的接口。
- **Type consistency:** `load_course_cards(root)` 返回按课程 ID 索引的字典；`render_course_cards()`、`render_topics_sections()` 和 `build_topics_page()` 均接收 `catalog` 与 `cards` 的同一类型。
