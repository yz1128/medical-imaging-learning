# 课程维护说明

本文件说明 45 门方向课的内容源、构建入口和新增教学材料的规则。生成页不要手改；所有修改都落到下列源稿或 JSON，再重建站点。

## 0. 当前状态（2026-11-15）

45 门课均已有 `content/teaching` 三层路径、`content/questions` 三类题与 `docs/research-evidence/claims.json` 的逐课证据台账（每课 3–5 条，共 193 条）。截至 2026-11-15，证据等级分布为：题录已核 79、项目约定 51、教学构造 44、待核 9、原文已核 7、冲突 2、未找到 1。只有 7 条达到「原文已核」；其余条目仍属题录级、教学构造或本地方案，不能把“有证据表”当成“医学事实已逐条核准”。台账的维护边界见 `docs/research-evidence/README.md`。

## 1. 内容源层级

1. `docs/taxonomy/01-spatial.md` … `05-generalization.md`：作者核准的课程正文与来源表。课程标题、正文小节和 `[S#]` 引用以此为准。
2. `docs/lesson-extras/<n>-<m>.md`：为个别课程补写的教学层，使用 `###` 标题；构建时追加在 taxonomy 正文之后。
3. `content/courses.json`：45 门课的唯一元数据（标题、scope、summary、页面、正文来源、可选教学/题库/证据源）。
4. `content/teaching/<n>-<m>.json`：三层学习路径；三层固定为“理解概念 / 动手核对 / 研究扩展”，每层标题必须精确命中该课正文的 `###` 标题。
5. `content/questions/<n>-<m>.json`：概念、计算、解释三类题；每题必须有答案、解释、步骤、常见误解和自查点。
6. `docs/research-evidence/claims.json`：按课程记录关键论断、证据等级、来源编号、核验位置与说明。

`templates/` 与 `static/style.css` 控制页面结构；`site_shell.py` 控制导航；`lesson_materials.py` 校验教学、题库和证据字段。

## 1.1 公开页面注册表

6 个手工页面与 7 个通用生成页面列在 `content/site-pages.json`；五个 topics 页的手工正文来自 `content/topic-pages/`，课程页、方向概览、章节和目录页面从 `content/courses.json` 派生。`site_catalog.page_names()` 合并页面注册表与课程目录，笔记、AI 草稿和构建校验使用同一页面集合。新增页面后运行 `.venv/Scripts/python.exe -B build_site.py --check`。

## 1.2 课程目录与 topics 页

`content/courses.json` 决定课程标题、范围、摘要、页面、顺序及课程页、课程地图、搜索索引中的课程名。`content/course-cards.json` 保存每门课卡片独有的「特有坑 / 最小复现 / 参考来源」。五个 `content/topic-pages/direction-*-topics.html` 保存手工维护的导言、对照表和其他教学说明，其中的 `course-cards:start` / `course-cards:end` 标记之间是生成区域。构建会生成 `dist/` 中的五个 topics 页，因此修改课程元数据后运行 `.venv/Scripts/python.exe -B build_site.py --check`。

## 2. 新增一节课的教学层

以 2.1 为例：

```text
docs/lesson-extras/2-1.md
content/teaching/2-1.json
content/questions/2-1.json
content/courses.json  → 该课的 teaching_source / questions_source / claims_source
docs/research-evidence/claims.json → courses["2.1"]
```

`2-1.md` 建议包含四个 `###`：概念层、手算/判断层、代码或操作层、研究扩展层。所有构造数据必须写明“教学构造数据”。

`teaching.json` 的关键约束：

- `objectives`：2–5 条，写“学完能做什么”。
- `prerequisites`：1–3 条，`href` 必须是站内页面或 `#section-*` 锚点。
- `layers`：恰好三层，标签固定；`headings` 必须是该课正文中真实存在的 `###` 文本。
- 没有教学稿的课程会显示“尚未配置”，不要用通用模板冒充。

`questions.json` 的关键约束：

- 恰好三题，`kind` 分别为 `概念`、`计算`、`解释`。
- `format` 为 `choice` 或 `open`；选择题 `answer` 是选项下标，简答题 `answer` 是字符串。
- 统一包含 `explanation`、`steps`、`misconceptions`、`self_check`。

## 3. 证据等级

`claims.json` 的 `support` 只能是：

| 等级 | 含义 |
|---|---|
| 原文已核 | 已对照原文、官方页面或源码，并保留定位 |
| 题录已核 | 只确认了文献身份（题名、作者、期刊、DOI/arXiv） |
| 教学构造 | 为讲解构造的数据、算例或演示 |
| 项目约定 | 本站写死的评价规则，不冒充文献结论 |
| 待核 | 已知需要核对，但当前没有足够证据 |
| 冲突 | 来源之间或来源与本页表述冲突 |
| 未找到 | 按当前检索未找到可引用来源 |

`lesson_materials.classify_source_status()` 从来源表原始状态推导等级：只有命中来源表现有的有限原文核验短语，且未被否定语覆盖时才标“原文已核”；元数据核验不能与另一个子句中的 PDF 获取组合升级。单独 `✅`、`Crossref`、`AX`、`CR` 或仅取得 PDF 只能标“题录已核”。构建时还会检查：标为“原文已核”的论断，至少有一个来源确实是原文级核验。该解析只做来源层的必要检查，claim 是否被完整支持仍需人工判定；解析调整不会自动升级既有 claims。教学构造与项目约定不要挂靠论文抬高等级。

每条 claim 的 `location` 必须是“单一路径 · 一个真实 `###` 标题”：构建与测试会核对文件存在、标题命中，并要求来源编号出现在该方向的来源表中。`原文已核` / `题录已核` 至少各有一个对应级别的来源；冲突或待核条目可以列出双方来源，但不得因此升级等级。

## 4. 逐课最低教学契约

给任何课程补教学层时，每课至少交付：

1. **三层路径**：理解概念、动手核对、研究扩展各至少命中一个正文 `###`；每层有一句“这一层做什么”。
2. **三个目标**：用“学完能做什么”开头，必须能在本课正文和练习中找到对应内容。
3. **先修说明**：1–3 条站内链接，指向真实存在的页面或小节；没有合适先修时，指向本方向第 0 课。
4. **三类题**：概念（选择题优先）、计算/判断、解释；每题有答案、解释、步骤、常见误解、自查点。
5. **来源边界**：正文引用只用本课正文和来源表已有的 `[S#]`；新加数字必须是教学构造并标注，或来自已核来源。
6. **不冒充完成**：45 课的证据表已全部建立，但“已建表”不等于“原文已核”；新增或修改论断时仍按上表如实标注等级，不得把概括性表述升级为“原文已核”。没有教学稿的课程继续显示“尚未配置”。

每完成一个方向，先跑 `build_site.py`、`build_site.py --check`、本方向相关测试，再进入下一个方向。五/六节样板不能作为“45 课已完成”的证据。

## 5. 构建与验收

```powershell
.venv/Scripts/python.exe build_site.py
.venv/Scripts/python.exe build_site.py --check
.venv/Scripts/python.exe -m unittest discover -p "test_*.py"
cd tests/js && npm test
```

`build_site.py` 默认把完整公开网站生成到 `dist/`。`--check` 先在临时目录完整构建，再与当前 `dist/` 比较；`dist/` 缺失或内容有差异时返回失败。

验收标准：

- 构建输出 `Built 45 lessons, 10 chapter pages, 1 course map, 865 search destinations`。
- `--check` 输出 `check passed: 70 generated files match`。
- 全量 Python 测试运行 90 项：89 项通过、1 项跳过（依赖外部数据集的 `RealVolumeIntegrationTests`，本机无该数据）；JS 测试 10 项通过（6 项编辑器竞态 + 4 项进度与继续学习）。
- 45/45 课程页都含三层路径、三类题与至少 3 行证据表；每条 claim 的 `location` 都能解析到真实文件与 `###` 标题。
- 45/45 课程 extra 的 Python 代码块都能在临时目录中独立运行；生成页本地链接与锚点审计为 0 失败。
- 新增样板课必须同时具备：三层路径、三类题、证据表和可点击来源；缺一项不算完成。证据台账扩表后至少重跑本节全部验收。

## 词典与导航

在 content/glossary.json 的 terms 中修改名称、定义和来源。保留既有 id，页面锚点、术语提示、搜索和图谱共用它。别名写入 aliases，值为目标 id。新增词条时，在 content/glossary-graph.json 添加同 id 的节点和相应关系。新增分区时，在 templates/glossary.html 放入对应的词条占位符。

主导航项目由 site_shell.py 的 NAV_ITEMS 定义。手工页和方向主题页各保留一个 {{nav}} 占位符。运行 build_site.py 后，在 dist 中检查词典、搜索和目标页。自定义 --out 仅接受新目录或空目录，默认 dist 可重复生成。
