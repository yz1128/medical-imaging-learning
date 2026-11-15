把真实病例接入影像浏览页，同时保留现有体模。只改代码，不改教学正文。

=== 数据（只读，不要在仓库里复制数据）===
`E:/datasets/NSCLC-Radiomics/LUNG1-001/`
  ct.nii.gz            512×512×134，int16，HU，spacing 0.9766×0.9766×3.0 mm
  rt_GTV-1.nii.gz      uint8 0/1
  rt_Lung-Left.nii.gz
  rt_Lung-Right.nii.gz
  rt_Spinal-Cord.nii.gz
  meta.json
来源：TCIA NSCLC-Radiomics（Lung1），公开、已去标识。目录可用环境变量 `STUDY_VOLUME_DIR` 覆盖，默认就是这个路径。

=== C1 · volume.py ===
1. 抽象出一个“数据集源”概念，支持两类：
   - `phantom`：现有的 data/phantom*.nii.gz（合成，0.7×0.7×5.0 mm）
   - 真实病例：`STUDY_VOLUME_DIR` 下的每个子目录（`ct.nii.gz` + `rt_*.nii.gz`）
2. 新增 `GET /api/volume/cases` → `{"cases":[{"id":"phantom","label":"程序生成的体模","synthetic":true},{"id":"LUNG1-001","label":"LUNG1-001","synthetic":false}]}`。真实病例按 id 排序。
3. `GET /api/volume/meta?case=<id>`：
   - 无 `case` 时默认 `phantom`，保持向后兼容
   - 返回现有字段，并新增 `case`、`label`、`synthetic`、`source`（真实病例填 `TCIA NSCLC-Radiomics (Lung1)`），以及 `rois`：`[{"name":"GTV-1","voxels":56158,"volume_ml":160.669,"naive_ml":56.158,"color":"#ff5064"}]`
   - `rois` 的 voxels/volume 必须由数组实时计算，不得读 meta.json 里的现成值
   - 体模仍返回原来的 `lesion_voxels` / `lesion_volume_ml` 等字段（不要删，页面和测试在用）
4. `GET /api/volume/slice?case=...&axis=...&index=...&ww=...&wl=...&overlay=none|mask|pred|roi:<name>`
   - `overlay=roi:GTV-1` 时用该 ROI 掩膜叠加；`mask`/`pred` 只在 phantom 下有效
   - 索引上界必须按 `case` 的真实 shape 校验
5. 安全（必须做）：`case` 只允许出现在白名单里（`phantom` 或 `STUDY_VOLUME_DIR` 下实际存在的目录名，用 `is_relative_to` + 拒绝 `..`），非法返回 400，不存在返回 404。不得拼出仓库外的任意路径。
6. 性能：同一 case 的体数据在进程内缓存（首次读取约 1–2 秒，之后单层应 <100 ms）。缓存要有上限，避免把 422 例全读进内存。
7. 数据文件缺失 → 503 + 中文提示；体模缺失沿用现有文案。

=== C2 · viewer.html / viewer.js ===
1. 增加「数据集」下拉：体模 / LUNG1-001 …（来自 /api/volume/cases）。切换时重置层号并刷新 meta 与切片。
2. 窗宽窗位加三个预设按钮：肺窗（WW1500 / WL-600）、纵隔窗（WW400 / WL40）、骨窗（WW2000 / WL400）。滑块仍可用。
3. 叠加下拉在真实病例下由 `meta.rois` 动态生成（无 / GTV-1 / Lung-Left / Lung-Right / Spinal-Cord），体模下维持现有的「无 / 专家掩膜 / 预测掩膜」。
4. 读数面板分两种：
   - 体模：维持现有的「病灶体素数 → 正确体积 vs 按 1mm³ 粗算」
   - 真实病例：列出每个 ROI 的体素数、按真实间距算的体积、按 1mm³ 粗算的体积、少算倍数（`1/voxel_volume_mm3`）。数字全部来自 meta，不许写死。
5. 顶部警示条改成动态：
   - `synthetic:true` → 现有文案「程序生成的体模数据，非患者影像」
   - `synthetic:false` → 「真实公开数据集（TCIA NSCLC-Radiomics），已去标识，仅用于学习，不用于临床判断」
   两种文案都必须出现一次，用 JS 切换，不要两段同时渲染。
6. 层号滑块上限跟随 `shape` 的对应轴；切换轴时同步更新。
7. 纯 vanilla JS、无外部 CDN；360px 无横向溢出；控件可键盘操作并有 aria-label。

=== 验收（真实执行并贴输出）===
- `/api/volume/cases` 的真实 JSON
- `/api/volume/meta?case=LUNG1-001` 的真实 JSON；用 numpy 独立复算 GTV-1 的 voxels 与体积，与接口对比
- `/api/volume/slice?case=LUNG1-001&axis=axial&index=74&ww=1500&wl=-600&overlay=roi:GTV-1` → 200 + `image/png`
- 安全用例：`case=..%2F..%2Fetc`、`case=../../../Windows`、`case=nonexistent` 各返回 400 或 404，**不得**返回 200，贴状态码
- 索引越界：`case=LUNG1-001&index=500` → 400
- 切换数据集后第二次请求 slice 的耗时（证明缓存生效，贴 ms）
- `python test_study.py` 全绿；新增至少 2 条测试（cases 列表、真实 case 的 meta 自洽）
- `node --check viewer.js`
- 360px 下 `scrollWidth == clientWidth`

=== 约束 ===
- 不 commit、不 push。
- 不改任何教学正文（panorama/evolution/roadmap/glossary 的讲解段落）。
- 不动 glossary-graph.json、不动 notes 表。
- 不把 E:/datasets 下的数据复制或软链进仓库。
- 临时文件清理干净。

=== 确认 ===
改动清单已确认，立即实施，不要再等确认；直接写盘并跑完所有验收。
