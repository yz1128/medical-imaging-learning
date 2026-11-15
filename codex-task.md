在仓库 E:\idea\medical-imaging-learning 完成两项独立功能。不要动任何正文教学文案（HTML 里的讲解段落），只动代码与必要的新 UI 标签。改完必须自己跑验收命令并贴真实输出。

=== 任务 A：把术语关系图里的 depends 边变成「先修/后续」导航 ===

背景（已实测）：glossary-graph.json 有 65 节点、75 边，edge_types = {depends:16, used_in:26, contrast:10, part_of:7, derive:6, risk:5, pipeline:4, convert:1}。全仓库 JS/HTML 里 grep "depends" 零命中——这 16 条先修依赖目前只被画成线，没有任何代码读取。

要求：
1. 先读 glossary-graph.json，确认边对象里 from/to/source/target 哪个字段指向"依赖方"，以及 depends 的方向语义（A depends on B 还是 B depends on A）。方向搞反会让先修链完全错误，这一步必须从数据和 meta 说明里确认，不要猜。
2. 在术语词典页（glossary.html）的词条卡片里，以及关系图节点点击/展开面板里，显示两行纯文本：
   - `先修（学它之前先会）：A、B、C`
   - `后续（学完可以接）：D、E`
   最多各 5 条，按节点的边度数降序。每条是链到对应词条锚点的链接。
3. 没有 depends 边的节点显示 `先修：无（可直接学）`，不要留空行或渲染 undefined。
4. 纯 vanilla JS，不引入外部库、不发网络请求。
5. 不改 glossary-graph.json 的数据内容。
6. 保持现有 reduced-motion 文本降级路径可用。

验收（必须真实执行并贴输出）：
- `node --check glossary-graph.js` 及任何改动的 js
- `python test_study.py` 全绿
- 用 python 读 json 独立算出至少 2 个词条的先修/后续，与你页面渲染逻辑一致（在报告里列出这 2 个例子及依据）
- 360px 宽度下无横向溢出（说明你怎么测的；不要求截图）

=== 任务 B：给「不懂」笔记加「卡在哪一步」标签 ===

现状：notes 表字段为 id, kind, text, page, section, context, remark, status, title, content, sources, created_at, updated_at, published_at。kind 目前只有 confused。现有 9 行数据必须一条不丢。

要求：
1. 迁移：新增列 `blocker TEXT`，取值只允许 'concept' | 'formula' | 'code' | NULL。迁移必须幂等——先用 PRAGMA table_info(notes) 判断列是否存在，再 ALTER TABLE；重复启动服务不得报错。旧行保持 NULL。
2. 服务端：POST /api/notes 接受可选字段 blocker；非法值返回 400 且错误文案说明允许值。GET 列表要带回该字段。
3. 前端划词菜单（learning.js）：在现有「不懂」按钮旁加三个小按钮「概念」「公式」「代码」，点击即保存对应 blocker；原有「不懂」按钮若保留，则 blocker 为 NULL。
4. 学习库（library.html / library.js）列表里显示中文标签：concept → 概念不清，formula → 公式推不出，code → 不知道怎么写代码；NULL 不显示标签。
5. 不改 kind 的语义（仍是 confused），不改 status 状态机。
6. 不破坏现有 AI 起草与覆盖确认流程。

验收（必须真实执行并贴输出）：
- `python test_study.py` 全绿，并新增至少 1 条测试：非法 blocker 被拒（400）
- 迁移幂等：连续初始化两次 store 不报错（贴输出）
- 起服务后用 curl POST 一条 blocker=formula 的笔记 → GET 校验返回该字段 → 删除或标记，说明测试数据如何清理
- 报告里给出 `select blocker, count(*) from notes group by 1` 的真实输出

=== 通用约束 ===
- 改动前先给改动清单与回滚方式；完成后贴 git diff --stat。
- 不要 git commit，不要 push。
- 不要改 data/ 下的数据库文件以外的任何生产数据；测试写入的笔记务必清理。
- 如果某项无法在不动正文文案的前提下完成，停下来报告，不要擅自改文案。
