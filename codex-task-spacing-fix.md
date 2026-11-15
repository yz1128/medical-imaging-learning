修正上一轮的一个设计错误（我给的间距选错了，导致教学点不成立）。只改这几处，不要重做其他功能。

=== 问题 ===
当前 SPACING=(0.7,0.7,2.0) → 体素体积 = 0.98 mm³，所以「按 1mm³ 粗算」与正确体积只差约 2%，页面上「体积差 2 倍以上」这句与实际读数矛盾。 anisotropy 的教学价值没兑现。

=== 修正 ===
1. `make_phantom.py`：SPACING 改为 (0.7, 0.7, 5.0)（厚层 CT 的常见取值，体素体积 = 2.45 mm³）。
2. 因为 z 间距从 2.0 变 5.0（×2.5），要按物理尺寸补偿几何形状：把你的椭球 z 半径除以 2.5，使体模在任何轴视图上的物理比例与上一版基本一致，不要被拉成细长条。
3. 保持 shape=(128,128,60)、固定种子、gzip mtime=0、两次运行 sha256 相同。
4. 重新生成三个 data/*.nii.gz。

5. `viewer.html` / `viewer.js`：把「体积差 2 倍以上」这类写死的比较改成**从 /api/volume/meta 读数渲染**，例如：
   `体素体积 {voxel_volume_mm3} mm³：按 1 mm³ 粗算会把体积少算 {ratio} 倍；体积只能由间距换算，不能数体素`
   其中 ratio = 1 / voxel_volume_mm3，保留两位小数。页面上不得再出现任何与 meta 读数不一致的硬编码倍数。

=== 验收（真实执行并贴输出）===
- `make_phantom.py` 跑两次，贴两次 sha256（必须相同），并贴 stdout 的 spacing / lesion_voxels / volume_ml / naive_volume_ml / dice / iou
- 确认 dice 仍在 0.78–0.86 之间；若补偿几何后 dice 跑出范围，微调预测掩膜偏移直到落回区间，并说明你改了什么
- 用 numpy 独立复算体积与 Dice，与 /api/volume/meta 一致
- 页面渲染文本与 meta 比值一致（贴出实际渲染出来的那句话文本）
- 三轴各抽一层，确认切片非全黑、病灶可见（说明你用什么方法判定的，例如非零像素比例与最大灰度）
- `test_study.py` 全绿；`node --check viewer.js`

约束不变：不 commit、不 push、不改教学正文、不动 glossary-graph.json、清理临时文件。
