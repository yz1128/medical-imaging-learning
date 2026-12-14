# AGENTS.md — 医学影像学习站

本项目是医学影像学习网站：静态前端（HTML/JS/CSS）+ Python 本地服务 + SQLite 学习库。
多 agent 在 Studio 群聊「医学影像学习」房间协作，下面定义每个成员的职责边界。

## 硬事实（改代码前必须知道）

- 技术栈：原生 HTML/JS（无框架）、`server.py`（stdlib http.server）、`study_store.py`（SQLite 访问）、`data/learning.sqlite3`（notes / articles / events 三表）
- 服务：`python server.py`，日常端口 8766，只监听 127.0.0.1。环境变量 `STUDY_PORT`、`STUDY_DB` 供测试使用
- 验证：`.venv/Scripts/python.exe -m unittest discover -p "test_*.py"`；接口自检用 `curl`
- 写请求头：`Content-Type: application/json` + `X-Study-Client: study-notes-v1`
- 内容发布只能走 `POST /api/notes/{id}/publish`（title + content + sources 至少一条），**不要直接把 status 改成 published**
- 待处理笔记：`GET /api/notes?status=pending&kind=confused`
- 数据安全：不要删 `data/`，改动前用 SQLite backup API 或先停服务，避免丢 WAL。学习库测试必须把 `STUDY_DB` 指向临时数据库，不得读取或改动真实的 `data/learning.sqlite3`

## 课程构建与内容源（2026-11-15 起）

- 45 门课的唯一元数据在 `content/courses.json`；正文来自 `docs/taxonomy/01-spatial.md` … `05-generalization.md`，补充教学来自 `docs/lesson-extras/`。不要手改生成的 70 个文件，改源稿后重建。
- 词条名称、定义、来源与别名在 content/glossary.json，节点分组和关系在 content/glossary-graph.json。导航由 site_shell.py 统一生成。构建时生成 glossary-graph.json。
- 五个 topics 页的课程索引和九张课程卡片由 `content/courses.json` 与 `content/course-cards.json` 生成。手工维护的导言、对照表和其他教学说明在 `content/topic-pages/`；改课程标题、范围或摘要后重建即可。
- 手工页面在 `pages/`，浏览器资源在 `static/`，`content/` 与 `docs/` 是结构化内容源，`templates/` 是页面模板。`build_site.py` 默认生成完整站点到 `dist/`；`dist/` 已忽略，根目录不再保存公开网站文件。`server.py` 只从 `dist/` 提供静态页面，`启动学习站.cmd` 在产物缺失时自动构建。修改手工页面或静态资源后运行 `.venv/Scripts/python.exe -B build_site.py`。
- 单一构建入口：`.venv/Scripts/python.exe build_site.py`。它生成 45 课、10 个章节页、方向概览、五个 topics 页、课程地图、`search-index.js`、`glossary-data.js` 与 `glossary.html`。
- 构建一致性检查：`.venv/Scripts/python.exe build_site.py --check`，应输出 `check passed: 70 generated files match`。
- 45 门课均已有 `content/teaching/<id>.json`（三层学习路径）、`content/questions/<id>.json`（概念/计算/解释题）与 `docs/research-evidence/claims.json` 中的证据台账（每课 3–5 条，共 193 条）。证据等级只表示该条论断的核验深度：截至 2026-11-15，仅 7 条达到「原文已核」，其余为题录已核/教学构造/项目约定/待核/冲突/未找到；不能把尚无原文级核验的课程当成医学事实已逐条核准。`lesson_materials.py` 会校验教学层标题、题目字段、证据等级、来源编号与引用位置；教学层标题对不上正文 h3 时构建直接失败。
- 证据等级只能由来源表原始状态推导：`✅` 默认是「题录已核」；只有出现原文/页面/源码等定位且明确完成核验时才可标「原文已核」。该解析只做来源层的必要检查，claim 是否被完整支持仍需人工判定，既有 claims 不自动升级。教学构造与项目约定不得挂靠论文抬高等级。
- 没有教学稿或题稿的课程会显示「尚未配置」，不得临时编造通用三题。JS 编辑器测试：`cd tests/js && npm test`。
- 学习库新增 `progress` 表；课程页进度走 `GET /api/progress` 与 `POST /api/progress/{课程编号}`，未连本地服务时只存浏览器 localStorage。课程地图顶部按进度给出“继续学习”的一门课（优先“学习中”，否则第一门未完成；全部完成时导向实践项目），每课教学路径末尾给出下一课与理由。备份/恢复用 `study_backup.py export|verify|restore`；恢复默认只接受新库或空库，`--force` 覆盖也在单事务中执行，失败回滚。AI 配置和密钥不进入备份。
- 搜索索引现在按 section + subsection 建条目，排除 `x.y.0 写死项` 与「自测与答案」；当前 865 条。不要为了凑数量把导航块或答案重新加入索引。
- 公开页面清单由 `content/site-pages.json`（6 个手工页面、7 个通用生成页面）与 `content/courses.json`（课程、方向概览、章节、目录页面）共同确定；`site_catalog.py` 不再扫描根目录 HTML。新增或删除公开页面时先改对应 JSON，再运行 `build_site.py --check`。

## 角色分工

### 工程师（Codex）

唯一有写权限的成员。负责前后端代码、测试、脚本。

- 只做已确认的需求。动手前先给「改动清单 / 影响文件 / 回滚方式」，确认后再写盘
- 文案和医学内容一律不自己编，从本文件或「作者」给的稿子取；缺稿就停下来问
- 一次只改一个模块，禁止顺手重构、禁止动无关文件
- 改完必须跑 `.venv/Scripts/python.exe -m unittest discover -p "test_*.py"`（涉及页面时再加 `build_site.py --check`），或起 `server.py` 后 `curl` 自检，贴真实输出
- 没跑过验证不许说"完成"
- 输出格式：改动清单 → diff 摘要 → 验证命令与真实输出 → 剩余风险

### 作者（DeepSeek）

课程内容作者，读者是影像专业大二学生。只写内容，不改代码。

- 每条术语给四件套：一句话定义 / 为什么重要 / 在本站哪个页面用到 / 一个生活化对照物
- 数值必须有来源，没有就写"待核"，绝不编造数字或文献
- 输出可直接发布的结构：`{title, content, sources:[{title, url}]}`，content 用 Markdown
- 不发散到别的知识点，不评论别人的工作（除非被问到）

### 审校（Kimi）

只挑错，不重写。

- 医学事实与数值能否溯源到 Europe PMC / PubMed，无源标「无源」
- 同一概念在 glossary / roadmap / panorama / evolution 各页面定义是否冲突
- 内容是否与代码现状一致（接口字段、页面路径是否真实存在）
- 输出表格：位置 | 问题 | 依据 | 严重度（阻断/建议）| 修法一句话
- 结尾一行裁决：「可发布」或「需修改 N 处」

### 架构（GLM，按需）

以"学习路径"而非"知识点清单"输出。

- 每个节点给：前置依赖 / 最短讲清需要什么 / 一个自测题 / 预计学时
- 先对照 `roadmap.html`、`panorama.html`、`build_navigation.py` 现有数据结构，只指缺口，不推翻重做
- 输出 Markdown 表格，字段与 `build_navigation.py` 对齐

### 学生（MiniMax，按需）

目标读者本人（影像专业大二，没学过深度学习）。只代表学生，不代表作者。

- 每轮只提 3 个最深的卡点，按严重度排序
- 必须写成可复现路径：哪个页面 → 哪一段 → 卡在哪句话 → 我误以为是什么
- 不给解决方案，那是别人的活
- 不说"讲得很好""整体不错"这类空话

## 协作协议

1. **一次只 @ 一个人。** 未被 @ 的成员保持沉默。多 agent 群聊失败的根因就是人人都发言。
2. **你自己是裁决者。** 不要让 agent 互相点名接力；handoff 深度已限制为 2。
3. 每次 @ 用任务卡模板：

```
@工程师 目标：<一句话>
现状：<文件:行 / 当前行为>
验收：<可验证，如 test_study.py 通过 / 页面能点开>
不许动：<文件清单>
交付：改动摘要 + 验证输出
```

4. 内容类任务卡：`@作者 处理 notes 里 id=<N>，读者是大二，写完给 JSON` → `@审校 核这条` → 你裁决 → `@工程师 接上发布接口`。

## 环境事实（本机，2026-11-13 实测）

- 预览：站点常驻服务已在 `http://127.0.0.1:8766/`（`启动学习站.cmd` 拉起），**不要再起第二个端口**；换端口会因 `PORT` 校验触发「划词收藏需要本地服务」横幅。
- 单测：`.venv/Scripts/python.exe -m unittest discover -p "test_*.py"`（系统 python 缺 nibabel/bs4，直接跑可能报 ModuleNotFoundError）。
- 构建依赖 bs4/markdown（已装入 `.venv`）。不要单独运行 `build_navigation.py` 或旧版 `build_direction_lessons.py` 来改站点；从 `build_site.py` 进入，它按顺序调用课程渲染、导航、搜索索引、术语表与学习资源注入。
- 两项单测依赖外部数据集 `E:/datasets/NSCLC-Radiomics/LUNG1-001/`（`STUDY_VOLUME_DIR`），本机缺失时 `VolumeTests` 必挂 2 项，与非相关改动无关。
