"""Insert the 9 sub-direction skeleton section into the five direction pages.

Idempotent: pages that already carry the `subdirections` markers are skipped
unless `--force` is passed. Pure stdlib, same style as build_navigation.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

START = '<!-- subdirections:start -->'
END = '<!-- subdirections:end -->'
ANCHOR = '<section id="next"'
CSS_MARKER = '/* sub-directions skeleton (t_e833db94) */'

# 方向名 / 页面 / (标题, 范围提示) —— 名称与编号逐字来自卡 t_91de2bca
DIRECTIONS = (
    ('direction-segmentation.html', '图像分割', (
        ('器官与解剖结构分割', '多类 OAR、层级标签（器官→亚区）'),
        ('病灶 / 肿瘤分割', '小目标、边界模糊；Dice 对 3 mm 病灶几乎无感知，必须配 lesion-wise 指标'),
        ('病例级 3D 分割', '各向异性体素、稀疏层厚、层间一致性'),
        ('弱监督与半监督', 'scribble、bbox、图像级标签；伪标签和一致性正则'),
        ('交互式与提示式分割', 'SAM 系 click/box prompt；用「IoU–交互次数」曲线评估'),
        ('不确定性估计与失败检测', 'MC dropout、deep ensemble；指标是失败检出的 AUROC，不是平均 Dice'),
        ('管状与拓扑约束结构', '血管、气道、神经；clDice、Betti error，Dice 高但断线的模型不能用'),
        ('检测-分割级联', '病灶检测 → ROI 分割，解决全图小目标'),
        ('跨中心稳健分割', '与 05 交叉，是独立子方向而非附注'),
    )),
    ('direction-classification.html', '图像分类', (
        ('二分类异常筛查', '工作点选择、FROC；临床先定「漏诊代价」'),
        ('多病种多标签', '标签共现、部分标注缺失、正标签不完整'),
        ('分型与分级', '分子分型（IDH、1p/19q）、组织学分级；类间差异只有纹理级别'),
        ('弱监督分类', '图像级标签 + MIL、注意力池化'),
        ('切片到患者聚合', 'slice-level 训练、patient-level 决策；聚合方式（max/mean/attention）本身就是变量'),
        ('长尾与不均衡', '重采样、focal、阈值重校准'),
        ('校准与不确定性', 'ECE、温度缩放、conformal prediction 预测集'),
        ('可解释与读者研究', 'Grad-CAM 一致性、放射科医生辅助实验'),
        ('基础模型微调分类', 'RadImageNet、BiomedCLIP 迁移，含全量微调 vs 线性探针对比'),
    )),
    ('direction-radiomics.html', '影像组学', (
        ('IBSI 特征族与标准化', '一阶、形状、GLCM/GLRLM/GLDM、小波'),
        ('分割敏感性分析', '分割扰动下的特征 ICC，决定整条链是否可信'),
        ('可重复性与批次效应', 'test-retest、ComBat、扫描参数依赖'),
        ('特征筛选与建模', 'mRMR、LASSO、稳定性选择；EPV 约束 + 嵌套 CV'),
        ('生境与亚区影像组学', 'habitat imaging，体素聚类出亚区再分别提特征'),
        ('深度影像组学 DLR', 'CNN 特征与手工特征拼接、可解释性折中'),
        ('delta 与纵向影像组学', '治疗前后差值特征，与 04 交叠'),
        ('多组学融合 radiogenomics', '影像 + 基因 + 临床'),
        ('报告与可复现', 'IBSI 命名、CLEAR checklist、参数与代码公开'),
    )),
    ('direction-prognosis.html', '预后预测', (
        ('生存分析', 'Cox、DeepSurv、RSF；C-index、时间依赖 AUC、时间点校准'),
        ('复发与进展', 'RFS/PFS，结局定义与随访间隔必须写死'),
        ('治疗反应', 'pCR、ORR；反应标准（RECIST/RANO）与时点绑定'),
        ('纵向轨迹建模', '多时点影像、joint model（纵向指标 + 生存联合）'),
        ('竞争风险与多状态', 'CIF、死因竞争，别用 1-KM'),
        ('混杂与因果', '倾向评分、IPTW、目标试验模拟'),
        ('验证设计', '时间外推验证、外部验证、嵌套 CV；时间泄漏最常见来源是「用未来信息做预处理」'),
        ('临床效用', '列线图、DCA、NRI/IDI、风险分层'),
        ('试验富集', '用模型做入组富集，评估样本量与效应量变化'),
    )),
    ('direction-domain-generalization.html', '迁移学习与域泛化', (
        ('预训练与微调', 'ImageNet vs 医学自监督；冻结层数、学习率策略'),
        ('无监督域适应 UDA', '对抗对齐、自训练、风格归一化'),
        ('域泛化 DG', '多源训练、IRM/因果不变性、元学习、强增强'),
        ('测试时适应 TTA', 'BN 统计更新、熵最小化、TENT 系'),
        ('联邦与分布式多中心', '数据不出院、异构标签'),
        ('跨设备与跨协议', '扫描仪、序列参数、重建核'),
        ('跨人群（亚组与公平性）', '儿童 vs 成人、罕见病、亚组公平性审计'),
        ('性能衰减量化', '先建「不微调的外部基线」，再谈提升'),
        ('基础模型 few-shot / 零样本', '提示、线性探针、轻量 adapter'),
    )),
)

CSS_BLOCK = (
    '.subdir-index{display:flex;flex-wrap:wrap;gap:9px;margin:0 0 22px}\n'
    '.subdir-index a{background:#ffffff0a;color:var(--muted);border:1px solid #ffffff24;'
    'border-radius:999px;padding:7px 14px;font-size:13px;line-height:1.4}\n'
    '.subdir-index a:hover{color:var(--mint);border-color:#83e4c77d;background:#83e4c71b;'
    'text-decoration:none}\n'
    '.subdir-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}\n'
    '.subdir{background:linear-gradient(160deg,var(--panel),#0d192b);border:1px solid #ffffff1b;'
    'border-radius:18px;padding:22px;scroll-margin-top:94px}\n'
    '.subdir:target{border-color:var(--gold);box-shadow:0 0 0 3px #ffd58d33}\n'
    '.subdir h3{font-size:19px;margin:6px 0 10px;color:var(--mint)}\n'
    '.subdir-scope{color:var(--muted);font-size:14px;margin:0 0 12px}\n'
    '.subdir-todo{border:1px dashed var(--line);border-radius:12px;padding:12px 14px;'
    'color:var(--muted);font-size:13px;margin:0}\n'
    '.subdir-sources{border-top:1px solid #ffffff17;margin-top:14px;padding-top:12px}\n'
    '.subdir-sources h4{color:var(--sky);font-size:13px;letter-spacing:.08em;margin:0 0 8px}\n'
    '@media(max-width:860px){.subdir-grid{grid-template-columns:1fr}}\n'
    '@media(max-width:600px){.subdir{padding:18px}}\n'
)

TODO_BODY = ('TODO（正文待补）：一句话定位 + 关键指标 + 典型开源数据 + 常见误区，'
             '约 300–600 字。')
TODO_SOURCE = 'TODO（来源待补）：此处由内容阶段填入可点击来源（DOI / URL），不少于 1 条。'


def _sub_id(page_no: int, item_no: int) -> str:
    return f'sub-{page_no}-{item_no}'


def build_section(page_no: int, direction_name: str, items) -> str:
    """Render the full skeleton section for one page (page_no = 1-based direction)."""
    index = []
    cards = []
    for item_no, (title, scope) in enumerate(items, start=1):
        num = f'{page_no}.{item_no}'
        anchor = f'#{_sub_id(page_no, item_no)}'
        index.append(f'<a href="{anchor}">{num} {title}</a>')
        cards.append(
            f'<article class="subdir" id="{_sub_id(page_no, item_no)}">\n'
            f'<span class="number">{num} · SUB-DIRECTION</span>\n'
            f'<h3>{title}</h3>\n'
            f'<p class="subdir-scope">范围提示：{scope}</p>\n'
            f'<p class="subdir-todo">{TODO_BODY}</p>\n'
            f'<div class="subdir-sources">\n'
            f'<h4>参考来源</h4>\n'
            f'<ul class="sources"><li>{TODO_SOURCE}</li></ul>\n'
            f'</div>\n'
            f'</article>'
        )
    return (
        f'{START}\n'
        f'<section id="subdirections" class="deep-lesson">\n'
        f'<div class="section-head">\n'
        f'<span class="kicker">SUB-DIRECTIONS</span>\n'
        f'<h2>细分方向：本方向下的 9 条主线</h2>\n'
        f'<p>本节把「{direction_name}」拆成 9 条可独立开题的主线。'
        f'每条主线先给正文容器与来源位，正文待补（占位项已标 TODO）。</p>\n'
        f'</div>\n'
        f'<nav class="subdir-index" aria-label="细分方向索引">\n'
        + '\n'.join(index) + '\n'
        f'</nav>\n'
        f'<div class="subdir-grid">\n'
        + '\n'.join(cards) + '\n'
        f'</div>\n'
        f'</section>\n'
        f'{END}'
    )


def find_block(html: str, page: str) -> tuple[int, int] | None:
    """Return (start, end) of the marker-bounded block, or None if no markers exist.

    Markers are searched as a pair (a start followed by an end). An unpaired
    marker means a human or another script edited the page by hand, so the
    caller must stop instead of guessing an insertion point.
    """
    starts = html.count(START)
    ends = html.count(END)
    if starts == ends == 0:
        return None
    if starts != 1 or ends != 1 or html.index(START) > html.index(END):
        raise SystemExit(
            f'{page}: subdirections 边界不成对（start {starts} 个 / end {ends} 个，'
            f'或顺序颠倒），已停止；请人工确认边界后再运行')
    return html.index(START), html.index(END) + len(END)


def insert_block(html: str, page: str, block: str, force: bool) -> tuple[str, str]:
    """Return (new_html, action) where action is 'insert' or 'replace'."""
    if 'id="subdirections"' in html:
        return html, 'skip'
    span = find_block(html, page)
    if span:
        if not force:
            return html, 'skip'
        begin, end = span
        return html[:begin] + block + html[end:], 'replace'
    if html.count(ANCHOR) != 1:
        raise SystemExit(f'{page}: 定位失败，"{ANCHOR}" 出现 {html.count(ANCHOR)} 次（要求 1 次）')
    at = html.index(ANCHOR)
    return html[:at] + block + '\n' + html[at:], 'insert'


def main(argv: list[str]) -> int:
    force = '--force' in argv
    changed = 0
    for page_no, (page, direction_name, items) in enumerate(DIRECTIONS, start=1):
        path = ROOT / page
        assert len(items) == 9, f'{page}: 细分项数 {len(items)}，要求 9'
        html = path.read_text(encoding='utf-8')
        block = build_section(page_no, direction_name, items)
        updated, action = insert_block(html, page, block, force)
        if action == 'skip':
            print(f'skip    {page}  （课程分区已存在，旧版占位卡不再插入）')
            continue
        assert updated.count('id="subdirections"') == 1, f'{page}: subdirections 分区数不为 1'
        path.write_text(updated, encoding='utf-8')
        added = updated.count('\n') - html.count('\n')
        print(f'{action:<7} {page}  新增 {added} 行，9 个细分方向卡')
        changed += 1

    css_path = ROOT / 'style.css'
    css = css_path.read_bytes().decode('utf-8')
    if CSS_MARKER in css:
        print('skip    style.css  （已存在 sub-directions 样式块）')
    else:
        if not css.endswith('\n'):
            css += '\r\n'
        css_path.write_bytes((css + CSS_MARKER + '\r\n'
                              + CSS_BLOCK.replace('\n', '\r\n')).encode('utf-8'))
        print(f'append  style.css  追加 {CSS_BLOCK.count(chr(10)) + 1} 行样式')
        changed += 1
    print(f'done: {changed} 个文件已写入，{len(DIRECTIONS)} 个方向页检查完毕')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
