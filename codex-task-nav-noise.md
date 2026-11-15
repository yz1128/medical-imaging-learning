小改动，只修一处 UX 噪音，不要动其他任何东西。

现状：glossary.html 上 65 个词条卡片全部渲染 `.term-dependencies` 块，其中 51 个显示「先修：无（可直接学） / 后续：无」，重复提示使页面显得冗长。

要求：
1. `glossary-graph.js` 的 `navigation(id)`：只有当先修或后续至少一侧非空时才返回内容；两侧都为空时返回 null，调用处跳过插入（不要留空 div 或占位段落）。
2. 在关系图图例区域（已有 `.graph-legend` 或同义容器）追加一句静态说明：「没有标注先修的词条都是起点，可直接开始。」
3. 不改 glossary-graph.json，不改任何教学正文，不改其他 JS。

验收（真实执行并贴输出）：
- 浏览器里 `document.querySelectorAll('.term-dependencies').length` 的值（预期等于 14 个有 depends 出边或入边去重后的卡片数，请自己从 JSON 算出预期值并说明）
- 抽 2 个卡片打印 innerText：一个应有先修、一个应完全不渲染该块
- `node --check glossary-graph.js`
- `.venv\Scripts\python.exe test_study.py` 全绿
- 360px 下 scrollWidth == clientWidth

不 commit、不 push、清理临时文件。
