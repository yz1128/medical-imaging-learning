"""Refresh the static study pages, glossary links, and full-text search index."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

from site_shell import NAV_ITEMS, build_nav

ROOT = Path(__file__).resolve().parent


DETAILS = {
    "panorama.html": r'''<section id="modalities"><div class="section-head"><span class="kicker">MODALITY GUIDE</span><h2>五种常见成像方式：看到的并不是同一种信息</h2><p>选择研究方法之前，先问影像信号由什么产生、擅长显示什么、会引入哪类偏差。下表是学习用概括，具体检查仍需结合临床任务。</p></div><div class="table-wrap"><table><thead><tr><th>模态</th><th>信号从哪里来</th><th>常见优势</th><th>研究时容易忽略的点</th></tr></thead><tbody><tr><td><strong>X 线</strong></td><td>组织对 X 射线的衰减投影</td><td>快速、常见，适合骨骼和胸部初筛</td><td>三维结构压在一张二维图上；不同体位与设备会改变外观</td></tr><tr><td><strong>CT</strong></td><td>多角度 X 射线测量后重建</td><td>断层结构清晰、检查迅速，CT 值有物理参照</td><td>层厚、重建核、对比剂时相影响特征；有电离辐射</td></tr><tr><td><strong>MRI</strong></td><td>磁场与射频作用下的组织信号</td><td>软组织对比丰富，可采集多序列</td><td>序列、场强、厂商和协议差异大；不同序列需要配准</td></tr><tr><td><strong>超声</strong></td><td>高频声波回声</td><td>实时、便携，能观察运动和血流</td><td>操作者与声窗影响明显；原始视频和静帧不是同一种数据</td></tr><tr><td><strong>PET / 核医学</strong></td><td>体内示踪剂分布</td><td>显示代谢或生理功能</td><td>分辨率、衰减校正与定量流程重要；常需 CT/MRI 定位</td></tr></tbody></table></div><div class="callout" style="margin-top:18px"><strong>小练习：</strong>若研究问题是“肿瘤边界在哪里”，你需要空间标注；若问题是“治疗后是否复发”，仅有一张影像还不够，还需要时间、治疗和随访信息。</div></section>
<section id="study-design"><div class="section-head"><span class="kicker">FROM IDEA TO EVIDENCE</span><h2>把一个方向变成可执行研究：六步闭环</h2><p>以“不同中心的儿童脑部 MRI 分割模型能否保持效果”为示例。这里是研究设计练习，不代表你的选题已经确定。</p></div><div class="grid three"><div class="card"><span class="number">01 · 临床问题</span><h3>明确对象与用途</h3><p>预测对象是整瘤、瘤内亚区还是术后残留？模型给谁用、在什么时间点用？先定义输出才能决定标签。</p></div><div class="card"><span class="number">02 · 数据盘点</span><h3>核对患者与序列</h3><p>记录纳入标准、年龄、医院、扫描协议、缺失序列、标签来源。不要只写“收集了 N 张切片”。</p></div><div class="card"><span class="number">03 · 划分</span><h3>按患者和中心隔离</h3><p>开发中心用于训练与调参；独立中心留作外部测试。若只有单中心数据，应明确证据边界。</p></div><div class="card"><span class="number">04 · 基线</span><h3>先跑强而简单的方案</h3><p>用固定预处理与 U-Net/nnU-Net 等基线，记录训练和推理成本。新方法应在同一评价协议下比较。</p></div><div class="card"><span class="number">05 · 评价</span><h3>看总体也看失败病例</h3><p>逐患者报告 Dice、边界误差、最小病灶表现与中心差异；必要时给出不确定性区间。</p></div><div class="card"><span class="number">06 · 结论</span><h3>只说证据支持的话</h3><p>如果仅公开数据内部验证，就不能写成“已可临床部署”。说明限制，并提出下一步验证。</p></div></div></section>''',
    "evolution.html": r'''<section id="traditional-example"><div class="section-head"><span class="kicker">WORKED EXAMPLE</span><h2>一个具体例子：如何从规则走到学习模型？</h2><p>假设要在脑部 MRI 上描出病灶。以下每一步说明前一方法遇到的困难，以及后来方法为什么出现。</p></div><div class="timeline"><div class="event"><div class="dot"></div><div class="event-body"><h3>规则法：设阈值、找连通区域</h3><p>若病灶明显比周围组织亮，可先筛高强度区域，再去掉小噪点。但水肿、伪影和正常高信号结构也可能亮，阈值很难跨医院固定。</p></div></div><div class="event"><div class="dot"></div><div class="event-body"><h3>手工特征 + 传统分类器</h3><p>人为设计形状、纹理、强度特征，再用 SVM 等方法区分候选区域。比单条规则灵活，但需要先选对特征，且特征容易受扫描设置影响。</p></div></div><div class="event"><div class="dot"></div><div class="event-body"><h3>CNN：让特征由数据学习</h3><p>用标注样本学习局部模式，减少手工特征设计。若只输出“有无病灶”，它仍不直接告诉你精确边界。</p></div></div><div class="event"><div class="dot"></div><div class="event-body"><h3>U-Net：逐位置输出</h3><p>编码器识别语义，解码器恢复空间分辨率，用跳跃连接补细节。由此可以输出完整掩膜并测量病灶大小。</p></div></div><div class="event"><div class="dot"></div><div class="event-body"><h3>Transformer 与基础模型：扩大上下文和复用范围</h3><p>前者建模更远的空间联系，后者尝试将已有能力迁至多个任务。它们带来新机会，也更需要检查数据规模、计算成本和外部泛化。</p></div></div></div></section>
<section id="model-choices"><div class="section-head"><span class="kicker">CHOOSING A BASELINE</span><h2>读论文时，先分清模型要输出什么</h2><p>不要把网络名称当成研究问题；输入、输出和标注单位决定了一个方法是否适合你。</p></div><div class="table-wrap"><table><thead><tr><th>方法</th><th>典型输入 → 输出</th><th>优势</th><th>需要核查</th></tr></thead><tbody><tr><td><strong>传统图像处理</strong></td><td>影像 + 人设规则 → 候选区域或特征</td><td>步骤直观、无需大量标签</td><td>参数换设备或病种后是否仍成立</td></tr><tr><td><strong>CNN 分类</strong></td><td>图像 / ROI → 类别概率</td><td>可学习局部纹理</td><td>患者级标签、数据泄漏与概率校准</td></tr><tr><td><strong>U-Net 家族</strong></td><td>2D/3D 影像 → 像素/体素掩膜</td><td>定位与语义结合，成熟基线</td><td>小病灶、各中心和边界表现</td></tr><tr><td><strong>Transformer 分割</strong></td><td>图像 patch / 体数据 → 掩膜</td><td>可建模更大范围的依赖</td><td>显存、预训练和同协议比较</td></tr><tr><td><strong>提示式基础模型</strong></td><td>影像 + 框/点等提示 → 掩膜</td><td>跨任务复用潜力</td><td>提示成本、弱边界病灶及新域效果</td></tr></tbody></table></div><div class="callout" style="margin-top:18px"><strong>复现顺序：</strong>先复现论文的输入和标签定义，再复现预处理、训练与推理，最后比较分数。只复制网络结构，通常不足以复现结果。</div></section>''',
    "roadmap.html": r'''<section id="first-session"><div class="section-head"><span class="kicker">START TODAY</span><h2>第一次动手：30 分钟看懂一例三维影像</h2><p>用你有权使用的 NIfTI 文件替换路径。先观察数组、体素间距和一个切片；这一步不需要 GPU。</p></div><div class="grid two"><div class="card"><h3>动手顺序</h3><ol><li>从官方数据页面下载一例，阅读许可与数据说明。</li><li>安装 Python 包：<code>python -m pip install nibabel numpy matplotlib</code>。</li><li>运行右侧代码，确认图像能显示且方向、形状与说明相符。</li><li>若有掩膜，分别打印唯一标签值，再叠加检查。</li></ol></div><div class="card"><h3>最小代码示例</h3><pre><code>import nibabel as nib
import numpy as np
import matplotlib.pyplot as plt

img = nib.load("your_image.nii.gz")
volume = img.get_fdata()
print("shape:", volume.shape)
print("spacing (mm):", img.header.get_zooms()[:3])
print("value range:", np.nanmin(volume), np.nanmax(volume))

middle = volume.shape[2] // 2
plt.imshow(volume[:, :, middle].T,
           cmap="gray", origin="lower")
plt.title(f"slice {middle} — check orientation")
plt.axis("off")
plt.show()</code></pre><p class="small">显示方向受文件仿射矩阵和绘图库设置影响；不要仅凭这一张图推断患者左右。</p></div></div></section>
<section id="reproducibility"><div class="section-head"><span class="kicker">REPRODUCIBILITY</span><h2>复现报告应该能回答哪些问题？</h2><p>下面这张表可直接用作每次实验的记录模板。缺少其中一项时，先补记录再讨论模型性能。</p></div><div class="table-wrap"><table><thead><tr><th>记录项</th><th>至少写清</th><th>为什么重要</th></tr></thead><tbody><tr><td><strong>数据</strong></td><td>版本、许可、患者数、序列、标签定义、排除标准</td><td>别人才能确认你和原论文研究的是同一任务</td></tr><tr><td><strong>划分</strong></td><td>患者 ID 列表、随机种子、中心分布</td><td>避免切片或重复检查泄漏</td></tr><tr><td><strong>处理</strong></td><td>重采样间距、裁剪、归一化、增强</td><td>处理差异常比模型小改动影响更大</td></tr><tr><td><strong>训练</strong></td><td>损失函数、优化器、学习率、轮数、硬件</td><td>确认成本与收敛条件</td></tr><tr><td><strong>推理与评估</strong></td><td>后处理、阈值、逐例指标、置信区间</td><td>避免只报告最有利的单个分数</td></tr></tbody></table></div></section>''',
}

ALIASES = {
    "X 射线": "xray", "X线": "xray", "CT": "ct", "MRI": "mri", "超声": "ultrasound", "PET": "nuclear",
    "核医学": "nuclear", "MRI 序列": "sequence", "CT 值": "attenuation", "衰减值": "attenuation",
    "像素": "pixel", "体素": "voxel", "体素间距": "spacing", "窗宽窗位": "window", "窗宽": "window", "窗位": "window", "多模态": "multimodal",
    "DICOM": "dicom", "NIfTI": "nifti", "PACS": "pacs", "标注": "annotation", "标签": "annotation", "掩膜": "mask", "ROI": "roi", "配准": "registration", "重采样": "resampling", "归一化": "normalization", "数据增强": "augmentation",
    "分割": "segmentation", "分类": "classification", "影像组学": "radiomics", "预后预测": "prognosis", "生存分析": "survival", "删失": "censoring", "混杂": "confounding", "迁移学习": "transfer", "域泛化": "domain",
    "CNN": "cnn", "卷积神经网络": "cnn", "U-Net": "unet", "nnU-Net": "nnunet", "下采样": "downsampling", "跳跃连接": "skip", "Transformer": "transformer", "注意力机制": "attention", "patch": "patch", "基础模型": "foundation", "预训练": "pretraining", "微调": "finetuning", "损失函数": "loss", "过拟合": "overfit",
    "Dice": "dice", "IoU": "iou", "AUC": "auc", "灵敏度": "sensitivity", "特异度": "specificity", "校准": "calibration", "患者级划分": "patient-split", "数据泄漏": "leakage", "外部验证": "external", "交叉验证": "crossval", "置信区间": "confidence", "消融实验": "ablation", "IBSI": "ibsi",
}

SOURCE_MARKERS = {
    "panorama.html": '<section><div class="section-head"><span class="kicker">PRIMARY SOURCES</span>',
    "evolution.html": '<section><div class="section-head"><span class="kicker">PRIMARY SOURCES</span>',
    "roadmap.html": '<section><div class="section-head"><span class="kicker">OFFICIAL STARTING POINTS</span>',
}

ALIASES.update({'SVM':'svm','特征图':'feature-map','token':'token','早停':'early-stop','正则化':'regularization','学习率':'learning-rate','训练轮数':'epoch','重建核':'reconstruction-kernel'})


DETAIL_IDS = {
    "panorama.html": "modalities",
    "evolution.html": "traditional-example",
    "roadmap.html": "first-session",
}


def refresh_navigation(root: Path = ROOT) -> None:
    for page in sorted(Path(root).glob("*.html")):
        html = page.read_text(encoding="utf-8")
        updated, count = re.subn(r"<nav\b[^>]*>.*?</nav>", build_nav(page.name), html,
                                 count=1, flags=re.S)
        if count and updated != html:
            page.write_text(updated, encoding="utf-8")


def inject_detail_sections(root: Path = ROOT) -> None:
    root = Path(root)
    for name in ("index.html", "panorama.html", "evolution.html", "roadmap.html"):
        path = root / name
        html = path.read_text(encoding="utf-8")
        detail_id = DETAIL_IDS.get(name)
        if detail_id and f'id="{detail_id}"' not in html:
            marker = SOURCE_MARKERS[name]
            if marker not in html:
                raise ValueError(f"{name}: source marker missing")
            html = html.replace(marker, DETAILS[name] + marker, 1)

        def move_section(section_id: str, anchor_id: str, before: bool = False) -> None:
            nonlocal html
            match = re.search(r'<section id="' + re.escape(section_id) + r'".*?</section>', html, re.S)
            if not match:
                raise ValueError(f"{name}: missing section {section_id}")
            block = match.group(0)
            html = html[:match.start()] + html[match.end():]
            anchor = re.search(r'<section id="' + re.escape(anchor_id) + r'".*?</section>', html, re.S)
            if not anchor:
                raise ValueError(f"{name}: missing anchor {anchor_id}")
            position = anchor.start() if before else anchor.end()
            html = html[:position] + block + html[position:]

        if name == "panorama.html":
            move_section("modalities", "history")
        elif name == "evolution.html":
            move_section("traditional-example", "chain")
        elif name == "roadmap.html":
            move_section("first-session", "plan", before=True)
        if 'href="glossary.html">术语词典</a>' not in html:
            html = html.replace('</div></nav></header>',
                                '<a href="glossary.html">术语词典</a></div></nav></header>', 1)
        if name == "index.html" and 'class="glossary-intro"' not in html:
            html = html.replace(
                '</main>',
                '<section class="glossary-intro"><div class="callout"><strong>随读随查：</strong>'
                '全文里的关键术语会链接到<a href="glossary.html">术语词典</a>。'
                '也可使用顶部搜索，输入术语、方法或问题，跳到相关段落。</div></section></main>',
                1,
            )
        if 'src="search-index.js"' not in html:
            if 'src="app.js"' in html:
                html = html.replace(
                    '<script src="app.js"></script>',
                    '<script src="search-index.js"></script><script src="glossary-data.js"></script>'
                    '<script src="app.js"></script>',
                    1,
                )
            else:
                html = html.replace(
                    '</body>',
                    '<script src="search-index.js"></script><script src="glossary-data.js"></script>'
                    '<script src="app.js"></script></body>',
                    1,
                )
        counter = 0

        def section_id(match: re.Match) -> str:
            nonlocal counter
            counter += 1
            tag = match.group(0)
            if re.search(r"\bid=", tag):
                return tag
            return tag[:-1] + f' id="section-{counter}">'

        html = re.sub(r"<section\b[^>]*>", section_id, html)
        path.write_text(html, encoding="utf-8")


def build_glossary(root: Path = ROOT) -> dict:
    root = Path(root)
    glossary_path = root / "glossary.html"
    glossary = glossary_path.read_text(encoding="utf-8")
    if 'src="glossary-data.js"' not in glossary:
        if '<script src="app.js"></script>' not in glossary:
            raise ValueError("glossary.html: app.js script tag missing")
        glossary = glossary.replace(
            '<script src="app.js"></script>',
            '<script src="glossary-data.js"></script><script src="app.js"></script>',
            1,
        )
        glossary_path.write_text(glossary, encoding="utf-8")

    terms = {}
    soup = BeautifulSoup(glossary, "html.parser")
    for card in soup.select(".term-card[id]"):
        if card.h3 is None or card.p is None:
            raise ValueError(f"glossary.html: term card {card.get('id')} missing h3 or p")
        terms[card["id"]] = {
            "name": card.h3.get_text(" ", strip=True),
            "definition": card.p.get_text(" ", strip=True),
        }
    missing = [alias for alias, target in ALIASES.items() if target not in terms]
    if missing:
        raise ValueError("glossary aliases point at missing terms: " + ", ".join(missing))
    (root / "glossary-data.js").write_text(
        "window.GLOSSARY_TERMS = " + json.dumps(terms, ensure_ascii=False) + ";\n" +
        "window.GLOSSARY_ALIASES = " + json.dumps(ALIASES, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    return terms


def _excluded_subsection(text: str, anchor: str) -> bool:
    if "自测与答案" in text or "写死项" in text:
        return True
    return re.fullmatch(r"section-\d+-\d+-0", anchor) is not None


def _subsection_text(heading) -> str:
    parts = [heading.get_text(" ", strip=True)]
    for sibling in heading.next_siblings:
        if getattr(sibling, "name", None) == "h3":
            break
        if getattr(sibling, "name", None) in ("script", "svg"):
            continue
        text = (sibling.get_text(" ", strip=True) if hasattr(sibling, "get_text")
                else str(sibling).strip())
        if text:
            parts.append(text)
    return " ".join(parts)


def build_search_index(root: Path = ROOT, terms: dict | None = None) -> int:
    root = Path(root)
    if terms is None:
        terms = build_glossary(root)
    names = ["index.html", "panorama.html", "evolution.html", "roadmap.html",
             "glossary.html", "direction-courses.html"]
    names += [path.name for path in sorted(root.glob("direction-*.html"))
              if path.name != "direction-courses.html"]
    index = []
    for name in names:
        path = root / name
        if not path.is_file():
            raise FileNotFoundError(f"search index input missing: {name}")
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        page_title = soup.title.get_text(" ", strip=True)
        for section in soup.select("main section[id]"):
            if section["id"] == "lesson-sources":
                continue
            heading = section.find("h2") or section.find("h1")
            if not heading:
                continue
            for tag in section.select("script, svg"):
                tag.decompose()
            content = section.get_text(" ", strip=True)
            index.append({
                "title": heading.get_text(" ", strip=True),
                "page": page_title,
                "url": f"{name}#{section['id']}",
                "text": content,
                "level": "section",
            })
            if section["id"] not in ("lesson-path", "lesson-check"):
                for subheading in section.find_all("h3", id=True):
                    title = subheading.get_text(" ", strip=True)
                    anchor = subheading["id"]
                    if _excluded_subsection(title, anchor):
                        continue
                    index.append({
                        "title": title,
                        "page": page_title,
                        "url": f"{name}#{anchor}",
                        "text": _subsection_text(subheading),
                        "level": "subsection",
                    })
        if name == "glossary.html":
            for target, item in terms.items():
                index.append({
                    "title": item["name"],
                    "page": "术语词典",
                    "url": f"glossary.html#{target}",
                    "text": item["definition"],
                    "level": "term",
                })
    (root / "search-index.js").write_text(
        "window.SEARCH_INDEX = " + json.dumps(index, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    return len(index)


def inject_learning_assets(root: Path = ROOT) -> None:
    for path in sorted(Path(root).glob("*.html")):
        html = path.read_text(encoding="utf-8")
        updated = html
        if 'href="learning.css"' not in updated:
            updated = updated.replace('</head>', '<link rel="stylesheet" href="learning.css"></head>', 1)
        if 'src="learning.js"' not in updated:
            updated = updated.replace('</body>', '<script src="learning.js"></script></body>', 1)
        if updated != html:
            path.write_text(updated, encoding="utf-8")


def build_all(root: Path = ROOT) -> dict[str, int]:
    root = Path(root)
    refresh_navigation(root)
    inject_detail_sections(root)
    terms = build_glossary(root)
    indexed = build_search_index(root, terms)
    inject_learning_assets(root)
    return {"indexed": indexed, "glossary_terms": len(terms)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--navigation-only", action="store_true",
                        help="only refresh navigation and learning assets")
    args = parser.parse_args(argv)
    if args.navigation_only:
        refresh_navigation(args.root)
        inject_learning_assets(args.root)
        print("Navigation refreshed")
        return 0
    result = build_all(args.root)
    print(f"Indexed {result['indexed']} destinations and {result['glossary_terms']} glossary terms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
