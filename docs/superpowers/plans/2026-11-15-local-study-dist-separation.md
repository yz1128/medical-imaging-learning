# 页面维护源与 `dist/` 分离 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让维护源、浏览器静态资源和生成站点各有明确目录；`build_site.py` 生成完整 `dist/`，`server.py` 只公开 `dist/`，启动脚本继续用原命令打开本地学习站。

**Architecture:** `pages/` 保存手工维护 HTML 与方向概览源，`static/` 保存 CSS、浏览器 JS、图片和术语图数据，`content/`、`docs/`、`templates/` 继续保存结构化内容与模板。`build_site.py` 从这些维护源构建到临时目录，再原子替换 `dist/`；`server.py` 的静态目录固定为 `dist/`。根目录不再保存公开网站文件。`dist/` 由构建生成，加入 `.gitignore`，不作为维护源提交。

**Tech Stack:** Python 3.13、标准库 `pathlib`/`shutil`/`tempfile`/`filecmp`/`unittest`、`http.server`、BeautifulSoup、现有 `lesson_render.py`、`build_navigation.py`、`site_catalog.py` 与 PowerShell 启动脚本。

**Spec:** `E:/idea/docs/superpowers/specs/2026-11-15-local-study-architecture-design.md`，阶段 3。

## Global Constraints

- 产品定位是个人本地学习工具；保留 `python server.py`、`start-study.ps1`、`启动学习站.cmd`、端口 8766、localhost 限制、SQLite 与现有 API。
- 保留 45 课 ID、73 个公开页面、所有相对 URL 和锚点、865 条搜索目的地、课程代码示例、笔记、进度、AI 配置、备份恢复与影像浏览功能。
- 阶段 3 只整理页面和资源位置；不改课程元数据、课程正文、证据台账、卡片内容和医学论断。
- 维护源与生成产物分开：手工 HTML 在 `pages/`，静态资源在 `static/`，输出在 `dist/`。根目录不再保留公开 HTML/JS/CSS/JSON。
- 构建不修改 `pages/`、`static/`、`content/`、`docs/`、`templates/` 或 `data/`；`--check` 比较临时构建与当前 `dist/`。
- `server.py` 只从 `dist/` 提供静态文件；`content/`、`docs/`、`data/`、`*.py`、`.git/` 和 `dist/` 之外的任何路径都不可通过 HTTP 读取。
- 不读取或改动真实 `data/learning.sqlite3`、`data/ai-config.local.json` 或其他私人配置。测试进程设置临时 `STUDY_DB`、`STUDY_AI_CONFIG`；本机缺失的外部病例数据仍允许既有 `VolumeTests` 跳过。
- 不新增依赖、不联网调用 AI、不启动第二个常驻服务、不推送远程、不创建 Git 提交。主助手负责独立验收和本地提交。
- prose 改动应用 `anti-defensive-writing`；实现决定应用 `stop-that-shit change` 的 Stop Ladder，不扩展范围。

## File Structure

- Create: `pages/`：6 个手工页面、5 个方向概览页、术语词典源 `glossary-source.html`。
- Create: `static/`：根目录 CSS/JS/JSON 与现有 `assets/` 内容。
- Create: `dist/`：构建产生的完整公开网站，加入 `.gitignore`。
- Modify: `build_site.py`：读取新维护源，复制静态资源，渲染到 `dist/`，提供 `--check`；默认输出改成 `dist/`。
- Modify: `lesson_render.py`：方向概览从 `pages/` 读取；其他生成内容照常写入输出根目录。
- Modify: `course_catalog.py`：方向概览源文件检查改为 `pages/` 下对应路径。
- Modify: `server.py`：静态根目录改为 `dist/`，路径校验相对 `dist/`。
- Modify: `start-study.ps1`：服务启动前检查 `dist/index.html`，缺失时执行一次 `build_site.py`。
- Modify: `test_build_site.py`、`test_content_consistency.py`、`test_direction_lessons.py`、`test_site_catalog.py`、`check_subdirs.py`：测试读取 `dist/`，并覆盖空目录构建、源文件哈希、两次构建和静态目录限制。
- Modify: `AGENTS.md`、`docs/course-authoring.md`、`学习库使用说明.md`：记录新目录、构建命令和启动方式。
- Delete: 根目录全部公开 HTML、CSS、浏览器 JS、`glossary-graph.json` 与 `assets/`；Python 源码、文档、测试、模板和内容源保留。

## Interfaces

```python
# build_site.py
SOURCE_DIRS = ("content", "docs", "templates")
PAGES_DIR = Path("pages")
STATIC_DIR = Path("static")
DIST_DIR = Path("dist")

def build(source_root: Path = ROOT, out_root: Path = ROOT / "dist") -> dict[str, int]: ...
def check(source_root: Path = ROOT) -> int: ...
def _copy_site_sources(source_root: Path, out_root: Path) -> None: ...

# server.py
SITE_ROOT = ROOT / "dist"
```

`build()` 先校验源文件，渲染页面，再把 `static/` 内容写入输出，最后运行导航和索引生成。`check()` 在临时目录完整构建，比较 69 个生成文件、静态文件、`assets/` 与 `dist/` 是否一致。

---

### Task 1: 先写能暴露目录耦合的回归测试

**Files:**
- Test: `test_build_site.py`
- Test: `test_site_catalog.py`
- Test: `test_study.py`

**Interfaces:**
- Consumes: `build_site.build(source_root, out_root)`、`build_site.check(source_root)`、`server.Handler`、`site_catalog.page_names()`。
- Produces: 阶段 3 的行为验收测试，供后续任务实现后运行。

- [ ] **Step 1: 在 `test_build_site.py` 增加目录隔离测试**

把 `BuildTests.setUpClass()` 中 `build_site.build(ROOT, cls.out)` 保留，用于独立临时输出；把 `test_check_passes_after_root_build()` 改为 `self.assertEqual(build_site.check(ROOT), 0)`，语义改为与 `dist/` 比较。增加以下测试：

```python
    def test_build_from_empty_output_creates_the_whole_site(self):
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
            path for directory in ("pages", "static", "content", "docs", "templates")
            for path in (ROOT / directory).rglob("*")
            if path.is_file()
        ]
        before = {path.relative_to(ROOT): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in source_files}
        with tempfile.TemporaryDirectory(prefix="study-dist-sources-") as temp:
            build_site.build(ROOT, Path(temp))
        after = {path.relative_to(ROOT): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in source_files}
        self.assertEqual(before, after)
```

把 `test_catalog_title_propagates_to_every_course_view()` 中复制的目录列表由 `("content", "docs", "templates", "assets")` 改为 `("content", "docs", "templates", "pages", "static")`，并删除复制根目录 `.html/.js/.css` 的循环。`test_two_builds_are_byte_identical()` 继续用 `build_site.build(ROOT, first/second)`，并增加对 `style.css`、`app.js` 和 `assets/dice.png` 的逐字节比较。

- [ ] **Step 2: 更新页面清单与一致性测试**

`test_site_catalog.py` 中所有读取 `ROOT.glob("*.html")` 的断言改为 `ROOT / "dist"` 下 HTML 文件；临时目录测试继续只复制 `content/` 下两个 JSON。`test_content_consistency.py` 中读取当前生成页的四个位置改为 `ROOT / "dist" / name`；`test_direction_lessons.py` 中读取生成页和 `ROOT.glob("direction-*.html")` 的位置改为 `ROOT / "dist"`。`check_subdirs.py` 的 `ROOT` 改为项目根下 `dist/`，保留现有五个文件名与检查逻辑。

- [ ] **Step 3: 在 `test_study.py` 增加静态目录限制测试**

在 `StudyTests` 中增加：

```python
    def test_static_server_only_exposes_dist(self):
        import server
        httpd, thread = start_test_server(self.path, Path(self.temp.name))
        try:
            conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
            conn.request('GET', '/index.html')
            response = conn.getresponse()
            body = response.read()
            conn.close()
            self.assertEqual(response.status, 200)
            self.assertIn(b'医学影像学习地图', body)
            for path in ('/server.py', '/content/courses.json',
                         '/docs/taxonomy/01-spatial.md', '/data/learning.sqlite3'):
                conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
                conn.request('GET', path)
                response = conn.getresponse()
                response.read()
                conn.close()
                self.assertEqual(response.status, 404, path)
        finally:
            stop_test_server(httpd, thread)
```

此测试依赖仓库中的 `dist/index.html`；Task 3 会由构建生成。保留 `GET /api/health`、笔记、进度和影像等接口测试。

- [ ] **Step 4: 记录修前失败**

运行：

```powershell
$env:STUDY_DB = Join-Path $env:TEMP 'study-stage3-test.sqlite3'
$env:STUDY_AI_CONFIG = Join-Path $env:TEMP 'study-stage3-ai.json'
.venv\Scripts\python.exe -B -m unittest test_build_site.BuildTests.test_build_from_empty_output_creates_the_whole_site -v
```

预期：因 `pages/`、`static/` 和 `dist/` 尚不存在而失败。运行 `test_static_server_only_exposes_dist`，预期 `/index.html` 正常但 `/server.py` 返回 200，证明当前服务把整个仓库作为静态根目录。记录两条真实失败摘要。

### Task 2: 迁移维护源并改造构建入口

**Files:**
- Create: `pages/`、`static/`
- Modify: `build_site.py`、`lesson_render.py`、`course_catalog.py`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: `course_catalog.load_catalog()`、`lesson_render.build_all()`、`build_navigation.build_all()`、`site_catalog.validate_page_registry()`。
- Produces: 可从空输出目录生成完整网站的 `build_site.build()` 与一致性检查 `build_site.check()`。

- [ ] **Step 1: 建立 `pages/` 维护源**

把根目录 6 个 `static_pages` 和 5 个 `overview_page` 复制到 `pages/`，保持文件名与字节内容。把当前 `glossary.html` 复制为 `pages/glossary-source.html`；构建读取该源，输出目录中仍叫 `glossary.html`。方向概览源从 `pages/<overview_page>` 读取。不要复制任何课程页、章节页、topics 生成页、课程地图或搜索/术语数据文件。

- [ ] **Step 2: 建立 `static/` 维护源**

把根目录 `app.js`、`learning.js`、`library.js`、`viewer.js`、`glossary-graph.js`、`style.css`、`learning.css`、`viewer.css`、`glossary-graph.css`、`glossary-graph.json` 和整个 `assets/` 目录复制到 `static/`。保留 `assets/` 子目录名，页面中的 `assets/...` 相对 URL 不改。不要复制 `search-index.js` 或 `glossary-data.js`，它们由构建生成。

- [ ] **Step 3: 改造 `build_site._copy_site_sources()`**

替换原 `_copy_hand_site()`。函数按以下顺序写入 `out_root`：先复制 `pages/` 下所有文件，再复制 `static/` 下所有文件与 `assets/` 子目录，最后调用课程渲染。构建到独立临时输出时不得从仓库根目录复制 HTML/JS/CSS。`source_root == out_root` 不再作为特殊分支；阶段 3 禁止这种调用，若出现则抛 `ValueError`。

- [ ] **Step 4: 改方向概览与目录校验的源路径**

`lesson_render.update_overview()` 从 `source_root / "pages" / direction["overview_page"]` 读取，仍写入 `out_root / direction["overview_page"]`。`course_catalog.validate_catalog()` 增加对每个方向概览维护源 `root / "pages" / direction["overview_page"]` 的存在性检查，错误信息给出该路径。`build_site._copy_site_sources()` 把 `pages/glossary-source.html` 复制为 `out_root / "glossary.html"`，并在 `build_navigation.build_all()` 前删除输出目录中的 `glossary-source.html`，避免把维护源文件名公开。其余校验保持原样。

- [ ] **Step 5: 改默认输出与 `--check`**

`build_site.build()` 默认 `out_root=ROOT / "dist"`；`main()` 的 `--out` 默认值同步改为 `ROOT / "dist"`。`check()` 在临时目录构建后，比较 `generated_manifest(catalog)`、`pages/`、`static/` 中的文件与 `dist/` 对应内容；缺文件或字节不同则列出文件名并返回 1。成功时输出 `check passed: 69 generated files match`，该消息中的数字仍只计生成清单，静态文件另在完整比较中覆盖。构建在临时目录完成后再替换 `dist/`，替换时先删除旧 `dist/`，再移动临时目录；失败保留旧产物。

- [ ] **Step 6: 更新 `.gitignore`**

加入 `dist/`。保留 `data/`、`.venv/`、`__pycache__/`、`.task-backups/`、`drafts/_audit.pkl`、日志和 `tests/js/node_modules/`。不要把 `pages/` 或 `static/` 加入忽略。

### Task 3: 让本地服务与启动器使用 `dist/`

**Files:**
- Modify: `server.py`
- Modify: `start-study.ps1`
- Modify: `学习库使用说明.md`

**Interfaces:**
- Consumes: `ROOT / "dist"`。
- Produces: 只公开 `dist/` 的 `Handler`，以及自动补齐产物的双击启动流程。

- [ ] **Step 1: 改 `server.py` 的静态根目录**

定义 `SITE_ROOT = ROOT / "dist"`，`Handler.__init__()` 传入 `directory=str(SITE_ROOT)`。`do_GET()` 中所有路径校验改用 `SITE_ROOT`；根目录 `/` 映射到 `SITE_ROOT / "index.html"`。保留 Host、Origin、写请求标识、请求体大小、API 路由和响应头逻辑。删除 `data_dir` 在静态根目录下的特判，改为统一要求目标在 `SITE_ROOT` 内且后缀属于允许列表。`start_test_server()` 临时服务的静态根目录仍为项目 `dist/`，测试不得创建或修改真实数据库。

- [ ] **Step 2: 改启动脚本**

在 `start-study.ps1` 检查服务健康之前，检查 `Join-Path $studyRoot 'dist\index.html'`；缺失时用前面选定的 `.venv` Python 执行 `Join-Path $studyRoot 'build_site.py'`，工作目录设为 `$studyRoot`，等待退出码 0 后再继续。保留现有隐藏窗口、日志重定向、25 次健康检查和浏览器打开逻辑。不要改端口或启动文件名。

- [ ] **Step 3: 更新使用说明**

在 `学习库使用说明.md` 开头说明：双击启动器会检查 `dist/`，缺失时自动构建；手工重建命令为 `.venv/Scripts/python.exe build_site.py`；直接打开 `dist/index.html` 仍可静态阅读，数据库功能需通过 `http://127.0.0.1:8766/`。其余使用步骤保持原样。

### Task 4: 删除根目录生成文件并同步维护文档

**Files:**
- Delete: 根目录所有公开 HTML/CSS/JS/JSON 与 `assets/`
- Modify: `AGENTS.md`、`docs/course-authoring.md`

**Interfaces:**
- Consumes: Task 2 的构建结果与 Task 3 的服务配置。
- Produces: 只有 `dist/` 包含公开网站的仓库布局。

- [ ] **Step 1: 生成 `dist/`**

运行：

```powershell
.venv\Scripts\python.exe -B build_site.py
```

预期：`Built 45 lessons, 10 chapter pages, 1 course map, 865 search destinations`。确认 `dist/` 有 73 个 HTML、全部 CSS/JS/JSON、`assets/` 和 69 个生成清单文件。

- [ ] **Step 2: 删除根目录旧产物**

用 `git rm` 删除根目录 73 个 HTML、`app.js`、`learning.js`、`library.js`、`viewer.js`、`glossary-graph.js`、`style.css`、`learning.css`、`viewer.css`、`glossary-graph.json`、`search-index.js`、`glossary-data.js` 及 `assets/` 下全部文件。保留所有 `.py`、`.md`、`.cmd`、`.ps1`、`.gitignore`、`requirements.txt`、`content/`、`docs/`、`templates/`、`tests/` 和新目录 `pages/`、`static/`。执行前核对目标列表，逐项确认路径位于项目根目录或 `assets/` 下。

- [ ] **Step 3: 同步维护文档**

在 `AGENTS.md` 的「课程构建与内容源」段加入：

```markdown
- 手工页面在 `pages/`，浏览器资源在 `static/`，`content/` 与 `docs/` 是结构化内容源，`templates/` 是页面模板。`build_site.py` 默认生成完整站点到 `dist/`；`dist/` 已忽略，根目录不再保存公开网站文件。`server.py` 只从 `dist/` 提供静态页面，`启动学习站.cmd` 在产物缺失时自动构建。修改手工页面或静态资源后运行 `.venv/Scripts/python.exe -B build_site.py`。
```

把 `docs/course-authoring.md` 的构建命令块和验收说明改为 `dist/` 语义；把 `build_site.py --check` 解释为「临时构建与当前 `dist/` 比较」。保留证据等级、测试计数和课程编写规则。

### Task 5: 完整验收

**Files:**
- Test: Task 1 修改的全部测试
- Read-only: `dist/`、`pages/`、`static/`

- [ ] **Step 1: 运行构建一致性**

```powershell
.venv\Scripts\python.exe -B build_site.py --check
```

预期：`check passed: 69 generated files match`。

- [ ] **Step 2: 运行全量测试**

```powershell
$env:STUDY_DB = Join-Path $env:TEMP 'study-stage3-test.sqlite3'
$env:STUDY_AI_CONFIG = Join-Path $env:TEMP 'study-stage3-ai.json'
.venv\Scripts\python.exe -B -m unittest discover -p "test_*.py"
cd tests/js; npm test; cd ../..
```

预期：Python 全量测试通过，既有外部病例测试可跳过 1 项；JS 10 项通过。若 JS 测试不依赖页面路径，仍按项目既有门禁运行。

- [ ] **Step 3: 审计页面、链接与 HTTP 边界**

运行 `check_subdirs.py`，预期 `5/5 页通过`。审计 `dist/` 中 73 个 HTML 的本地链接与锚点，预期 0 失败。用临时数据库启动真实 `server.Handler`，确认 `GET /index.html`、`/style.css`、`/app.js`、`/assets/dice.png` 返回 200；`/server.py`、`/content/courses.json`、`/docs/taxonomy/01-spatial.md`、`/data/learning.sqlite3` 返回 404；现有 API 路由状态码不变。

- [ ] **Step 4: 核对范围并交给主助手**

运行 `git status --short`、`git diff --check` 和 `git diff --stat`。确认根目录没有公开 HTML/JS/CSS；`dist/` 被忽略；`pages/`、`static/` 已纳入；源文件构建前后哈希相同；两次构建字节一致。最终回复列出改动文件、修前失败摘要、修后测试输出、未提交状态和剩余事项。主助手完成独立审查与本地 Git 提交。

## Self-Review

- **Spec coverage:** Task 2 建立维护源和 `dist/` 构建；Task 3 限制服务静态目录并保留启动体验；Task 1 证明空目录构建、源哈希、重复构建和 HTTP 边界；Task 4 删除根目录产物；Task 5 完整验收。
- **Placeholder scan:** 迁移文件清单、接口签名、测试代码、验收命令和禁止写入范围均已列明；没有留待猜测的接口。
- **Type consistency:** `build()` 与 `check()` 继续使用 `Path` 和课程目录字典；`SITE_ROOT` 与 `DIST_DIR` 指向同一个 `ROOT / "dist"`。
