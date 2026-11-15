在仓库 E:\idea\medical-imaging-learning 新增一个「真实影像浏览」页。目标不是做医学软件，而是让学习者亲手操作体数据，把「体素数 × 体素体积 = 体积」这条换算从文字变成可验证的读数。

重要：本项目禁止使用任何真实患者数据。所有影像必须是程序生成的体模（phantom），页面上必须明确标注“程序生成的体模数据，非患者影像，不用于任何临床判断”。

=== 环境（已就绪，不要自己装包）===
- 项目 venv：`.venv\Scripts\python.exe`（Python 3.13，已装 numpy 2.5.4 / nibabel 5.4.2 / Pillow 13.0.0）
- 新增 `requirements.txt`，内容锁定这三个包（不要写版本号上限之外的额外依赖）
- 把 `.venv/` 加进 `.gitignore`
- 修改 `start-study.ps1`：优先使用 `.venv\Scripts\python.exe`，不存在时回退到现在的方式。不要破坏现有启动流程与 8766 端口

=== 任务 C1：生成器 make_phantom.py（必须可复现）===
- 输出到 `data/`：`phantom.nii.gz`（影像）、`phantom_mask.nii.gz`（专家掩膜）、`phantom_pred.nii.gz`（模型预测掩膜）
- 形状 (128,128,60)，体素间距 (0.7, 0.7, 2.0) mm —— 各向异性，这是本页要教的核心陷阱
- 内容：一个躯干椭圆、一个器官椭圆、一个病灶椭球；预测掩膜相对专家掩膜有固定偏移，使 Dice 落在 0.78–0.86 之间
- 固定随机种子；gzip 用 mtime=0 写入，保证重复运行得到逐字节相同的文件（在报告里给出两次运行的 sha256 对比）
- 脚本运行后在 stdout 打印：shape / spacing / 病灶体素数 / 正确体积(mL) / 按 1mm³ 粗算的体积(mL) / Dice / IoU

=== 任务 C2：服务端接口（server.py）===
1. `GET /api/volume/meta` → JSON：
   `{shape:[128,128,60], spacing:[0.7,0.7,2.0], voxel_volume_mm3, lesion_voxels, lesion_volume_ml, naive_volume_ml, pred_voxels, dice, iou, axes:["axial","coronal","sagittal"], synthetic:true}`
   所有数值必须由 nibabel 读出的数组实时计算，不得硬编码。
2. `GET /api/volume/slice?axis=axial&index=30&ww=400&wl=40&overlay=none|mask|pred` → `image/png`
   - 窗宽窗位做线性映射到 0–255；ww 与 wl 必须有合理范围校验（非法返回 400）
   - index 越界返回 400，不要 500
   - overlay 时用半透明色叠加掩膜（mask 青色、pred 粉色），保证在灰阶上可辨
3. 复用现有 Handler 的本机访问限制与错误 JSON 格式；不得削弱现有路径遍历防护。
4. 数据文件缺失时返回 503 + 中文提示「体模数据未生成，请先运行 .venv\Scripts\python.exe make_phantom.py」，不要抛栈。

=== 任务 C3：前端 viewer.html ===
- 加入导航（导航由 build_navigation.py 生成，改那里并重新生成，不要手改各页的 nav 片段）
- 控件：三轴切换、层号滑块、窗宽滑块、窗位滑块、叠加复选框（无/专家掩膜/预测掩膜）
- 读数面板：当前层号、体素间距、病灶体素数、正确体积(mL)、按 1mm³ 粗算的体积(mL)，并显示两者比值
- 一句教学提示：「同一批体素数，间距不同，体积差 2 倍以上；体积只能由间距换算，不能数体素」
- 纯 vanilla JS，无外部 CDN；窄屏 360px 不横向溢出；控件都可键盘操作，滑块有 aria-label
- 页面顶部固定一条「程序生成的体模数据，非患者影像」警示

=== 验收（必须真实执行并贴输出）===
- `python make_phantom.py` 两次，贴两次 sha256（必须相同）
- `.venv\Scripts\python.exe -c "import json;..."` 或 curl 贴出 `/api/volume/meta` 的真实 JSON，并用 numpy 独立复算 Dice 与体积，确认与接口一致
- 非法参数：`ww=0`、`axis=x`、`index=999` 各返回 400，贴状态码
- 数据缺失场景：临时改名 data/phantom*.nii.gz 后请求，返回 503，随后恢复文件名（贴输出）
- `python test_study.py` 全绿；新增至少 2 条测试（meta 数值自洽、slice 返回 PNG 魔数 \x89PNG）
- `node --check viewer.js`
- 360px 视口下 scrollWidth == clientWidth

=== 通用约束 ===
- 不要 git commit，不要 push。
- 改动前给清单与回滚方式；完成后贴 git diff --stat。
- 不要改动任何现有教学正文文案；不要改 glossary-graph.json。
- 测试用的临时文件（临时数据库、临时 profile）必须清理。
