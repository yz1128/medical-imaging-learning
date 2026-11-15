# 五个方向内容缺口清单（网页现状盘点）

- 盘点对象：`E:/idea/medical-imaging-learning`（静态站：原生 HTML/JS/CSS + `server.py` + SQLite 学习库）
- 盘点时间：2026-11-13
- 盘点方式：只读。逐文件读源码 + 脚本统计（命令与实测输出见 §7），未改动任何站点文件
- 结论口径：「已提及」= 页面正文出现该子方向核心术语 ≥1 次；「独立小节」= 该子方向在本页有 own `<section>`/`<h3>` 说明。**提及 ≠ 有独立小节**，本盘点两者分开记

> **2026-11-14 状态更新**：本文件保留为 2026-11-13 的盘点快照，不是当前站点状态。此后已新增 45 个独立课程页；1.2 课范围提示中“Dice 对 3 mm 病灶几乎无感知”的旧摘要已在 `build_subdirections.py`、`direction-segmentation-topics.html`、重建的 `direction-segmentation-1-2.html` 与 `search-index.js` 中统一为带 pooled 聚合口径限定的表述。正文中的逐病灶算例保持不变。
>
> **2026-11-15 状态更新**：45 课均已补三层学习路径（理解概念 / 动手核对 / 研究扩展）与概念、计算、解释三类题；构建入口统一为 `build_site.py`。45 课也均已建立 `docs/research-evidence/claims.json` 证据台账（共 193 条，每课 3–5 条），但证据等级以题录级、教学构造与项目约定为主，仅 7 条达到「原文已核」。**教学层与证据表完成不等于原文核验完成**，不能把本页的 45 课状态当成所有医学论断已核准。维护规则见 `docs/course-authoring.md`。

---

## 0. 一句话结论

五个方向**已定名、已有页面、已有 8 段式正文（每页约 3.4–3.9k 字）**，但**子方向层整体缺失**：45 个子方向里只有 23 个被顺带提到、**0 个有独立小节**；同时有 18 条页面自认的缺口挂在「本页待核 / 缺口」里未关闭，7 条图谱边缺失导致 5 页的「可组合方向」各自少 1–2 条。**要补的不是「有没有内容」，而是「从方向级下到子方向级」这一层。**

方向定义无歧义，不需要「待确认名称」；需要 Yanz 定的是**深度与工程侧改动范围**（§6）。

---

## 1. 五个方向对照表

| # | 方向名称 | 页面文件 | 页面现状（正文可视字数 / 结构 / 图表） | 子方向覆盖（提及 / 独立小节） | 主要缺口 | 期望目标形态 |
|---|---|---|---|---|---|---|
| 01 | SPATIAL — 图像分割 | `direction-segmentation.html` | 3605 字 / 8 section / 2 表 / 0 图 / 0 自测 | 5 / **0** | 弱监督、不确定性估计、管状与拓扑、检测-分割级联 4 个子方向 0 提及；HD95/ASSD 无词条（页内自认「本站待补」） | 新增 `#subdirections` 段：9 个 `<h3>` 子方向（各含 定义 / 代表方法 / 必报指标 / 特有坑 / 最小复现 / 来源）+ 1 张「子方向 × 指标」表 + 1 张误差传递示意图 |
| 02 | DECISION — 图像分类 | `direction-classification.html` | 3680 字 / 8 section / 2 表 / 0 图 / 0 自测 | 4 / **0** | 异常筛查与 FROC、弱监督分类、切片→患者聚合、长尾不均衡、可解释与读者研究 5 个子方向 0 提及；Brier/ECE 无词条 | 同上结构；额外必补「患者级 vs 切片级指标差异」对照块（现页无任何数字对比） |
| 03 | QUANTIFICATION — 影像组学 | `direction-radiomics.html` | 3509 字 / 8 section / 2 表 / 0 图 / 0 自测 | 4 / **0** | 批次效应/ComBat、生境与亚区、DLR、delta、多组学 5 个子方向 0 提及；IBSI 版本号与特征总数页内自标「待核」 | 同上结构；补「IBSI 特征族 × 常用参数」表与「ROI → 模型」最小流水线 |
| 04 | LONGITUDINAL — 预后预测 | `direction-prognosis.html` | 3879 字 / 8 section / 2 表 / 0 图 / 0 自测 | 6 / **0** | 纵向轨迹/joint model、临床效用（决策曲线）、试验富集 3 个子方向 0 提及；时间泄漏只有文字、无可勾选清单 | 同上结构；补「时间泄漏可勾选清单」与「结局定义 × 必报指标 × 验证设计」三列表 |
| 05 | GENERALIZATION — 迁移学习与域泛化 | `direction-domain-generalization.html` | 3723 字 / 8 section / 2 表 / 0 图 / 0 自测 | 4 / **0** | TTA、联邦多中心、跨人群公平性、性能衰减量化、few-shot/零样本 5 个子方向 0 提及；「先建不微调外部基线」已有但要升级为强制协议块 | 同上结构；补「域偏移类型 × 可用数据 × 推荐方法」决策表与统一衰减报告模板 |

> 五个方向名称的三处来源一致（无歧义，可作为唯一命名基准）：
> ① 站内卡片 `panorama.html` `id="directions"`：`01 / SPATIAL 图像分割`、`02 / DECISION 图像分类`、`03 / QUANTIFICATION 影像组学`、`04 / LONGITUDINAL 预后预测`、`05 / GENERALIZATION 迁移学习与域泛化`；
> ② 五个页面的 `<h1>`；
> ③ 离线分类文档 `E:/idea/docs/taxonomy/01-spatial.md` … `05-generalization.md` 的 `<h1>`。

---

## 2. 站点结构与关键文件（补内容必须落在这里）

| 作用 | 路径 | 现状要点 |
|---|---|---|
| 五方向总入口 | `panorama.html` → `<section id="directions">` | 5 张方向卡（含「入门难度 / 需要什么 / 创新落点」）+ 每卡一个「深入本方向 →」链接，五页的**唯一入口** |
| 方向页 ×5 | `direction-segmentation.html`、`direction-classification.html`、`direction-radiomics.html`、`direction-prognosis.html`、`direction-domain-generalization.html` | 五页结构**完全相同**（同一模板）：`#overview` `#position` `#history` `#workflow` `#next` `#combinations` `#first-reproduction` `#sources` |
| 顶部导航生成器 | `build_navigation.py:11-16`（`NAV_ITEMS`）、`:18-23`（`build_nav`）、`:25-33`（批量重写 `<nav>`） | `NAV_ITEMS` 只有 7 项（总览/科研全景/算法演进/学习路线/真实影像浏览/术语词典/学习库），**没有研究方向入口** |
| 搜索索引生成 | `build_navigation.py:142`（10 个页面清单） | 已包含五个 direction 页，跑一次脚本即重建 `search-index.js` |
| 术语词典 | `glossary.html`（源）→ `build_navigation.py` 生成 `glossary-data.js` | 现有 65 条；别名表 `GLOSSARY_ALIASES` 同文件生成 |
| 概念图谱 | `glossary-graph.json` | 65 nodes / 75 edges；**五方向节点之间只有 1 条边**（见 §3.2） |
| 离线分类文档（唯一现成素材） | `E:/idea/docs/taxonomy/01-spatial.md`(70KB) `02-decision.md`(80KB) `03-quantification.md`(73KB) `04-longitudinal.md`(64KB) `05-generalization.md`(83KB)，合计 378,028 字节 | 每个方向写死 9 个子方向（`## 1.1`…`## 1.9` 等），44–63 个 `<h3>` 细分主题；**站内 HTML/JS 全库 grep 不到 `taxonomy`，这批内容从未上站** |
| 汇总总纲 | `E:/idea/docs/TAXONOMY.md`（73.7KB） | 五方向一句话定义 + 5×5 交叉依赖矩阵 + 统一指标表 + 避坑清单 + Phase 1/2/3 路线 |
| 样式/脚本 | `style.css`、`learning.css`、`learning.js`、`app.js`、`search-index.js`、`glossary-data.js` | `learning.css`/`learning.js` 由 `build_navigation.py` 末尾统一注入所有页面 |

**新内容的标准落点（五页一致）**：在 `<section id="history">` 之后、`<section id="workflow">` 之前插入 `<section id="subdirections">`。这样 `#position → #history → #subdirections → #workflow` 的阅读顺序是「是什么 → 怎么来的 → 有哪几支 → 每支怎么做」，且不破坏现有 `#next`/`#combinations` 的入链（它们都链回 `panorama.html#section-3`、`roadmap.html` 等，与插入位置无关）。

---

## 3. 跨方向共性缺口（五项，均有实测证据）

### 3.1 导航不可达（阻断级）
- `build_navigation.py:11-16` 的 `NAV_ITEMS` 无研究方向项；五个 direction 页 `<nav>` 与首页完全一致，因此**页面上没有任何「上级/同级方向」入口**，只能靠浏览器后退或 `#next` 段里的零散链接回 `panorama.html`。
- 五个 direction 页 `aria-current` 命中数 = 0（因为 `page.name` 不在 `NAV_ITEMS`，`build_nav()` 永远匹配不到当前页）。
- 落点：`build_navigation.py:11-16` 增加一项（建议 `('panorama.html#directions', '五个方向')` 或在导航加「研究方向」下拉），改完必须跑 `python build_navigation.py --navigation-only` 重写五个页面的 `<nav>`。

### 3.2 图谱边缺 7 条 → 直接锁死「可组合方向」节
`glossary-graph.json` 里五个方向节点的边只有 1 条：`segmentation —[contrast]→ classification`。页面自认缺失的 7 条：

| 缺失边 | 影响页面 | 页面原话位置 |
|---|---|---|
| `segmentation → domain` | `direction-segmentation.html#combinations`、`#direction-domain-generalization` | 「暂时不能写：分割 + 域泛化…这条边还不存在」 |
| `segmentation → prognosis` | `direction-prognosis.html#combinations` | 「两条边还不存在，需先补边」 |
| `radiomics → domain` | `direction-radiomics.html#combinations`、`direction-domain-generalization.html#combinations` | 同上 |
| `radiomics → classification` | `direction-radiomics.html#combinations` | 同上 |
| `classification → domain` | `direction-classification.html#combinations` | 同上 |
| `classification → prognosis` | `direction-classification.html#combinations` | 同上 |
| `prognosis → domain` | `direction-prognosis.html#combinations` | 同上 |

- 后果：分割页「可组合方向」只有 2 条、分类 3 条、预后 3 条、组学 4 条、域泛化**一条都写不成**。
- 落点：`glossary-graph.json` 的 `edges` 数组追加 7 条（`type` 取现表已用的 `depends`/`contrast`，`note` 一句话写清谁产出谁消费），改完跑 `build_navigation.py` 或对应图谱脚本重建；随后删除五页 `#combinations` 里的「暂时不能写」段并补成正式条目。

### 3.3 词典缺 6 类术语 → 五个页面只能用文字硬解释
现有 65 条（`glossary-data.js`）中确认不存在：`hd95`、`assd`、`icc`、`brier`、`ece`、竞争风险、时间依赖 AUC、域适应分类（UDA/DG/TTA）。这 6 类正好是五个方向各自的核心指标。
- 已核对：五页正文引用的 37 个 `glossary.html#anchor` **全部存在**（无死链），缺的是「该有但没有」的词条本身，不是断链。
- 落点：`glossary.html` 增卡片（`.term-card[id]`，`build_navigation.py` 从这里抽 `name`/`definition` 生成 `glossary-data.js`）+ 在 `build_navigation.py` 的 `ALIASES` 加中文别名，然后跑一次 `build_navigation.py`。

### 3.4 五页零图零自测（与站内其它页不一致）
- `direction-*.html`：`<svg>` = 0、`<img>` = 0（`panorama.html` 有 5 模态表 + 六步卡片，`evolution.html` 有时间线与架构图，`index.html` 有主视觉 SVG），五页正文只有 `<table>` 2 张/页。
- 「自测」关键词在五页均不出现；`evolution.html`/`roadmap.html` 有自测与练习段。
- 目标形态：每页至少 1 张示意图（误差来源/任务链/时间轴，纯 SVG 内联，不引外部资源）+ 2–3 道自测题（沿用 `evolution.html` 的题型结构）。

### 3.5 18 条「本页待核 / 缺口」未关闭 + 12 处 `待核` 字样（分布在 11 行）
缺口条目分布：分割 4 条、分类 3 条、组学 4 条、预后 4 条、域泛化 3 条。`待核` 字样按出现次数：分割 3、分类 1、组学 3、预后 4、域泛化 1 = 12 处（预后页历史表第 1 行一行内写了两次「年份待核 待核」，故 `grep -c` 按行统计只报 11 行）。可归并为 4 类：
1. **外部事实待核**（需调研卡解决）：规则法年份、Kaplan–Meier/Cox 原始文献年份、IBSI 规范版本号与特征总数、MSD 472/484 标签计数。
2. **数据集规模未写**（胸片集合 / TCIA 预后集合 / 组学集合的病例数、许可）——五页统一「本页未写数字」。
3. **图谱边缺失**（同 §3.2，补边后自动关闭 5 条）。
4. **词典缺词**（同 §3.3，补词条后自动关闭 5 条）。

> 处理原则（与站内既有规范一致，见 `AGENTS.md`「数值必须有来源，没有就写待核」）：1 类必须拿到可复查来源才改数字，拿不到就保留「待核」并写明待核原因；2 类可改写为「以 XX 下载页为准」并把许可条款链接补上；3、4 类靠补数据关闭。

---

## 4. 逐方向缺口说明

> 每节格式：**已有** → **缺失** → **目标形态** → **落点**。子方向编号沿用离线文档章节号，便于写作卡直接引用。

### 4.1 SPATIAL — 图像分割（`direction-segmentation.html`，源：`docs/taxonomy/01-spatial.md`）

**已有**（8 段，3605 字）
- `#overview`：一句话定位 + 「本站五类科研方向第 1 页（样板页）」标注。
- `#history`：5 行历史表（规则法 → 2015 U-Net → 2021 nnU-Net → 2021 UNETR → 2024 MedSAM），每行含「为什么被换掉」与文献。
- `#workflow`：五步 19 条要点（数据与标签 / 预处理 / 方法 / 指标 / 常见错误），含 `Dice = 2·IoU/(1+IoU)`、空掩膜分母约定、患者级划分、掩膜最近邻重采样。
- `#combinations`：2 条可组合（分割→分类、分割→组学，均能追到图谱边）。
- `#first-reproduction`：MSD Task01_BrainTumour 最小复现（484/266、标签 1/2/3、WT/TC/ET 组合、5 条最小验收）。
- `#sources`：6 条文献。

**缺失**
1. 9 个子方向 0 个独立小节；未提及：`1.4 弱监督与半监督`、`1.6 不确定性估计与失败检测`、`1.7 管状与拓扑约束结构`、`1.8 检测-分割级联`（`1.1/1.2/1.3/1.5/1.9` 只在正文顺带出现，无独立说明）。
2. HD95/ASSD 只有一句「必须用真实 spacing，且写清实现方式」，且自标「这两个词词典尚未收录，本站待补」——处 `#workflow` 第 4 点。
3. 无「子方向 × 指标」对照表（离线文档 `01-spatial.md` §2 已有，第 402–447 行）。
4. 规则法的具体年份仍写「待核」（`#history` 第 1 行）。

**目标形态**
- 新 `<section id="subdirections">`：9 个 `<h3>`，每个固定六件套——一句话定义 / 任务设定（2D/3D、监督强度、是否交互）/ 代表方法 ≥2 个 / 必报指标 / 特有坑 / 最小可复现实验（数据+基线+主指标+算力量级）/ 来源 1–2 条。
- 段末 1 张「子方向 × 指标」表（Dice、IoU、HD95、ASSD、lesion-wise 检出率、IoU-交互次数、失败检出 AUROC、clDice/Betti error）。
- 1 张误差传递示意图（分割误差 → 掩膜 → 组学特征 → 预后模型）。

**落点**：`direction-segmentation.html` 在 `<section id="history">` 与 `<section id="workflow">` 之间插入 `<section id="subdirections">`；`#workflow` 第 4 点的 HD95/ASSD 句改成指向新词条 `glossary.html#hd95`；`#combinations` 补第 3 条（分割 + 域泛化，需先补 §3.2 的边）。

---

### 4.2 DECISION — 图像分类（`direction-classification.html`，源：`docs/taxonomy/02-decision.md`）

**已有**（3680 字）
- `#history` 表 1 张（2012 AlexNet → 2017 CheXNet → 2019 MIMIC-CXR → 2022 RadImageNet）。
- `#workflow` 五步 19 条：数据与标签（患者级划分、泄漏）、预处理、方法、指标（灵敏度/特异度/AUC/校准）、常见错误。
- `#combinations` 3 条；`#first-reproduction` 8 条；`#sources` 5 条。

**缺失**
1. 未提及 5 个子方向：`2.1 二分类异常筛查`（含 FROC 与工作点选择）、`2.4 弱监督分类`（MIL/注意力池化）、`2.5 切片到患者聚合`（聚合方式作为变量）、`2.6 长尾与不均衡`、`2.8 可解释与读者研究`。
2. **最关键的缺失**：页内只有「按患者级划分」这条规则（`#workflow` 第 1 点）和「切片级随机划分」这条错误（第 5 点），全页 **`聚合` 出现 0 次、无任何切片级 AUC vs 患者级 AUC 的数值对比、无聚合方式消融**（离线文档 `02-decision.md` §3 第 666 行起有专章、§5 第 720 行有消融清单），而本页自己写「须报告灵敏度、特异度、AUC 与校准」却没说口径。
3. 校准只有术语级描述，Brier/ECE 无词条（页内自认）。
4. 各公开胸片集合（CheXpert / NIH-CXR14 / MIMIC-CXR）的规模与许可未写。

**目标形态**
- `#subdirections` 9 个 `<h3>` + 「子方向 × 指标」表（AUC、AUPRC、灵敏度/特异度在工作点、ECE、FROC、患者级 vs 切片级 Δ）。
- 新增一个「聚合方式消融」小表（max / mean / attention 三行 × 患者级指标三列），可直接给出「同一模型换聚合方式指标掉多少」的模板。
- 1 张任务口径示意图（切片级训练 → 聚合 → 患者级决策）。

**落点**：`direction-classification.html` 插 `#subdirections`；聚合消融表可放在 `#subdirections` 内 2.5 小节末尾，或独立 `id="aggregation-ablation"` 紧跟其后（推荐后者，便于其它页链入）。

---

### 4.3 QUANTIFICATION — 影像组学（`direction-radiomics.html`，源：`docs/taxonomy/03-quantification.md`）

**已有**（3509 字）
- `#history` 表（2012 Lambin 提出 → 2014 Aerts → 2017 PyRadiomics → 2020 IBSI）。
- `#workflow` 五步 15 条：ROI、特征提取、特征筛选、建模与验证、指标与常见错误（含「不要在全集上筛特征再交叉验证」）。
- `#combinations` 4 条（本页组合最多）；`#first-reproduction` 9 条；`#sources` 7 条（含 IBSI 官网、PyRadiomics 文档）。

**缺失**
1. 未提及 5 个子方向：`3.3 可重复性与批次效应`（ComBat / test-retest）、`3.5 生境与亚区`、`3.6 深度影像组学 DLR`、`3.7 delta 与纵向`、`3.8 多组学融合`。
2. IBSI 特征族只有一句「三类特征：强度（一阶统计）、形状、纹理」（`#workflow` 第 2 点），无「特征族 × 常用参数」表（离线 `03-quantification.md` §3.11 第 556 行有）。
3. 无「从 ROI 到模型」最小可复现流水线参数（离线 §3.12 第 587 行有，含可执行 yaml 键名）。
4. IBSI 规范版本号与特征总数：页内两处自标「待核」（`#history` 表第 4 行 + `#first-reproduction` 缺口段）——**这是本方向最硬的待核项**，须按离线文档同版本同口径处理，不得直接填一个总数。

**目标形态**
- `#subdirections` 9 个 `<h3>` + 「IBSI 特征族 × 常用参数」表 + 「从 ROI 到模型」步骤清单（含重采样间距、离散化 bin、PyRadiomics 参数键）。
- 1 张流水线示意图（DICOM → ROI → 重采样/离散化 → 特征 → 筛选 → 模型 → 验证）。
- 明确 03↔04 接缝一句话（delta 特征归组学、建模与删失归预后）。

**落点**：`direction-radiomics.html` 插 `#subdirections`；IBSI 版本号/总数若核实成功，同时改 `#history` 表第 4 行与 `#first-reproduction` 缺口段（两处必须一致）。

---

### 4.4 LONGITUDINAL — 预后预测（`direction-prognosis.html`，源：`docs/taxonomy/04-longitudinal.md`）

**已有**（3879 字，五页中最长）
- `#history` 表（Cox/Kaplan–Meier → 2015 TRIPOD → DeepSurv → 2019 多模态 → 2024 TRIPOD+AI）。
- `#workflow` 五步 18 条：先定结局、数据与样本量（EPV）、建模、评价（C-index/时间依赖 AUC/校准）、常见错误（随访期信息做特征 = 时间泄漏）。
- `#combinations` 3 条；`#first-reproduction` 9 条；`#sources` 6 条（含 TRIPOD、DeepSurv、Peduzzi EPV）。

**缺失**
1. 未提及 3 个子方向：`4.4 纵向轨迹建模`（joint model）、`4.8 临床效用`（决策曲线 / net benefit）、`4.9 试验富集`。
2. **时间泄漏只有文字警告，没有可勾选清单**（离线 `04-longitudinal.md` §5 第 516 行、§8 第 666 行有两版可勾选清单），而这是本方向最容易被审稿打回的点。
3. 无「结局定义 × 必报指标 × 验证设计」三列表（离线 §7 第 649 行有）。
4. Kaplan–Meier / Cox 原始文献年份仍写「待核」（`#history` 表第 1 行，两处标注）。

**目标形态**
- `#subdirections` 9 个 `<h3>` + 三列表 + **时间泄漏可勾选清单**（10–12 项，checkbox 用 `<ul>` + 现有样式，不引 JS 依赖）。
- 1 张时间轴示意图（基线影像 → 治疗 → 随访时点 → 事件/删失）。

**落点**：`direction-prognosis.html` 插 `#subdirections`；时间泄漏清单建议独立 `id="leakage-checklist"` 紧接其后（可被 02/03 页链入）。

---

### 4.5 GENERALIZATION — 迁移学习与域泛化（`direction-domain-generalization.html`，源：`docs/taxonomy/05-generalization.md`）

**已有**（3723 字）
- `#history` 表（4 行：2015 批归一化 → 2015 域对抗训练 → 2018 跨院胸片实证 → 2021 nnU-Net 强基线）。
- `#workflow` 五步 17 条：先定义「域」、**先建不微调外部基线**、再谈方法、评价（衰减 Δ）、常见错误。
- `#combinations`：本页**一条都写不成**（缺 `segmentation → domain`、`radiomics → domain`），只有「暂时不能写」说明。
- `#first-reproduction` 8 条；`#sources` 6 条。

**缺失**
1. 未提及 5 个子方向：`5.4 测试时适应 TTA`、`5.5 联邦与分布式多中心`、`5.7 跨人群/亚组公平性`、`5.8 性能衰减量化`、`5.9 few-shot/零样本`。
2. 「先建不微调外部基线」目前是普通要点（第 2 步），未升级为**强制协议块**（离线 §5.0 第 51 行写死为骨架）。
3. 无「域偏移类型 × 可用数据 × 推荐方法」决策表（离线 §7 第 768 行有）、无统一衰减报告模板（离线 §8 第 794 行有）。
4. 两个公开数据集的样本量/类别数/许可未写。

**目标形态**
- `#subdirections` 9 个 `<h3>` + 决策表（跨设备/跨协议/跨人群 × 有无目标域标签 × 推荐方法）+ 统一衰减报告模板表（源域 / 目标域 / 基线 / 适配后 / Δ / CI）。
- 「不微调外部基线」升级为带样式的 callout 协议块（沿用 `.callout`）。
- `#combinations` 补齐到 4 条（预后+域泛化、分割+域泛化、组学+域泛化），依赖 §3.2 补边。

**落点**：`direction-domain-generalization.html` 插 `#subdirections`；`#workflow` 第 2 点改为指向新协议块的锚点。

---

## 5. 建议执行顺序

1. **先补数据层（不写正文也能做，风险最低）**：`glossary-graph.json` 加 7 条边 → `glossary.html` 加 6 类词条 → 跑 `build_navigation.py` 重建 `search-index.js` / `glossary-data.js` / 各页 `<nav>`。这一步会自动关闭 18 条缺口里的 10 条。
2. **再补结构层**：五页各插 `<section id="subdirections">` 空骨架 + TODO 占位，先保证导航可达、可构建（`python server.py` 起 8766 端口逐页点开）。
3. **再补正文层**（逐方向、一次一个）：以 `docs/taxonomy/0X-*.md` 对应章节为唯一素材源（体量大，必须按方向拆卡，禁止一次改五页）。
4. **最后统一核对**：五页方向名/术语/数字与 `docs/taxonomy/*.md`、`docs/TAXONOMY.md` 三处一致；无 TODO 残留；无死链；移动端断点正常。

---

## 6. 待确认（需 Yanz 定，本卡不替你决定）

| # | 问题 | 选项 | 影响 |
|---|---|---|---|
| Q1 | 子方向层做到多深？ | **A. 每页 9 个子方向各一段（约 150–250 字/个，总增约 8–11k 字/页）** / B. 只做「子方向索引表 + 各一行摘要」（增约 1k 字/页） / C. 每个子方向再展开 2–4 个细分主题（对齐离线文档 45 子方向 × 171 主题，需新增页面而非单页） | A 是「补齐缺口」的最小完整解；C 会让单页变成 5 个专题站 |
| Q2 | 工程侧改动是否本轮一起做？ | **A. 一起做**（补 7 条图谱边 + 6 类词条 + 导航加「研究方向」入口，改 `glossary-graph.json` / `glossary.html` / `build_navigation.py`） / B. 本轮只写内容，工程改动另开卡 | 选 B 时五页「可组合方向」与「词典待补」共 10 条缺口无法关闭 |
| Q3 | 待核数字（IBSI 版本号与特征总数、规则法年份、Cox 原始年份、MSD 472/484）怎么处理？ | **A. 先派调研卡去核，核不到就保留「待核」并写原因** / B. 直接删除这些数字不留痕 | 站内规范（`AGENTS.md`）要求「无源标待核」，推荐 A |

---

## 7. 附录：核查命令与实测输出（可复现）

```bash
cd "E:/idea/medical-imaging-learning"

# 1) 五页结构一致性与规模
for f in direction-*.html; do
  echo "$f svg=$(grep -c '<svg' $f) img=$(grep -c '<img' $f) table=$(grep -c '<table' $f) aria-current=$(grep -c 'aria-current' $f)"
done
# 实测：五页均 svg=0 img=0 table=2 aria-current=0

# 2) 五页可视正文字数（去标签后）
# 实测：seg 3605 / cls 3680 / rad 3509 / prog 3879 / dom 3723

# 3) 缺口条目与待核字样计数
python -c "import glob;print([(f,open(f,encoding='utf-8').read().count('待核')) for f in sorted(glob.glob('direction-*.html'))])"
# 实测：cls 1 / dom 1 / rad 3 / prog 4 / seg 3，合计 12 处（grep -c 按行统计只报 11 行，见 §3.5）
# 「本页待核 / 缺口」条目：seg 4 / cls 3 / rad 4 / prog 4 / dom 3，合计 18 条

# 4) 图谱边
python -c "import json;d=json.load(open('glossary-graph.json'));five={'segmentation','classification','radiomics','prognosis','domain'};print(len(d['nodes']),len(d['edges']));print([e for e in d['edges'] if e['source'] in five and e['target'] in five])"
# 实测：65 75 → 五方向之间仅 1 条 {'source':'segmentation','target':'classification','type':'contrast'}

# 5) 词典词条与死链
python -c "import json;g=open('glossary-data.js',encoding='utf-8').read();i=g.index('window.GLOSSARY_TERMS');s=g.index('=',i)+1;obj,_=json.JSONDecoder().raw_decode(g[s:].lstrip());print(len(obj))"
# 实测：65 条；五页引用的 37 个 #anchor 全部存在，缺的是 hd95/assd/icc/brier/ece/竞争风险/时间依赖AUC/域适应分类

# 6) 导航定义
grep -n "NAV_ITEMS" -A 6 build_navigation.py   # 实测 11-16 行共 7 项，无方向入口

# 7) 离线素材是否上站
grep -ril "taxonomy" *.html *.js               # 实测：无输出（378KB 分类文档从未进站）
```
