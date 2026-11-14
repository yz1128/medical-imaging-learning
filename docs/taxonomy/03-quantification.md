# 03 / QUANTIFICATION — 影像组学（细分）

> 文档定位：把 03 方向的 9 个子方向各自再细分一层，每个细分主题给出「代表方法/工具 → 必报指标 → 坑 → 来源」，目标是把每个主题都能落成一次可执行的实验。
> 与 `docs/TAXONOMY.md` 的关系：本文是 03 的**事实源**，总纲只允许引用、不允许改写数值。
> 与 04 / LONGITUDINAL 的关系：**delta 与纵向特征归 03，建模与删失归 04**（接口契约见 §3.10）。
> 与 05 / GENERALIZATION 的关系：**跨中心特征可重复性的"测量与校正"归 03**，模型在跨中心下的性能衰减归 05（§3.10.2）。
> 核实日期：2026-11-13。所有 DOI 由 Crossref API 逐条取回标题/期刊/年份比对（脚本与全量结果见 §3.14 末），IBSI 条目取自官方在线手册的章节锚点，PyRadiomics 条目取自仓库源码行号。
> **修订 v1.2（2026-11-13，rework）**：① §3.0.1 删去无来源的跨族特征合计（原值与被删位置见 `docs/TAXONOMY-REWORK.md` B1），改为逐族照抄表 2 + 明确统计范围（详见该节注）；② §3.7.3 交付契约「另加三列」改为**四列**（`ibsify_name`、`delta_value`、`parameter_hash`、`feature_spec_version`）；③ §3.9.1–§3.9.3 补齐「方法 / 必报 / 坑 / 来源」四段；④ §3.10.1 与 §3.13.2 的 ComBat 归口与 04 统一（03 交付原始特征 + `scanner_meta`，04 在训练折内拟合）；⑤ §3.13.3 增特征数口径待核条目。结构未变（9 子方向 × 3 细分主题 = 27）。

## 0. 怎么读这份文档

### 0.1 状态标记（与 04 一致，全文统一）

| 标记 | 含义 |
|---|---|
| ✅ | 已核实：指南原文 / 官方手册章节 / 源码行号 / Crossref 校验过的文献 |
| ⚠️ | 待核：来源存在但细节未逐字核对，或数值取自二次文献 |
| ❌ | 未找到：查过但没有可引用来源，不用常识补 |
| ⚡ | 冲突：多来源给的建议不一致，两者并列，不替读者裁决 |

### 0.2 本文的强制约定（工程写死项，来源标"项目约定"）

这些不是文献结论。文献里另有做法的，可以改这份表并升版本号，但不允许在具体实验里悄悄换。

| 约定 | 值 | 理由 / 出处 |
|---|---|---|
| 特征命名 | 必须用 IBSI 命名语法（族缩写 + 参数下标），并注明 IBSI 族永久 ID | 同名特征在不同参数下完全不同；语法见 [S4] 章 04 `#feature-nomenclature` |
| 特征版本 | `feature_spec_version` = 参数清单（重采样/插值/重分割/离散化/滤波/软件版本）的 hash；改任一参数即升版本 | 参数一改数值不可比；IBSI 报告项 50a–56c、61 要求逐项写出 [S4] |
| 离散化 | 校准强度单位（CT 的 HU、PET 的 SUV）用 **FBS**，起始值 = 重分割下界；任意强度单位（原始 MRI、多数滤波图）用 **FBN** | IBSI 推荐表：任意单位下 FBS 标 ✕ [S2] Table 1 |
| 重采样 | 各向同性 1×1×1 mm；图像用 B-spline；**掩膜用最近邻**（若用三线性须按 δ=0.5 二值化并报告） | 各向同性是纹理特征旋转不变的前提 [S2] `#interpolation`；掩膜插值规则 [S2] `#roi-interpolation` |
| ICC 口径 | 主模型特征必须报 ICC(2,1) 与 CCC，且只能用**重复扫描 / 重复分割**这类不含结局的数据算 | 用结局做稳定性筛选等于标签泄漏 [S30]；ICC 模型选择见 [S17][S18]，CCC 见 [S19] |
| 交付前 QC 门 | 零方差特征、缺失率 >5% 的特征、ICC(2,1) < 0.75 的特征默认不进主模型（只进敏感性分析） | 项目约定；阈值 0.75 是可执行的工程门槛，不是文献强制值 |
| 参数清单随模型版本化 | 模型文件旁必须存 `radiomics_params.yaml` + 软件版本 + 提交号 | CLEAR 22/23/55 条要求参数与脚本可获取 [S45] |

### 0.3 文献与规范来源索引

正文用 `[S#]` 引用，完整清单（含 DOI/URL 与核实方式）见 §3.14。规范类来源（IBSI 手册、CLEAR）用**章节锚点**引用，可直接点开复查。

---

## 3.0 骨架：IBSI 的标准术语、特征族编号与处理链

这一节是 3.1–3.9 的地基。任何子方向说"特征"时，指的是下表里的族 + §3.0.2 的参数下标。

### 3.0.1 特征族清单（族名、永久 ID、处理需求与逐族特征数）

IBSI 手册第 03 章表 2 给出 11 个族、每族的特征数、是否需要形态掩膜（morph.）、是否需要强度掩膜（int.）、是否需要离散化（discr.）[S3]。下表「特征数」列**逐格照抄表 2**，口径与统计范围见本表下方注（**本表不给跨族合计**）：

| # | 特征族 | 缩写 | IBSI 永久 ID | 特征数 | 需形态掩膜 | 需强度掩膜 | 需离散化 |
|---|---|---|---|---|---|---|---|
| 1 | morphology 形态学 | MORPH | `HCUG` | 29 | ✔ | ✔ | ✕ |
| 2 | local intensity 局部强度 | LI | `9ST6` | 2 | ✕ | ✔ | ✕ |
| 3 | intensity-based statistics 强度统计 | IS, STAT | `UHIW` | 18 | ✕ | ✔ | ✕ |
| 4 | intensity histogram 强度直方图 | IH | `ZVCW` | 23 | ✕ | ✔ | ✔ |
| 5 | intensity-volume histogram 强度-体积直方图 | IVH | `P88C` | 5 | ✕ | ✔ | ✔（更细） |
| 6 | grey level co-occurrence matrix | GLCM, CM | `LFYI` | 25 | ✕ | ✔ | ✔ |
| 7 | grey level run length matrix | GLRLM, RLM | `TP0I` | 16 | ✕ | ✔ | ✔ |
| 8 | grey level size zone matrix | GLSZM, SZM | `9SAK` | 16 | ✕ | ✔ | ✔ |
| 9 | grey level distance zone matrix | GLDZM, DZM | `VMDZ` | 16 | ✔ | ✔ | ✔ |
| 10 | neighbourhood grey tone difference matrix | NGTDM | `IPET` | 5 | ✕ | ✔ | ✔ |
| 11 | neighbouring grey level dependence matrix | NGLDM | `REK0` | 17 | ✕ | ✔ | ✔ |

**特征数口径（⚠️ v1.2 修订：原正文的跨族合计无来源，已删除）**

- 上表「特征数」列逐格取自 **[S3] 表 2**（IBSI 手册第 03 章；本次抓取自 `ibsi.readthedocs.io/en/latest/03_Image_features.html`，2026-11-13，Read the Docs 上该手册只有 `latest` 一个版本标签，没有打数字版本号）。表 2 的列定义原文是 *"the number of features in the document"*，即**该章载明的特征数**——不是软件实现数，也不是派生特征数。
- 逐族之和 = 29+2+18+23+5+25+16+16+16+5+17 = **172**（**这是本文的算术，不是手册原文的数字**）。对该页做全文检索（`in total`、`total of`、`number of features`，以及"总特征数"类表述）均无「跨族合计数」语境命中——**手册没有给出合计数**（检索记录见 `.research-cache/taxonomy-rework-evidence.json` 的 `ibsi_page_search`）。
- 另一处常被引用的口径是论文摘要：[S1]（Radiology 2020，PMID 32154773）摘要称 *"standardize a set of 174 radiomic features"*（174 为原文数字），phase I 由这 174 个基础特征派生 487 个。它与表 2 的 172 属**不同统计范围**（论文「基础特征集」 vs 手册「章内载明数」），两者差异的原因本次**未核实** ⚠️。
- 结论：**本项目不写「IBSI 共 N 个特征」这类单一总数**。引用时按族名 + 上表逐格数字，并注明手册版本；**精确计数待按指定版本核实** ⚠️（若期刊要求钉 IBSI 版本，须在下一次修订时按该版本手册逐族重核后写入）。
- 另记一条方法差：用正则从该章各族的特征小节标签（`F_{族.特征}`）去重计数得 171，与表 2 之和 172 不一致——这是「标签计数」与「表 2 声明数」两种口径的差别，**两者都不能单独充当权威总数**，故本文不采用其中任何一个作为总数。3.1–3.9 的主题划分不依赖精确特征数量。
- 族缩写与永久 ID 取自 [S4] `#abbreviating-feature-families`；掩膜/离散化需求取自 [S3] 表 2。

IVH 一族的脚注：其离散化比纹理族更细，不能与 IH/纹理共用同一套 bin [S3] 表 2 脚注 b。

各族的**原始定义**在 IBSI 章首被逐一指明，且 IBSI 在部分族里**修正了原始定义的错误**（例：NGLDM 的 dependence count entropy/energy 原文用计数而非概率，IBSI 改为概率归一化 [S3]）：
GLCM ← Haralick 1973 [S10]；GLRLM ← Galloway 1975 [S11]；NGTDM ← Amadasun & King 1989 [S12]；NGLDM ← Sun & Wee 1983 [S13]。整份特征集本身建立在 Aerts 等的影像表型特征集之上 [S3][S51]。
含义：**引用"原始文献的定义"时必须同时说明是原文版还是 IBSI 修正版**，两者数值不同。

### 3.0.2 命名语法（写死，避免"entropy"歧义）

IBSI 命名 = 特征名 + 下标；下标**只写会引起歧义的部分**，按固定顺序：① 族缩写（必填）② 聚合方式 ③ 模态/数据来源/转换/ROI ④ 空间滤波器及参数 ⑤ 插值算法与各向同性间距 ⑥ 重分割范围/离群值过滤 ⑦ 离散化方法与参数 ⑧ 特征自身参数（如 distance）[S4] `#feature-nomenclature`。

手册给的规范示例（原文照抄）：同一"entropy"在两种设置下应写作 *entropy*<sub>IH, CT, FBS:25HU</sub> 与 *entropy*<sub>RLM, PET, FBN:32</sub> [S4]。
聚合方式也有固定缩写码，例如 `2D:avg`=`BTW3`、`3D:avg`=`ITBB`、`3D:mrg`=`IAZD`、`2.5D`=`62GR`、`3D`=`KOBO` [S4] `#abbreviating-feature-aggregation`。

**本项目写死**：特征表里存三段——`ibsify_name`（按上语法拼出的完整名）、`parameter_hash`、`feature_spec_version`。只有 `ibsify_name` 可读，`parameter_hash` 用来判断两次实验能否合并。

### 3.0.3 影像处理链（顺序不能改）

IBSI 图 1 的固定顺序：数据转换（SUV/ADC 等）→ 采集后处理（去噪、非均匀性校正、抗锯齿）→ 分割 → **插值** → 重分割 → ROI 提取 → **强度离散化** → 特征计算 [S2]。每一环都有对应的必报条目（50a–56c、62–71），见 §3.9.1。

三条**必须固定**的参数轴（不固定则特征不可复现，这是 03 全部子方向的共同前提）：

1. **插值**：目标间距 + 算法（+ 网格对齐方式：fit-to-grid / align origins `SBKJ` / align centers `3WE3`）。IBSI 明说"目前没有明确证据表明上采样还是下采样更好"，且算法选择**无共识**；三线性是保守选择，最近邻会产生块状伪影并偏置局部纹理，三线性/三次样条在陡峭强度过渡处可能超范围 [S2] `#interpolation-algorithms`。
2. **重分割**：范围法或 σ 法，边界值必须写 [S4] 条目 55、56c。重分割改变的不只是像素集合，还改变 FBS 的起点。
3. **离散化**：FBN（固定 bin 数）vs FBS（固定 bin 宽度），公式见 [S2] `#fixed-bin-number` / `#fixed-bin-size`。IBSI 推荐表：校准单位 + 有重分割范围 → FBN ✔ FBS ✔；无重分割范围 → FBS ✕；任意单位 → 只有 FBN ✔ [S2] Table 1。PET 上的实证：同一个"纹理"在不同 SUV 离散化下差异足以改变预后结论 [S14]。

⚠️ **实现差异（最容易踩）**：PyRadiomics 的 FBS 与 IBSI 的 FBS **不是同一个算法**——PyRadiomics 用 floor 除法（IBSI 用 ceil 语义的等价形式），并且**bin 边界从 0 起等距**（IBSI 从 ROI 最小强度起算）[S8] `imageoperations.py:96-104` 的 note 原文承认这两点差异。含义：同一个 `binWidth=25` 在两套实现下特征值不同，跨工具合并特征前必须先在对齐的数字体模上核对。

### 3.0.4 "IBSI 合规"的判定标准（不要自封）

IBSI 手册对"软件合规"的定义：**当且仅当**能复现数字体模（digital phantom）的全部特征基准值，并且在 CT 体模的**至少一种**处理配置下复现基准值；审稿人可以要求提供该软件的 compliance spreadsheet [S4] 脚注 11。
含义：写"使用 PyRadiomics，因此符合 IBSI"是错的；正确写法是"软件 X v Y，IBSI 数字体模复现结果见附件"（条目 59）。

---

## 3.1 子方向一：IBSI 特征族与标准化

**这个子方向回答**：我算出来的"entropy"到底是什么？换台机器、换个参数、换个软件还一样吗？

### 3.1.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | 一份"特征字典"：IBSI 名 + 参数下标 + `parameter_hash` + 是否在体模上复现过 |
| 判定标准 | 以 IBSI 手册的特征定义与参考值为准；定义有分歧时并列 [S1][S2] |
| 必报 | 软件与版本、IBSI 合规状态（条目 59）、参数清单（50a–56c）、聚合方式（62–71） |

### 3.1.1 数字体模一致性验证（可独立成工程任务）

- **方法**：用 IBSI 数字体模（含 2D/2.5D/3D 三种聚合的参考值）与 CT 体模跑一遍本单位的提取链，逐特征比对参考值与容差 [S3]（每个特征都附 `value`/`tol.`/`consensus` 三列，例如 NGLDM dependence count entropy 3D 参考值 4.4、consensus=very strong）。
- **工具**：PyRadiomics [S6]、MIRP（面向标准化的 Python 实现）[S53]，两套互校。
- **必报**：通过/失败特征清单、失败原因（参数不一致 / 定义不一致 / 数值精度）、software compliance spreadsheet。
- **坑**：
  1. 只跑自己关心的 20 个特征就宣称"合规"——合规是全族复现 [S4] 脚注 11。
  2. consensus 等级为 weak 的特征**没有参考值，不该用** [S3] 章首段。
  3. 2025 年仍有研究显示不同 IBSI 兼容平台在数字体模上存在偏差 [S52]（具体偏差清单 ⚠️ 待核原文表）——"兼容"是逐特征结论，不是一次性认证。
- **来源**：[S3][S4][S52][S53]

### 3.1.2 滤波器族与卷积滤波标准化

- **方法**：小波（PyRadiomics 默认 `wavelet='coif1'`、`start_level=0`、`level=1`，产出 LLL/LHL/… 8 个子带）[S8] `imageoperations.py:845-847`；LoG（`sigma` **必须显式给**，不给就不算 LoG）[S8] `:784-788`；另有 square / squareroot / logarithm / exponential / gradient / LBP2D / LBP3D 共 10 种图像类型 [S8] `:745-1169`。滤波器的标准化由 IBSI 第二部分覆盖（卷积滤波的可复现基准）[S5]。
- **必报**：滤波器名 + 全部参数（小波基/层数、σ 列表、LBP 半径）、图像类型清单（CLEAR 24）[S45]。
- **坑**：
  1. 不同软件的小波实现（SWT vs DWT、边界延拓）不同，特征不能跨软件合并 ⚠️（可复现基准见 [S5]，具体差异待核）。
  2. LoG 的 σ 单位是**毫米**不是体素 [S8] `:784`；在未重采样的数据上用 σ=2 会因层厚不同而实质不同。
  3. 滤波器族的特征数随子带数线性膨胀（8 子带 × 每族特征数），不做预注册就变成"多重比较机器"。
- **来源**：[S5][S8][S45]

### 3.1.3 命名与版本治理

- **方法**：按 §3.0.2 语法生成名；用 IBSI 永久 4 位 ID 做族级校验（防止 `GLDM`/`NGLDM` 混写）。
- **必报**：`ibsify_name`、`parameter_hash`、`feature_spec_version`、软件版本与提交号。
- **坑**：**PyRadiomics 的 `GLDM` 就是 IBSI 的 `NGLDM`**（neighbouring grey level dependence matrix，Sun & Wee 定义 [S13]），两边的 `GLDM` 缩写会在跨文献整理时静默错配；同时 PyRadiomics 的 8 个特征类（firstorder / glcm / gldm / glrlm / glszm / ngtdm / shape / shape2D）**不覆盖** IBSI 的 local intensity、IVH、GLDZM 三族，即 11 族里缺 3 族 [S3][S6]（类清单经仓库源码核对）。
- **来源**：[S3][S4][S6][S13]

---

## 3.2 子方向二：分割敏感性分析

**这个子方向回答**：特征里有多少是"肿瘤本身的",有多少是"谁勾的、用什么模型勾的"？

### 3.2.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | 每个特征的稳定性画像：ICC + 随边界扰动的相对变化曲线 |
| 判定标准 | 用**重复分割/重复扫描**（不含结局）估计稳定性；ICC(2,1) 为主，CCC 并列 [S17][S19] |
| 必报 | 勾画人数与经验、共识流程（条目 48b [S4]）、Dice、每特征 ICC 与 CI、扰动实验中失效特征清单 |

### 3.2.1 观察者间扰动下的 ICC（最小可执行版）

- **方法**：≥3 名读者独立勾画同一批（≥20 例）→ 每特征算 ICC(2,1)（双向随机、绝对一致性），报点估计 + 95% CI；用 McGraw & Wong 的模型选择规则说明为什么不是 ICC(1,1) [S18]。
- **必报**：读者数、每例是否重复、ICC 模型与定义（consistency vs absolute agreement）、失效特征比例。
- **坑**：
  1. 只报"平均 ICC 0.87"——ICC 依赖样本间方差：队列越异质 ICC 越高，跨队列比较 ICC 无意义 [S17]。
  2. ICC 用 consistency 而实际关心的是绝对一致性（换读者后数值是否同等）[S17]。
  3. 用 ICC 挑特征时偷偷用了结局 → 泄漏（[S30]，与 04 §5.3 S2 同一条）。
- **来源**：[S17][S18][S30]

### 3.2.2 自动分割 vs 手工分割的特征漂移

- **方法**：固定同一批病例，比较手工掩膜与自动掩膜（含其版本号）下特征差：报告每特征 |Δ|/SD 与 Bland–Altman 界限；Traverso 等系统量化了观察者间变异与预处理对特征敏感性的叠加效应 [S16]。
- **必报**：分割 Dice/HD95、特征层面的一致性（ICC 与 CCC 并列）、哪些特征对边界最敏感（通常形状类与高阶纹理类）。
- **坑**：
  1. 只报 Dice 就宣称"分割够好"——Dice 0.9 仍可能让纹理特征漂移 20%+ ⚠️（量级需按本队列实测，勿引用二手数字）。
  2. 自动分割模型在外部数据上退化 → 特征漂移被误读成"生物学差异"（与 01→03 的接口，见 §3.10.3）。
- **来源**：[S16][S19]

### 3.2.3 分割不确定性的传播（概率掩膜）

- **方法**：用概率掩膜（模型 softmax 或蒙特卡洛 dropout 采样）生成 N 个二值掩膜 → 每例得到特征分布 → 报特征值的**类内 SD** 与"跨掩膜 ICC"；二值化阈值 δ 必须报告（IBSI 对掩膜插值的部分体积也要求 δ，常用 0.5 [S2] `#roi-interpolation`）。
- **必报**：采样数 N、δ、每特征 SD/ICC、对下游模型性能的影响（ΔAUC 或 ΔC-index 的分布）。
- **坑**：把 N 个掩膜的特征**取平均**后再建模，会同时丢掉不确定性并制造"平滑特征"；正确做法是把不确定性作为特征（SD）或做敏感性分析。
- **来源**：[S2][S16]

---

## 3.3 子方向三：可重复性与批次效应

**这个子方向回答**：同一台机器重扫一次、换一家医院，特征变多少？变的那部分能不能被校正，校正会不会把信号一起删掉？

### 3.3.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | 重复性表（test-retest ICC/CCC）+ 批次诊断图 + 校正前后对照 |
| 判定标准 | 特征可分三类：稳定（ICC 高）/可校正（批次可解释）/丢弃（不可校正且不稳定） |
| 必报 | 扫描仪元数据（厂商/机型/管电压/层厚/重建核）、批次定义、校正方法与其参数估计样本（**必须写明是不是只用训练折**） |

### 3.3.1 Test–retest 重复性（同机、短间隔重扫）

- **方法**：同一患者短时间内两次扫描（同协议）→ 每特征 ICC 与重复测量系数；Balagurunathan 等在 CT 上给出过"特征重复性与预后价值并存/不并存"的实证框架 [S15]。
- **必报**：重扫间隔分布、ICC 与 CCC、按特征族汇总的稳定率。
- **坑**：
  1. 用同一掩膜在两幅图上算 ICC 会**低估**真实变异（真实场景里掩膜也会重勾）[S16]。
  2. 重扫间隔太长 → 生物学变化混进"重复性"误差。
- **来源**：[S15][S16]

### 3.3.2 多中心协调（ComBat 及其扩展）

- **方法**：ComBat 的经验贝叶斯位置/尺度校正 [S20]；影像组学专门验证：PET [S22]、CT [S23]、MR [S24]；体模 + 患者双数据集验证 [S25]；多模态分布与多批次场景的扩展 [S26]；神经影像领域的标准实现与注意事项 [S21]。
- **必报**：批次变量定义、协变量保护项、每特征的批次前后分布（如批次间 SMD）、校正前后下游性能。
- **坑**：
  1. **批次与结局混杂时 ComBat 会连生物学信号一起删**（校准的前提是批次效应与生物学可分离）。这是本子方向最大的坑，必须先用"批次 × 结局"交叉表证明可分离 ⚠️（专门的可识别性文献 ❌ 未找到，见 §3.13）。
  2. 把结局放进协变量矩阵 → 标签泄漏（与 04 §5.2 N3 同一条）。
  3. 用**全数据集**估计 ComBat 参数 → 外部验证失效（04 §5.2 N2）。本项目写死：参数估计只用训练折；若 03 在全数据上做过，04 必须当作已泄漏并要求 03 重出原始特征。
  4. ComBat 假设特征在同一批次内近似高斯，重尾特征（如熵、cluster shade）校正后可能失真 [S26]。
- **来源**：[S20][S21][S22][S23][S24][S25][S26]

### 3.3.3 采集/重建参数敏感性（"参数指纹"）

- **方法**：把管电压、层厚/间距、重建核、迭代重建强度、扫描仪厂商作为因子，在**体模**上做多水平实验，量化每个特征的参数敏感度（可算 η² 或每因子的相对变化）。IBSI 采集与重建报告条目（14/15/29/30/31a–31c/32a–32c）正是为这类混杂准备的最小元数据集合 [S4]。
- **必报**：因子水平表、每特征敏感度排序、"高敏感特征在建模前剔除"的规则。
- **坑**：批次（中心）与参数（层厚）高度共线，ComBat 校正后"中心差异消失"可能只是把层厚差异抹掉，生物学差异仍在但被压平——必须用体模数据单独估批次效应量。
- **来源**：[S4][S25]

---

## 3.4 子方向四：特征筛选与建模

**这个子方向回答**：§3.0.1 的 11 个 IBSI 特征族（逐族计数之和 172，口径见该节注）再叠加滤波与参数变体后会膨胀到上千列，怎么变成 5 个变量，且这 5 个变量不是"看着答案挑的"。

### 3.4.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | 可复现的筛选流水线（预注册 + 折内执行） |
| 判定标准 | 一切涉及结局的选择（单因素 p、LASSO、mRMR、最优 cut-off）**只能在内层 CV 内** |
| 必报 | 变量数 / 事件数（EPV）、按 Riley 的最小样本量核算、外层 CV 折数与重复次数、每折被选中的特征频率 |

### 3.4.1 无监督降维与去相关（预注册）

- **方法**：方差过滤 → 相关聚类（|r|>0.9 合并，保留其一并记录规则）→ PCA（可选）。全部参数在**训练折内**拟合。
- **必报**：被合并的特征对、保留/丢弃规则、PCA 的解释方差与载荷。
- **坑**：在全集上算相关系数/方差/PCA → 验证折信息进入训练（[S30][S31]，与 04 §5.2 N1 同一条）；PCA 在影像组学里通常**降低**可解释性而提升有限，若无增量就应报告负结果。
- **来源**：[S30][S31]

### 3.4.2 有监督筛选：mRMR / LASSO / 稳定性选择

- **方法**：mRMR（最大相关最小冗余，互信息准则）[S27]；LASSO（L1 惩罚，同时做选择与收缩）[S28]；稳定性选择（子采样 + 选择频率阈值，理论上给出选择错误控制）[S29]。三者都必须**在内层 CV 的每一折内**重跑。
- **必报**：每折选择的特征集合与频率、超参（λ 的选取曲线与规则：1-SE 还是 min）、随机种子与折结构。
- **坑**：
  1. **全集筛选 + 事后 CV**：误差估计偏乐观，这是 Varma & Simon 的经典结论 [S30]，也是影像组学最高频的泄漏形态 [S31][S32]。
  2. 稳定性选择的"选择频率"在特征高度相关时不稳定（相关特征互相顶替），报频率时必须同时报特征的聚类归属 [S29]。
  3. LASSO 的 λ 用测试集挑 = 双重使用；且 LASSO 在 n≪p 时选出的特征数受 n 限制，不等于"重要特征有 n 个"。[S28]
- **来源**：[S27][S28][S29][S30][S31][S32]

### 3.4.3 嵌套 CV、样本量与校准（把"能不能信"写清）

- **方法**：外层 CV 只做评估、内层 CV 做筛选与调参（与 04 §4.7.3 同一套规范）；样本量按 Riley 2020 的最小样本量框架核算，而不是只数 EPV=10 [S33][S34]；二分类报校准曲线与 ECE 类指标，生存报时间点校准 [S35]。
- **必报**：外层/内层折数与重复次数、每个模型的 EPV 与 Riley 核算过程、AUC/C-index 的折间均值±SD、校准斜率与截距、DeLong 检验（同一数据上比较两个 AUC 时）[S36]。
- **坑**：
  1. 报"交叉验证 AUC"却不说是外层还是内层（内层是调参用的，不能当性能）。
  2. 影像组学常见 p≫n，AUC 的 CI 极宽却只报点估计。
  3. 只报判别不报校准；校准问题在 [S35] 被称为预测分析的"阿喀琉斯之踵"。
- **来源**：[S33][S34][S35][S36]

---

## 3.5 子方向五：生境与亚区影像组学（habitat / sub-region）

**这个子方向回答**：把肿瘤当成"一整块"是不是浪费了空间异质性？把肿瘤切成若干亚区后，哪些亚区的特征携带信息？

### 3.5.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | 生境图（每例一张标签图）+ 生境级特征表 + 与全 ROI 特征的增量对比 |
| 判定标准 | 生境定义必须可复现：特征空间、聚类算法、k、初始化、种子、样本池 |
| 必报 | 聚类所用特征清单（与参数）、k 的选择依据、每生境体素占比与例数、生境级特征的稳定性、与全 ROI 模型的增量（ΔAUC/ΔC-index + 校准） |

### 3.5.1 体素级聚类生境（voxel-wise habitat）

- **方法**：对 ROI 内每个体素取多参数/多纹理特征 → 聚类（k-means / GMM / 层次）→ 每例得到生境标签图；Wu 等在灌注 MRI 上用瘤内空间异质性预测新辅助化疗后的无复发生存，是"生境 = 预后因子"的代表性证据 [S37]；Napel 等把 radio(geno)mics、深度学习与 habitats 并列为三类范式 [S38]。
- **必报**：聚类特征与标准化方式、k 与选择准则（轮廓系数/肘部/预注册固定值）、初始化与种子、生境体积占比、生境级特征与结局的关联（含多重比较校正）。
- **坑**：
  1. **在全体素池上拟合聚类**（把所有病人体素混一起）→ 病人之间互相泄漏，且聚类中心被大体素肿瘤主导；正确做法是记录"全局聚类中心"作为固定词典，或按病人聚类后做生境匹配并说明。
  2. k 用结局调 → 过拟合；k 用轮廓系数调 → 与结局无关但仍需固定并报告（两者都可，关键是先定后看）。
  3. 生境标签对重采样与离散化极其敏感（体素级特征本身就是离散化后的量）→ 必须先过 §3.2/§3.3 的稳定性门。
- **来源**：[S37][S38]

### 3.5.2 亚区分割：瘤内分区与瘤周环

- **方法**：以距离变换把 ROI 分为核心/中间/边缘（或按固定 mm 的瘤周环），每区独立提特征；Braman 等在乳腺 DCE-MRI 上同时建模瘤内与瘤周 radiomics 预测 pCR [S39]。
- **必报**：环的宽度（mm，不是体素）、是否重采样后再扩环（必须声明顺序）、每区体素数下限、瘤周与瘤内特征的共线性。
- **坑**：瘤周环宽度用体素单位 → 不同层厚的病人拿到不同物理宽度；扩环后再重采样会让环宽随插值变化（IBSI 顺序是先插值后处理 ROI [S2]）。
- **来源**：[S2][S39]

### 3.5.3 生境的空间指标（不只是"每区特征"）

- **方法**：生境的体积占比、生境间边界长度/接触面积、生境的空间聚集度（如 Moran's I 类空间自相关，IBSI 在 local intensity 族里给了 Moran's I 与 Geary's C 的定义 [S3]）、生境到瘤边的距离分布。
- **必报**：指标定义与邻域定义（距离范数：Manhattan `LIFZ` / Euclidean `G9EV` / Chebyshev `PVMT` [S3] `#grid-distances`）、与体积的相关性（避免把"肿瘤大"当"异质性高"）。
- **坑**：空间指标与肿瘤体积高度相关；不报偏相关就会把"大肿瘤预后差"包装成"异质性预后差"。
- **来源**：[S3]

---

## 3.6 子方向六：深度影像组学（DLR）

**这个子方向回答**：让网络自己学表征，比手工特征（§3.0.1 的 11 族，逐族计数之和 172）强多少？代价（可解释性、可复现性、样本量）能不能接受？

### 3.6.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | DLR 表征 + 与手工特征的**同划分、同指标**对照表 |
| 判定标准 | 性能必须与手工特征基线在同一外层 CV 划分下比较；分类报 AUC+校准，生存报 C-index（Harrell 与 Uno 并列，见 04 §10） |
| 必报 | 网络结构、输入（是否含掩膜）、预训练权重的来源与是否用过本数据集、增强策略、早停规则、种子与重复次数、参数量、每折 AUC/C-index 的均值±SD |

### 3.6.1 端到端 CNN 特征 vs 手工特征

- **方法**：整幅/roi 裁剪 → CNN（ResNet 类）→ 全连接输出；或"网络提特征 + 线性/惩罚回归头"。Hosny 等在肺 CT 上用多队列端到端深度学习做预后，并明确以"跨队列可迁移"为设计目标 [S40]。
- **必报**：与手工特征基线（§3.12 那条流水线）在同一划分下的对照；样本量 vs 参数量的比例；输入尺寸与重采样（新采样间距本身就是超参，必须报告）。
- **坑**：
  1. 用不同划分/不同指标与手工特征比较，然后宣称"DLR 更好"——不可比。
  2. 网络输入用原始不等间距体素 → 网络自己"学会"层厚差异，等于把批次效应当信号。
  3. 数据量小（n<300）时端到端训练基本在记数据，性能优势常见于"划分运气" ⚠️（量级判断，需本文献级证据）。
- **来源**：[S40]

### 3.6.2 自监督/预训练表征 + 线性探针（可解释性折中）

- **方法**：公开大数据预训练（或自监督）→ 冻结主干 → 线性探针/浅层模型；与全量微调对照。优点：小样本更稳、可复现性更好。
- **必报**：预训练数据与本任务数据的**重叠审计**（同机构/同机型/同一批病人算泄漏）；冻结层数；探针的校准。
- **坑**：把"公开数据集上的预训练权重"当无污染——若预训练集含本任务病人（TCIA/TCGA 公开数据的常见情形 [S43]），外部验证即失效（04 §5.6 L5 同一条）。
- **来源**：[S40][S43]

### 3.6.3 DLR 与手工特征拼接后的可解释性

- **方法**：拼接前先各自建基线 → 报增量（ΔAUC/ΔC-index + 校准变化）→ 用归因方法（Grad-CAM、遮挡、SHAP on tabular part）分别看影像深度特征与手工特征的贡献；CLEAR 条目 43 明确要求报告可解释性与可解释性方法 [S45]。
- **必报**：增量指标 + CI、归因图与归因一致性（不同起点/不同种子下归因是否稳定）、拼接模型的校准（拼接常导致过拟合→校准变差）。
- **坑**：
  1. **拼接后不可解释**：手工特征有 IBSI 定义可查，深度特征只有权重；拼接模型一旦变好，无法判断是深度部分抓到了生物学还是抓到了扫描仪。
  2. Grad-CAM 类归因在无掩膜输入时会把背景当依据；报归因必须同时报"归因落在 ROI 内的比例"。
  3. 深度特征维数远大于样本数时，任何归因都不稳定；必须报重复次数下的归因一致性。
- **来源**：[S40][S45]

---

## 3.7 子方向七：delta 与纵向影像组学（**与 04 的接缝，边界在此写死**）

**这个子方向回答**：治疗前后特征"变化了多少"，以及这个变化量本身可不可信。

### 3.7.0 写死项（03 侧）

| 项 | 本方向取值 |
|---|---|
| 归属 | **Δ 的计算、命名、稳定性、交付格式归 03**；Δ 的合法时间窗、建模、删失、验证归 04 |
| Δ 定义 | Δ = f(t1) − f(t0)；t0/t1 由 04 按结局定义给出，03 不自行选择窗口 |
| 交付字段 | `delta_value` + `delta_t0_timepoint_index` + `delta_t1_timepoint_index` + 两端的 `parameter_hash`（必须相同，不同则拒绝计算） |
| 判定标准 | 两端特征必须同参数、同软件版本、同分割协议；Δ 特征必须单独报稳定性 |

### 3.7.1 Δ 特征的定义与可比性约束

- **方法**：Fave 等在 NSCLC 上系统评估了 delta-radiomics 特征对结局的预测力，是这一子方向的原始报告之一 [S44]；实现上要求两端用**同一** `parameter_hash`（同重采样、同离散化、同滤波器），否则 Δ 里混入了参数差。
- **必报**：t0/t1 的时点定义与允许窗口、两端扫描的协议差异（层厚/重建核/管电压）、Δ 的分布（是否近似对称、是否需要 log/ratio 变换）。
- **坑**：
  1. 两端离散化不同（如 t0 用 FBS 25、t1 用 FBN 32）→ Δ 无意义。
  2. 用比例型 Δ（`(f1-f0)/f0`）时 f0 接近 0 会爆炸（如 entropy 在均匀 ROI 上接近 0）。
  3. 治疗中扫描的呼吸/体位差异会主导 Δ，尤其对形状类特征。
- **来源**：[S44]

### 3.7.2 Δ 特征的稳定性（比基线更差，必须先量）

- **方法**：Δ 的方差 ≈ 两端方差之和（若两端独立），因此 Δ 的 ICC 必然低于单时点 ICC；用重复分割/重复扫描数据分别估 t0 与 t1 的误差，再合成 Δ 的误差传播。
- **必报**：t0、t1、Δ 三组 ICC/CCC；Δ 的 ICC 低于阈值时只进敏感性分析的规则（§0.2）。
- **坑**：直接沿用基线特征的 ICC 给 Δ 背书；Traverso 等显示观察者间变异与预处理会显著改变特征值 [S16]，两个时点各自叠加后 Δ 的可靠性进一步下降。
- **来源**：[S16][S44]

### 3.7.3 纵向特征表的交付契约（03 的出货口）

- **方法**：长表（parquet/CSV），每行一个 (病人, 时点, 特征)。字段 = **04 §6.1 的 10 个字段** + **03 侧新增四列**（`ibsify_name`、`delta_value`、`parameter_hash`、`feature_spec_version`），共 14 行；其中 `delta_value` **仅 Δ 行填**（条件必填，填充条件未变，见下表「强制」列）：

| 字段 | 类型 | 说明 | 强制 |
|---|---|---|---|
| `patient_id` | str | 去标识化唯一 ID | 必须 |
| `study_uid` / `series_uid` | str | 影像标识（追溯） | 必须 |
| `study_date` | ISO date | 采集日期 | 必须 |
| `days_from_origin` | int | 相对 04 指定时间原点的天数（可为负） | 必须 |
| `timepoint_index` | int | 0=基线，1=第一次随访… | 必须 |
| `feature_name` | str | **IBSI 名**（§3.0.2 语法） | 必须 |
| `ibsify_name` | str | 完整下标名（含族缩写与参数） | 必须 |
| `value` | float | 特征值 | 必须 |
| `delta_value` | float | 仅 Δ 行：f(t1)−f(t0) | 条件 |
| `roi_source` | str | 人工/自动 + `segmentation_version` | 必须 |
| `scanner_meta` | json | 厂商/机型/管电压/层厚/重建核 | 必须 |
| `parameter_hash` | str | 参数清单 hash | 必须 |
| `feature_spec_version` | str | 特征版本号 | 必须 |
| `icc_testretest` | float | 该特征在重复性实验中的 ICC(2,1) | 建议 |

- **必报**：行数、病人数、时点数、每特征缺失率、被 QC 门剔除的特征清单（含剔除理由）。
- **坑**：缺 `days_from_origin` 或 `parameter_hash` 的交付**直接打回**（04 无法审计时间轴、无法判断两次实验能否合并）。
- **来源**：[S4]（命名与报告项 50–71）、04 §6.1

---

## 3.8 子方向八：多组学融合（radiogenomics）

**这个子方向回答**：影像特征与基因/病理/蛋白之间到底有没有稳定关联，还是在一堆多重比较里捞出来的。

### 3.8.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | 关联图谱（影像特征 × 组学变量）+ 独立验证结果 |
| 判定标准 | 关联必须经多重检验校正（FDR）+ 独立数据验证；只报 p<0.05 的散点图不算结果 |
| 必报 | 配对样本数与配对方式（同期/同灶）、组学平台与预处理、检验方法与 FDR 阈值、效应量与 CI、验证队列 |

### 3.8.1 影像—基因组关联（radiogenomic mapping）

- **方法**：影像特征 × 基因表达/突变/通路活性做关联（Spearman/线性模型），配合 FDR 控制；TCIA/TCGA 提供可公开复现的配对数据基础 [S43]；Bodalal 等系统总结了 radiogenomics 的映射层次与方法 [S41]；Grossmann 等在肺癌上把 radiomic 表型与基因表达/通路对应起来，是"影像表型有生物学基础"的代表性证据 [S42]。
- **必报**：特征端必须给 IBSI 名与参数（否则关联无法复现）；组学端的标准化流程；FDR 后的显著关联数；效应量。
- **坑**：
  1. 特征参数不写 → 复现者拿不到同一批特征，"关联"其实是参数差异。
  2. 影像与组学来自不同时间点/不同病灶 → 关联的生物学解释不成立。
  3. 样本量小（n<100）+ 上千特征 × 上万基因 → 关联几乎必然出现，必须报告置换检验（label permutation）的零分布。
- **来源**：[S41][S42][S43]

### 3.8.2 融合策略：early / late / intermediate

- **方法**：early（特征拼接后建模）、late（各自建模后融合概率/得分）、intermediate（共享表征/多任务）。
- **必报**：拼接前各组学块的缺失率与缩放方式；融合模型的增量（ΔAUC/ΔC-index + 校准）；各组学单独基线的性能（证明融合确实带来增量，而不是"最强的那个块在扛"）。
- **坑**：
  1. 拼接后高维块（基因）压高低维块（临床）的权重，且缺失样本被整行丢弃导致选择偏倚。
  2. late fusion 的概率融合需要**校准后**再融合，否则融合的是不同的概率刻度 [S35]。
- **来源**：[S35][S41]

### 3.8.3 可解释性与生物学合理性（防"故事化"）

- **方法**：关联结果做通路富集/基因集检验；预注册假设（如"熵类特征 ↔ 缺氧通路"）优先于事后解释。CLEAR 条目 43 与 49–52 要求写清可解释性方法与既有工作的差异 [S45]。
- **必报**：预注册假设 vs 事后发现的划分；富集的 FDR；与文献一致/不一致的地方。
- **坑**：把"相关"写成"驱动机制"；同一个影像特征在不同队列里与不同通路相关时，只报支持自己假设的那个队列。
- **来源**：[S42][S45]

---

## 3.9 子方向九：报告与可复现

**这个子方向回答**：别人能不能拿我的参数和代码，算出同一批数字。

### 3.9.0 写死项

| 项 | 本方向取值 |
|---|---|
| 主产出 | CLEAR 勾选表 + IBSI 参数清单 + 可运行的参数文件与脚本 |
| 判定标准 | CLEAR 的 58 条逐条勾（不适用要写理由）；IBSI 条目 50a–56c、61–71 必填 |
| 必报 | 数据集划分方式（条目 15）、预处理（21）、重采样参数（22）、离散化参数（23）、图像类型（24）、分割可靠性分析（31）、降维细节（33）、混杂处理（36）、不确定性与 CI（40） |

### 3.9.1 CLEAR 58 条落到本项目（只列与 03 强相关的）

CLEAR（CheckList for EvaluAtion of Radiomics research）由 ESR/EuSoMII 背书，58 条编号与内容已逐条核对 [S45]：

| CLEAR 条目 | 内容 | 03 侧的落地物 |
|---|---|---|
| 12 | 技术流程流程图 | 一份从 DICOM 到特征表的流水线图（§3.12） |
| 15 | 数据划分方法 | 写明 patient-level、按日期还是按机构 |
| 19–20 | 分割策略与操作者 | 分割来源 + `segmentation_version` + 操作者经验 |
| 21 | 图像预处理细节 | 去噪/偏置场/重采样前的处理清单 |
| 22 | **重采样方法与参数** | 目标间距、插值算法、网格对齐、掩膜插值 |
| 23 | **离散化方法与参数** | FBS/FBN、bin 宽度或 bin 数、FBS 起始值 |
| 24 | 图像类型（original/filtered） | Original + Wavelet(coif1,L1) + LoG(σ 列表) |
| 25–27 | 特征提取方法/族/总数 | IBSI 名 + 族清单 + **逐族**特征数（按 §3.0.1 口径，不写未核的跨族合计） |
| 28 | 其余参数的默认值声明 | `radiomics_params.yaml` 全文附上 |
| 31 | 分割可靠性分析 | ICC/CCC + 读者数 |
| 33 | 降维细节 | 相关聚类阈值、PCA、选择频率 |
| 36 | 混杂处理 | scanner_meta + ComBat 拟合范围 |
| 40–41 | 不确定性与统计比较 | CI、DeLong 检验 [S36] |
| 43 | 可解释性方法 | 归因方法与稳定性（DLR 必需） |
| 46 | 特征统计（重复性、筛选） | ICC 表 + 每折选择频率 |
| 53–58 | 数据/特征/脚本/模型/成品共享 | 版本化的表、脚本、模型文件 |

- **方法**：把 CLEAR 当「逐条落地清单」而不是打分表——每条选一个**能指向本仓库具体对象**的落地物（图 / yaml 键 / 表列 / 脚本），例如条目 22 落到 `radiomics_params.yaml` 的 `resampledPixelSpacing`、`interpolator`，条目 25–27 落到 §3.0.1 的族清单 + 附录 A，条目 53–58 落到 `data/processed/` 的版本化表与脚本。逐条判「已做 / 未做 / 不适用（写理由）」，不适用必须有理由并留痕。
- **必报**：① 58 条的逐条状态（✔ / 未做 / 不适用 + 理由）；② 条目 25–27 的族名与**逐族**特征数（按 §3.0.1 口径，只给族名 + 逐族数字，不给跨族总数）；③ 勾选表版本号与所对应的 `feature_spec_version`；④ 与 IBSI 报告条目（50a–56c、61–71）的交叉表——同一条款两套规范都要求时只报一次并注明双覆盖。
- **坑**：
  1. **把「不适用」当豁免**：`03` 里几乎没有真正不适用的条目——12（流程图）、22/23（重采样/离散化参数）、25–27（特征族/总数/方法）、31（分割可靠性）、33（降维细节）都是必答项；确属不适用必须给理由与替代做法（例：未做任何滤波 → 条目 24 写「仅 Original」并说明原因）。
  2. **用条目号冒充内容**：只写「已勾 CLEAR 58 条」而不给逐条落地物，读者无法复核，审稿人会逐条追问。
  3. **特征数一格写「见上文」或写一个无来源的总数**（本文件 v1.0 曾写一个无来源的跨族合计）：条目 25–27 要的是「族 + 计数 + 方法」，按 §3.0.1 的口径给逐族数字。
  4. **用报告完整度替代方法学质量**（与 §3.9.2 同一坑；条目 53–58 的共享声明不等于结果可复现）。
- **来源**：[S45]（CLEAR 58 条编号经 Europe PMC 全文 XML 逐条核对）、[S4]（IBSI 报告条目）

### 3.9.2 三套规范的分工（别互相替代）

| 规范 | 管什么 | 不管什么 |
|---|---|---|
| **IBSI 报告条目（76 条）** [S4] | 影像处理与特征计算的**参数级**完整性 | 不评偏倚风险 |
| **CLEAR（58 条）** [S45] | 影像组学研究**报告**完整性（含建模与共享） | 不打分、不判优劣 |
| **METRICS** [S46] / **RQS** [S47] | 方法学**质量评分**（可量化自评） | 评分细则 ⚠️ 待核原文 |
| **PROBAST** [S49] / **TRIPOD+AI** [S48] | 偏倚风险 / 预测模型报告（与 04 共用） | 不覆盖影像处理细节 |
| **Pfaehler 清单** [S50] | 特征**重复性/可复现性**报告专项 | 不覆盖建模 |

- **方法**：先按「这份规范管什么」给每份工具定位（参数级完整性 / 报告完整性 / 质量评分 / 偏倚风险 / 重复性专项），再决定哪份进主文、哪份进附录；同一论断只让**一份**规范负责，避免同一件事被两套条目重复计分而看起来「做得很全」。
- **必报**：每处引用给出**规范版本 + 条目号**（如 CLEAR 条目 22、IBSI 50a–50c、PROBAST 四域）；采用/未采用的理由；明确写出「哪些分数不进主结论」（如 RQS/METRICS 只作附录自评）。
- **坑**：把 RQS/METRICS 的分数当"质量证明"（它衡量报告完整度与做法规范度，不证明结论正确）；PROBAST 是偏倚风险评估工具，不是打分过线（与 04 §4.7.4 同一立场）。
- **来源**：[S4][S45][S46][S47][S48][S49][S50]

### 3.9.3 可复现的最小工程条件（缺一不可）

1. `radiomics_params.yaml`（全文，不是"默认参数"四个字）；
2. 软件名 + 版本 + 提交号（IBSI 条目 61）；
3. 分割掩膜（或掩膜生成脚本 + 模型权重）；
4. 特征表现成文件（CSV/parquet）+ 数据字典；
5. 随机种子与折划分文件（fold assignment 必须落盘，否则 CV 不可复现）；
6. 环境锁定（`requirements.txt` / lock 文件 / 容器镜像 digest）。

- **方法**：把 6 项当交付前的 checklist 逐项**跑一遍验证**，而不是「文件存在即通过」——参数文件能被提取器原样加载（§3.12 Step 7 的 yaml 直接跑通）、软件版本与提交号出现在输出头部、掩膜可由「脚本 + 权重」重建、特征表附带 `feature_dictionary.csv`、fold 划分在 `data/splits/` 落盘、环境可按 lock 重建。
- **必报**：6 项各自的现状（✔ / ✘ + 证据路径）、缺失项的补救计划与目标版本、**环境能否重建的实测记录**（例：§3.12 Step 0 冒烟测试的输出；没跑通就写没跑通，见 §3.13.3）。
- **坑**：
  1. 把「参数都是默认值」当已交付——默认值随软件版本变（`binWidth` 默认 25 是 PyRadiomics 当前版本的取值），必须给全量 yaml。
  2. fold 划分只活在 notebook 内存里 → 外层 CV 不可复现；必须落盘并按实验 id 引用。
  3. 只写「用了 Docker / 有 requirements.txt」而不给镜像 digest 与锁定版本号 → 环境不可重建。
  4. 本机没跑通却按「已复现」写（本项目此刻的真实状态：PyRadiomics 在 Windows 无 wheel、Step 0 未执行，见 §3.13.3）。
- **来源**：[S4]（报告条目 50–71）、[S45]（条目 53–58）、[S7]（参数键名校验）

---

## 3.10 与 04 / 05 / 01 的边界与接口

### 3.10.1 与 04 LONGITUDINAL：谁产出、谁消费

| 任务 | 归属 | 接口字段 / 理由 |
|---|---|---|
| 特征提取、IBSI 命名、参数公开 | **03** | `ibsify_name`、`parameter_hash`、`feature_spec_version` |
| 分割扰动下的 ICC / 重复性 | **03** | `icc_testretest`；与结局无关，属特征质量 |
| 无监督去相关、方差过滤（不经结局） | **03** | 参数须来自训练折；否则 04 视为泄漏 |
| **有监督筛选（LASSO/mRMR/稳定性选择）** | **04，且必须在训练折内** | 涉及结局 → 泄漏风险（04 §5.3） |
| **ComBat 批次校正** | **03 交付原始特征 + `scanner_meta`；03→04 预后建模流程中由 04 在训练折内拟合**，验证/测试折不参与参数估计 | 03 在全数据上做过 ComBat 的，04 必须当作已泄漏并要求 03 重出。03 独立做重复性研究（§3.3）时可自用 ComBat，但其**全数据**校正结果不得作为 04 的无泄漏输入（2026-11-13 与 04 §6.2 统一） |
| **delta 计算（Δ = f(t1) − f(t0)）** | **03 计算**；t0/t1 的合法窗口由 **04** 按结局定义给出 | 窗口合法性依赖结局（04 §4.3.2），但差值算法与稳定性归 03 |
| 建模、验证、校准、DCA、删失处理 | **04** | 03 不产出任何模型指标 |
| 外部验证集的特征提取 | **03**，用同一 `feature_spec_version` | 否则性能差混合了特征差 |

**一句话**：03 出货"可追溯、可重复、带参数指纹的特征长表"；04 在其上做"只用训练折信息"的建模与验证。

### 3.10.2 与 05 GENERALIZATION：可重复性 vs 泛化性

- 03 负责**测量与校正**跨中心差异：跨中心 ICC、ComBat 前后特征分布、体模实验的参数敏感度（§3.3.3）。
- 05 负责**模型层面**：跨中心性能衰减 ΔAUC/ΔC-index、重校准、亚组差距。
- 接口：03 交付"校正前 + 校正后 + 校正参数估计样本说明"三件套；05 只在这三件套上评估，不允许自行重做特征级校正（否则两套校正并存，结论不可复现）。

### 3.10.3 与 01 SPATIAL：分割质量是 03 的输入条件

- 01 交付分割（含 `segmentation_version`、Dice/HD95、自动分割模型的验证结果）。
- 03 **消费**该掩膜，并只做"分割扰动对特征的影响"（§3.2），不重做分割算法评估。
- 硬约束：03 的特征表必须能追到具体 `segmentation_version`；01 换掩膜版本 → 03 全量重跑（与 04 §6.3 第 4 条一致）。

---

## 3.11 附录 A：IBSI 特征族 × 常用参数表

全局（对所有族生效）：重采样 1×1×1 mm、图像 B-spline、掩膜最近邻（项目约定，§0.2）；PyRadiomics **默认不重采样**（`resampledPixelSpacing: None`）[S7] `featureextractor.py:153`、默认插值 `sitkBSpline` `:154`；CT 插值后需按条目 52 报告 HU 取整规则 [S4]。

| # | 特征族 | 特征数 | 掩膜 | 离散化 | 常用参数（可执行值） | PyRadiomics 对应 | 出处 |
|---|---|---|---|---|---|---|---|
| 1 | MORPH 形态 | 29 | 形态+强度 | ✕ | 网格化曲面（建议 Marching Cubes）；网格实现差异会影响体积/表面积 | `shape`、`shape2D` | [S3][S6] |
| 2 | LI 局部强度 | 2 | 强度 | ✕ | 需完整图像体数据；邻域距离范数须声明（Chebyshev/Euclidean/Manhattan） | **无** | [S3] 表 2 脚注 a |
| 3 | IS 强度统计 | 18 | 强度 | ✕ | 百分位需声明（如 10th/90th）；不做离散化 | `firstorder`（与 IH 混合） | [S3][S6] |
| 4 | IH 强度直方图 | 23 | 强度 | ✔ | CT：FBS binWidth=25 HU（PyRadiomics 默认 25）；MR：FBN 32 | `firstorder`（entropy/uniformity 等） | [S3][S8] `:119` |
| 5 | IVH 强度-体积 | 5 | 强度 | ✔（更细） | 离散化精度须高于纹理族，不能共用 bin | **无** | [S3] 表 2 脚注 b |
| 6 | GLCM | 25 | 强度 | ✔ | distance=[1]；对称矩阵（PyRadiomics 默认 `symmetricalGLCM=True`）；聚合 `3D:mrg`=`IAZD` | `glcm` | [S8][S9] `:19,:105`、[S4] 条目 64–65 |
| 7 | GLRLM | 16 | 强度 | ✔ | distance=[1]；聚合 `3D:mrg`；距离范数 Chebyshev | `glrlm` | [S4] 条目 63、65 |
| 8 | GLSZM | 16 | 强度 | ✔ | 连通性 = Chebyshev 距离 1（zone linkage distance，条目 66） | `glszm` | [S4] 条目 66 |
| 9 | GLDZM | 16 | 形态+强度 | ✔ | 连通性距离 + **到边界的距离范数**（条目 67–68，如 Manhattan） | **无** | [S4] 条目 67–68、[S3] |
| 10 | NGTDM | 5 | 强度 | ✔ | 邻域距离 1（Chebyshev，条目 69） | `ngtdm` | [S4] 条目 69 |
| 11 | NGLDM | 17 | 强度 | ✔ | 邻域距离 1；coarseness α=0（条目 70–71）；**PyRadiomics 叫 `GLDM`** | `gldm` | [S4] 条目 70–71、[S6][S13] |

滤波器（图像类型，PyRadiomics 共 10 种：Original / LoG / Wavelet / Square / SquareRoot / Logarithm / Exponential / Gradient / LBP2D / LBP3D [S8] `:745-1169`）：

| 图像类型 | 必填参数 | 默认 | 出处 |
|---|---|---|---|
| Original | — | 默认唯一启用的图像类型 | [S7] `:137-146`、[S8] `:745` |
| Wavelet | `waveletName`、`start_level`、`level` | `coif1`、`0`、`1`（产出 8 个子带 + 近似） | [S8] `:845-847` |
| LoG | `sigma`（**毫米**，必须显式给；不给就不算） | 无默认 | [S8] `:784-788` |
| Square/SquareRoot/Logarithm/Exponential/Gradient/LBP2D/LBP3D | LBP 需 radius 等 | 见源码 | [S8] `:973-1169` |

> ⚠️ 表里"PyRadiomics 对应"列是便利映射，不是等价声明：`firstorder` 同时覆盖 IBSI 的 IS 与 IH 两族；`GLDM` 对应 IBSI 的 `NGLDM`。
>
> 本表「特征数」列与 §3.0.1 同源（IBSI 手册 03 章表 2），口径见 §3.0.1 的注：**逐族数字可用，跨族合计不给**。

---

## 3.12 附录 B：从 ROI 到模型的最小可复现流水线（步骤清单 + 可执行参数）

> 说明：本机无法实跑 PyRadiomics（Windows 下 `uv pip install --only-binary :all: pyradiomics` 报 *no usable wheels*，源码构建需 Microsoft Visual C++ 14.0+，见 §3.13 实测记录）。因此下面的命令按官方 API 签名书写，**参数默认值均由源码行号核实**，但未在本机跑通；落地时请在与 CT 影像处理同架构的环境（Linux 容器或装了 MSVC Build Tools 的 Windows）先跑 Step 0 的冒烟测试。

### Step 0 环境与冒烟测试

```bash
python -c "import radiomics, sys; print('pyradiomics', radiomics.__version__, sys.version)"
# 冒烟：用官方测试数据跑默认参数，确认能出特征
python -c "
from radiomics import featureextractor, getTestCase
img, msk = getTestCase('brain1')
ex = featureextractor.RadiomicsFeatureExtractor()
r = ex.execute(img, msk)
print(len(r), 'features'); print(r['original_firstorder_Entropy'])
"
```

### Step 1 数据准备与元数据抽取

- DICOM → NIfTI（如 `dcm2niix`），保留原 DICOM 供追溯。
- 必抽元数据（写进 `scanner_meta`）：厂商、机型、管电压（kVp）、管电流（mA）、层厚、层间距、重建核/迭代重建设置、像素间距。对应 IBSI 采集/重建条目 7、14、15、28–31c [S4]。

### Step 2 分割与版本化

- 人工/自动掩膜，落盘 `mask_<patient>_<segmentation_version>.nii.gz`；同例多读者掩膜单独存（供 §3.2.1 的 ICC 使用）。

### Step 3 重采样（先插值，后处理 ROI —— 顺序不能反 [S2]）

- 目标间距 `[1,1,1]` mm；图像 `sitkBSpline`；掩膜最近邻（或三线性 + δ=0.5 二值化并报告）。
- 字段：`resampledPixelSpacing: [1, 1, 1]`、`interpolator: sitkBSpline`、`padDistance: 5`（默认）；CLEAR 22 / IBSI 50a–50d、51、53–54 [S4][S45]。

### Step 4 重分割（按队列固定并写进参数文件）

- CT 软组织肿瘤常用范围法（示例：HU 下界取 -50 ~ -1000，取决于是否含脂肪/空气；**具体值必须按本队列定并写进 CLEAR 21/23**）；MR 无校准单位 → 通常不做范围重分割，改用 σ 法或不做。
- 字段：`resegmentRange: [-1000, 3000]`（示例占位，必须替换为队列值 ⚠️ 项目约定）；IBSI 条目 55。

### Step 5 离散化（决定特征数值的第一大参数）

- CT：FBS `binWidth: 25`（PyRadiomics 默认 25 [S8] `:119`），起始值 = Step 4 的重分割下界（IBSI：FBS 以重分割下界为最小强度，且**所有样本用同一最小值**）[S2] `#fixed-bin-size`。
- MR / 任意单位：FBN `binCount: 32`（IBSI：任意单位只能用 FBN，FBS 标 ✕）[S2] Table 1。
- **不要同时给 `binWidth` 和 `binCount`**：PyRadiomics 在有 `binCount` 时会忽略 binWidth 并打警告 [S8] `:105-110`。

### Step 6 滤波与图像类型

- `imageType: {Original: {}, Wavelet: {waveletName: coif1, start_level: 0, level: 1}, LoG: {sigma: [1.0, 2.0, 3.0]}}`（LoG 的 σ 必须显式给 [S8] `:788`）。

### Step 7 特征提取（参数文件）

```yaml
# radiomics_params.yaml —— 键名已对照 pyradiomics/schemas/paramSchema.yaml 校验
setting:
  binWidth: 25              # CT 用；MR 换成 binCount: 32
  resampledPixelSpacing: [1, 1, 1]
  interpolator: sitkBSpline
  padDistance: 5
  distances: [1]
  label: 1
  normalize: false
  force2D: false
  resegmentRange: [-1000, 3000]   # ⚠️ 占位：必须替换为本队列写死的范围
  additionalInfo: true
imageType:
  Original: {}
  Wavelet:
    waveletName: coif1
    start_level: 0
    level: 1
  LoG:
    sigma: [1.0, 2.0, 3.0]
featureClass:
  shape:
  firstorder:
  glcm:
  glrlm:
  glszm:
  ngtdm:
  gldm:                     # = IBSI 的 NGLDM
```

```python
from radiomics import featureextractor
ex = featureextractor.RadiomicsFeatureExtractor("radiomics_params.yaml")
r = ex.execute(image_path, mask_path)   # 返回 dict：键名形如 original_glcm_JointEntropy
```

- 参数键名核对来源：`radiomics/schemas/paramSchema.yaml` 的 `setting:` 映射含 `binWidth / binCount / resampledPixelSpacing / interpolator / padDistance / distances / label / normalize / force2D / resegmentRange / geometryTolerance / additionalInfo`，`voxelSetting:` 含 `kernelRadius / maskedKernel / initValue / voxelBatch` [S7]。

### Step 8 正确性校验（不做这步，后面全白做）

1. 数字体模复现（§3.1.1）：至少跑一遍 IBSI 数字体模，比对参考值与容差 [S3]。
2. 换实现交叉核对：用另一套标准化实现（如 MIRP [S53]）算同一例，报差异分布。
3. 形状类交叉核对：`shape` 与 `shape2D` 同时启用会重复计算（PyRadiomics 默认只启 `shape`）[S7]。

### Step 9 稳定性与 QC 门（§3.2/§3.3）

- 重复分割子集（≥20 例 × ≥3 读者）→ ICC(2,1) + CCC；重扫子集（若可用）→ test-retest ICC。
- 剔除：零方差、缺失率 >5%、ICC<0.75（§0.2）。

### Step 10 特征表落盘 + 交付

- 长表字段见 §3.7.3；同时输出 `feature_dictionary.csv`（每特征：IBSI 名、族、参数下标、ICC、缺失率）。

### Step 11 折内筛选与建模（交 04）

- 外层 CV（如 5 折 × 10 次重复）→ 内层 CV 内做：方差过滤 → 相关聚类（|r|>0.9）→ mRMR/LASSO 或稳定性选择 → 惩罚回归/Cox。
- 必报：EPV、Riley 核算 [S34]、外层 AUC/C-index 均值±SD、校准斜率/截距 [S35]、DeLong 检验（若比较模型）[S36]。

### Step 12 报告

- CLEAR 58 条勾选 [S45] + IBSI 条目 50–71 [S4] + METRICS/RQS 自评 [S46][S47] + PROBAST 四域 [S49]。
- 附录：`radiomics_params.yaml`、软件版本、fold 划分文件、种子、特征表、掩膜或掩膜生成脚本。

---

## 3.13 未找到 / 冲突 / 待核

### 3.13.1 ❌ 未找到（查过，无可用来源）

| 项 | 说明 |
|---|---|
| 影像组学**专用**最小样本量指南 | 现存最接近的是通用预测模型的 Riley 框架 [S34] 与 EPV 经验规则 [S33]；影像专用指南未找到（与 04 §9.1 同一结论） |
| 最优插值算法/上下采样的**共识** | IBSI 明说"目前没有明确证据表明上采样或下采样更好"、算法选择无共识 [S2] `#interpolation-algorithms` |
| 批次效应与生物学信号**可分离性**的可识别性判据 | 各文都要求"批次与结局可分离"，但没有给出形式化判据（查询若干，未命中）→ 只能用品模实验 + 批次×结局交叉表做实务判断 |
| 生境聚类的 k 值选择标准 | 文献各用各的（轮廓系数/肘部/固定 k），无共识标准 |
| DLR 与手工特征拼接的**可解释性评估**规范 | CLEAR 只要求"报告方法与结果"（条目 43）[S45]，没有专项规范 |
| radiogenomics 的样本量/功效指南 | 未找到；现有做法是置换检验 + 独立验证 |
| PyRadiomics 的 GLDZM / IVH / local intensity 实现 | 8 个特征类里没有这三族 [S3][S6]（类清单经仓库源码核对）；其他工具是否实现 ⚠️ 未核实 |

### 3.13.2 ⚡ 冲突（并列，不替读者裁决）

| 冲突点 | 一方 | 另一方 | 本项目处理 |
|---|---|---|---|
| 插值算法 | 三线性保守、不产生块状伪影（IBSI 建议）[S2] | 三次插值保对比更好，但在陡峭过渡处可能超出强度范围 [S2] | 写死 B-spline + 1 mm iso，并在敏感性分析里跑一次三线性对照 |
| 离散化 | FBS 保留与强度量纲的关系（PET/CT 推荐）[S2] | FBN 使跨 ROI 的特征值可比（任意单位的唯一合法选项）[S2] Table 1 | 按强度单位分流（§0.2），两组不混入同一模型 |
| FBS 的实现 | IBSI：bin 从 ROI 最小强度起算、ceil 语义 [S2] | PyRadiomics：bin 从 0 起等距、floor 语义 [S8] `:96-104` | 跨工具合并前必须在体模上核对；同一实验内只用一种实现 |
| ComBat 归属（**已于 2026-11-13 统一，保留为历史记录**） | 03 做特征级校正，交付"干净"特征 | 04 在折内做，避免参数泄漏（04 §5.2 N2） | **已统一**：03 负责特征规范与「原始特征 + `scanner_meta`」交付；03→04 建模流程中由 **04 在训练折内**拟合 ComBat，验证/测试折不参与参数估计；03 独立重复性研究可自用 ComBat，但其全数据校正结果不作为 04 的无泄漏输入（04 §6.2 已同口径，⚡ 标记撤销） |
| 生境 vs 全 ROI | 生境捕捉空间异质性 [S37][S38] | 全 ROI 特征更稳定、可复现性研究更多 [S15][S16] | 两套并行报，报增量；不把生境特征"替代"全 ROI 特征 |
| DLR vs 手工特征 | 端到端可学非线性表征 [S40] | 手工特征可解释、参数可审计、跨软件可复现 [S4][S52] | 同划分同指标对照；DLR 必须报"归因落在 ROI 内比例" |

### 3.13.3 ⚠️ 待核（来源存在但细节未逐字核对）

| 项 | 现状 |
|---|---|
| 2025 年多平台数字体模比较的**具体偏差数值** | 只核到论文标题与结论方向（IBSI 兼容平台间仍有差异）[S52]；逐特征偏差需读原文表 |
| METRICS 的条目与打分细则 | 期刊/年份/DOI 已核 [S46]；条目结构未逐条核对 |
| Traverso 等的**具体特征清单与 ICC 数值** | 结论方向已核（观察者间变异 + 预处理共同影响特征值）[S16]；数值需读原文 |
| IBSI 第二部分（卷积滤波）的参数集细节 | 论文标识已核 [S5]；具体滤波器与容差表未逐条核对 |
| CT 重分割范围示例值 | §3.12 Step 4 的 `[-1000, 3000]` 是**占位**，必须按本队列的解剖部位与该院 HU 标定确定 |
| ICC 分级阈值（0.5/0.75/0.9 那套惯例） | 未核到可引用的原文表（Koo & Li 非开放获取 [S17]）；本项目只把 0.75 当**工程门槛**（§0.2），不声称是文献强制值 |
| 本机能否跑通 PyRadiomics | 实测：`uv pip install --only-binary :all: pyradiomics` → *no usable wheels*；源码安装 → 需 MSVC C++ 14.0+。**未跑通**，Step 0 冒烟测试待在有构建环境时执行 |
| IBSI 特征数的**同口径总数** | 手册表 2 逐族之和 172（本文算术，手册未给合计）与论文摘要的 174（基础特征集）属不同统计范围，差异原因未核实；在线手册只有 `latest` 版本标签，无数字版本号可钉。**精确计数待按指定版本核实**（§3.0.1 注） |

---

## 3.14 来源清单（全部经 Crossref / Europe PMC / 官方手册 / 源码核实）

| ID | 文献或规范 | 标识符 | 状态 |
|---|---|---|---|
| S1 | Zwanenburg 等，The Image Biomarker Standardization Initiative: Standardized Quantitative Radiomics for High-Throughput Image-based Phenotyping，Radiology 2020;295:328-338 | DOI 10.1148/radiol.2020191145 | ✅ Crossref 校验 |
| S2 | IBSI 在线参考手册 第 02 章 Image processing（插值 / 重分割 / 离散化） | https://ibsi.readthedocs.io/en/latest/02_Image_processing.html （锚点 `#interpolation`、`#interpolation-algorithms`、`#roi-interpolation`、`#fixed-bin-number`、`#fixed-bin-size`、Table 1） | ✅ 页面原文抓取核对 |
| S3 | IBSI 手册 第 03 章 Image features（11 族 × 特征数、参考值、grid distances） | https://ibsi.readthedocs.io/en/latest/03_Image_features.html （Table 2、`#grid-distances`、`#mesh-based-representation`） | ✅ 页面原文抓取核对 |
| S4 | IBSI 手册 第 04 章 Radiomics reporting guidelines and nomenclature（76 条报告条目 + 命名语法 + 族缩写与永久 ID） | https://ibsi.readthedocs.io/en/latest/04_Radiomics_reporting_guidelines_and_nomenclature.html （`#feature-nomenclature`、`#abbreviating-feature-families`、`#abbreviating-feature-aggregation`） | ✅ 页面原文抓取核对（含脚注 11 的合规定义） |
| S5 | Whybra、Zwanenburg、Andrearczyk、Schaer 等，Standardized Convolutional Filters for Reproducible Radiomics and Enhanced Clinical Insights（IBSI 第二部分），Radiology 2024;310 | DOI 10.1148/radiol.231319 | ✅ Crossref 校验（作者/期刊/年份） |
| S6 | van Griethuysen 等，Computational Radiomics System to Decode the Radiographic Phenotype（PyRadiomics），Cancer Res 2017;77:e104-e107 | DOI 10.1158/0008-5472.CAN-17-0339 | ✅ Crossref 校验 |
| S7 | PyRadiomics 源码 `radiomics/featureextractor.py`（默认设置、参数校验入口）与 `radiomics/schemas/paramSchema.yaml` | github.com/AIM-Harvard/pyradiomics `radiomics/featureextractor.py:148-162`（`resampledPixelSpacing: None` :153、`interpolator: sitkBSpline` :154、`label: 1` :161）；`paramSchema.yaml` 的 `setting:` / `voxelSetting:` 键表 | ✅ 源码逐行核对（master 分支） |
| S8 | PyRadiomics 源码 `radiomics/imageoperations.py`（离散化、插值、LoG、小波、图像类型） | `imageoperations.py:67-150`（`getBinEdges`；`:96-104` 自承与 IBSI FBS 的差异；`:119` `binWidth` 默认 25；`:105-110` binCount 覆盖告警）、`:745-1169`（10 种图像类型）、`:784-788`（LoG σ 必填）、`:845-847`（小波默认 coif1/0/1） | ✅ 源码逐行核对 |
| S9 | PyRadiomics 源码 `radiomics/glcm.py`（对称 GLCM 默认） | `glcm.py:19`（注释"by default computes symmetrical GLCM"）、`:105`（`symmetricalGLCM` 默认 True） | ✅ 源码逐行核对 |
| S10 | Haralick 等，Textural Features for Image Classification，IEEE Trans SMC 1973;SMC-3:610-621 | DOI 10.1109/TSMC.1973.4309314 | ✅ Crossref 校验 |
| S11 | Galloway，Texture analysis using gray level run lengths，CGIP 1975;4:172-179 | DOI 10.1016/S0146-664X(75)80008-6 | ✅ Crossref 校验（初稿猜测的 `…(75)90008-8` 实为"Author index"，已替换） |
| S12 | Amadasun & King，Textural features corresponding to textural properties，IEEE Trans SMC 1989;19:1264-1274 | DOI 10.1109/21.44046 | ✅ Crossref 校验（初稿猜测的 `10.1016/0031-3203(89)90066-6` 实为 c-means 论文，已替换） |
| S13 | Sun & Wee，Neighboring gray level dependence matrix for texture classification，CVGIP 1983;23:341-352 | DOI 10.1016/0734-189X(83)90032-4 | ✅ Crossref 校验 |
| S14 | Leijenaar 等，The effect of SUV discretization in quantitative FDG-PET Radiomics，Sci Rep 2015;5:11075 | DOI 10.1038/srep11075 | ✅ Crossref 校验 |
| S15 | Balagurunathan 等，Reproducibility and Prognosis of Quantitative Features Extracted from CT Images，Transl Oncol 2014;7:72-87 | DOI 10.1593/tlo.13844 | ✅ Crossref 校验 |
| S16 | Traverso 等，Sensitivity of radiomic features to inter-observer variability and image pre-processing（Radiother Oncol 2020;143:88-94） | DOI 10.1016/j.radonc.2019.08.008 | ✅ Crossref 校验（题目/卷/页；正文数值 ⚠️ 待核） |
| S17 | Koo & Li，A Guideline of Selecting and Reporting Intraclass Correlation Coefficients for Reliability Research，J Chiropr Med 2016;15:155-163 | DOI 10.1016/j.jcm.2016.02.012 | ✅ Crossref 校验（非开放获取，分级阈值 ⚠️ 待核） |
| S18 | McGraw & Wong，Forming inferences about some intraclass correlation coefficients，Psychol Methods 1996;1:30-46 | DOI 10.1037/1082-989X.1.1.30 | ✅ Crossref 校验 |
| S19 | Lin，A Concordance Correlation Coefficient to Evaluate Reproducibility，Biometrics 1989;45:255-268 | DOI 10.2307/2532051 | ✅ Crossref 校验 |
| S20 | Johnson、Li、Rabinovic，Adjusting batch effects in microarray expression data using empirical Bayes methods（ComBat），Biostatistics 2007;8:118-127 | DOI 10.1093/biostatistics/kxj037 | ✅ Crossref 校验 |
| S21 | Fortin 等，Harmonization of cortical thickness measurements across scanners and sites，NeuroImage 2018;167:104-120 | DOI 10.1016/j.neuroimage.2017.11.024 | ✅ Crossref 校验 |
| S22 | Orlhac 等，A Postreconstruction Harmonization Method for Multicenter Radiomic Studies in PET，J Nucl Med 2018;59:1321-1328 | DOI 10.2967/jnumed.117.199935 | ✅ Crossref 校验 |
| S23 | Orlhac 等，Validation of A Method to Compensate Multicenter Effects Affecting CT Radiomics，Radiology 2019;291:53-59 | DOI 10.1148/radiol.2019182023 | ✅ Crossref 校验 |
| S24 | Orlhac 等，How can we combat multicenter variability in MR radiomics? Validation of a correction procedure，Eur Radiol 2021;31:2272-2280 | DOI 10.1007/s00330-020-07284-9 | ✅ Crossref 校验 |
| S25 | ComBat harmonization for radiomic features in independent phantom and lung cancer patient CT datasets，Phys Med Biol 2020;65:015010 | DOI 10.1088/1361-6560/ab6177 | ✅ Crossref 校验 |
| S26 | Generalized ComBat harmonization methods for radiomic features with multi-modal distributions and multiple batch effects，Sci Rep 2022;12 | DOI 10.1038/s41598-022-08412-9 | ✅ Crossref 校验 |
| S27 | Peng 等，Feature selection based on mutual information（mRMR），IEEE TPAMI 2005;27:1226-1238 | DOI 10.1109/TPAMI.2005.159 | ✅ Crossref 校验 |
| S28 | Tibshirani，Regression Shrinkage and Selection via the Lasso，JRSS-B 1996;58:267-288 | DOI 10.1111/j.2517-6161.1996.tb02080.x | ✅ Crossref 校验 |
| S29 | Meinshausen & Bühlmann，Stability Selection，JRSS-B 2010;72:417-473 | DOI 10.1111/j.1467-9868.2010.00740.x | ✅ Crossref 校验 |
| S30 | Varma & Simon，Bias in error estimation when using cross-validation for model selection，BMC Bioinformatics 2006;7:91 | DOI 10.1186/1471-2105-7-91 | ✅ Crossref 校验 |
| S31 | Kaufman 等，Leakage in data mining，ACM TKDD 2012;6:1-21 | DOI 10.1145/2382577.2382579 | ✅ Crossref 校验 |
| S32 | Kapoor & Narayanan，Leakage and the reproducibility crisis in machine-learning-based science，Patterns 2023;4:100804 | DOI 10.1016/j.patter.2023.100804 | ✅ Crossref 校验 |
| S33 | Peduzzi 等，A simulation study of the number of events per variable，J Clin Epidemiol 1996;49:1373-1379 | DOI 10.1016/S0895-4356(96)00236-3 | ✅ Crossref 校验 |
| S34 | Riley 等，Calculating the sample size required for developing a clinical prediction model，BMJ 2020;368:m441 | DOI 10.1136/bmj.m441 | ✅ Crossref 校验 |
| S35 | Van Calster 等，Calibration: the Achilles heel of predictive analytics，BMC Med 2019;17:230 | DOI 10.1186/s12916-019-1466-7 | ✅ Crossref 校验 |
| S36 | DeLong 等，Comparing the Areas under Two or More Correlated ROC Curves，Biometrics 1988;44:837-845 | DOI 10.2307/2531595 | ✅ Crossref 校验 |
| S37 | Wu 等，Intratumoral Spatial Heterogeneity at Perfusion MR Imaging Predicts Recurrence-free Survival in Locally Advanced Breast Cancer Treated with Neoadjuvant Chemotherapy，Radiology 2018 | DOI 10.1148/radiol.2018172462 | ✅ Crossref 校验 |
| S38 | Napel 等，Quantitative imaging of cancer in the postgenomic era: Radio(geno)mics, deep learning, and habitats，Cancer 2018;124 | DOI 10.1002/cncr.31630 | ✅ Crossref 校验 |
| S39 | Braman 等，Intratumoral and peritumoral radiomics for the pretreatment prediction of pathological complete response to neoadjuvant chemotherapy based on breast DCE-MRI，Breast Cancer Res 2017;19 | DOI 10.1186/s13058-017-0846-1 | ✅ Crossref 校验 |
| S40 | Hosny 等，Deep learning for lung cancer prognostication: A retrospective multi-cohort radiomics study，PLoS Med 2018;15:e1002711 | DOI 10.1371/journal.pmed.1002711 | ✅ Crossref 校验 |
| S41 | Bodalal 等，Radiogenomics: bridging imaging and genomics，Abdom Radiol 2019;44:1960-1984 | DOI 10.1007/s00261-019-02028-w | ✅ Crossref 校验 |
| S42 | Grossmann 等，Defining the biological basis of radiomic phenotypes in lung cancer，eLife 2017;6:e23421 | DOI 10.7554/eLife.23421 | ✅ Crossref 校验 |
| S43 | Clark 等，The Cancer Imaging Archive (TCIA)，J Digit Imaging 2013;26:1045-1057 | DOI 10.1007/s10278-013-9622-7 | ✅ Crossref 校验 |
| S44 | Fave 等，Delta-radiomics features for the prediction of patient outcomes in non-small cell lung cancer，Sci Rep 2017;7:588 | DOI 10.1038/s41598-017-00665-z | ✅ Crossref 校验 |
| S45 | Kocak 等，CheckList for EvaluAtion of Radiomics research (CLEAR)，Insights Imaging 2023;14 | DOI 10.1186/s13244-023-01415-8；PMID 37142815；PMC10160267 | ✅ 58 条条目编号经 Europe PMC 全文 XML 逐条核对 |
| S46 | Kocak 等，METhodological RadiomICs Score (METRICS): a quality scoring tool for radiomics research endorsed by EuSoMII，Insights Imaging 2024;15 | DOI 10.1186/s13244-023-01572-w | ✅ Crossref 校验（打分细则 ⚠️ 待核） |
| S47 | Lambin 等，Radiomics: the bridge between medical imaging and personalized medicine（RQS），Nat Rev Clin Oncol 2017;14:749-762 | DOI 10.1038/nrclinonc.2017.141 | ✅ Crossref 校验 |
| S48 | Collins 等，TRIPOD+AI statement，BMJ 2024;385:e078378 | DOI 10.1136/bmj-2023-078378 | ✅ Crossref 校验 |
| S49 | Wolff 等，PROBAST，Ann Intern Med 2019;170:51-58 | DOI 10.7326/M18-1376 | ✅ Crossref 校验 |
| S50 | Pfaehler 等，A systematic review and quality of reporting checklist for repeatability and reproducibility of radiomic features，Phys Imaging Radiat Oncol 2021;20:69-75 | DOI 10.1016/j.phro.2021.10.007 | ✅ Crossref 校验 |
| S51 | Aerts 等，Decoding tumour phenotype by noninvasive imaging using a quantitative radiomics approach，Nat Commun 2014;5:4006 | DOI 10.1038/ncomms5006 | ✅ Crossref 校验 |
| S52 | Evaluating feature extraction reproducibility across image biomarker standardization initiative-compliant radiomics platforms using a digital phantom，J Appl Clin Med Phys 2025;26 | DOI 10.1002/acm2.70110 | ✅ Crossref 校验（具体偏差数值 ⚠️ 待核） |
| S53 | MIRP: A Python package for standardised radiomics，JOSS 2024;9:6413 | DOI 10.21105/joss.06413 | ✅ Crossref 校验 |

> **核实方式与自查记录**
> 1. 全部 DOI 用 `https://api.crossref.org/works/{DOI}` 取回 `title / container-title / issued / volume / page` 并与本文描述逐条比对；本次共 4 批脚本查询 68 条 + 4 条单独直查（脚本 `verify_doi.py`，条目清单 `doi_items_{1..4}.json`，均在 researcher 的 scratch 目录内运行）。
> 2. **初稿中 4 个"记忆版 DOI"经核实指向完全无关论文，已替换**：Galloway 的 `10.1016/0146-664X(75)90008-8` → 实为 *Author index for volume 4*；Amadasun 的 `10.1016/0031-3203(89)90066-6` → 实为 *Relational duals of the c-means clustering algorithms*；Sun & Wee 的 `10.1016/0734-189X(83)90086-5` → 实为 *Pattern models*；Koo & Li 的 `10.1007/s11764-015-0606-0` → 404。这条记录本身是本文的第 0 号"坑"：**DOI 不许凭记忆写**。
> 3. PyRadiomics 全部参数结论取自 `master` 分支源码行号；默认值随版本可能变化，落库时必须钉版本。
> 4. 本机安装实测（供后续排查）：`uv venv .radenv -p 3.11` → `uv pip install pyradiomics` 报 `Microsoft Visual C++ 14.0 or greater is required`；`--only-binary :all:` 报 *no usable wheels*（无 Windows wheel）。结论：PyRadiomics 在 Windows 上要么装 MSVC Build Tools 编译，要么走 Linux 容器/WSL。
