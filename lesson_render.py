"""Render the 45 lessons from the course catalog, taxonomy sources, and templates."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import quote

import markdown
from bs4 import BeautifulSoup

from course_catalog import courses_for, load_catalog_with_sources
from course_cards import load_course_cards, render_course_cards
from knowledge_map import map_anchor, render_map, term_links
from lesson_materials import (
    classify_source_status,
    load_claims,
    load_course_materials,
)
from site_shell import FOOTER, SCRIPTS, build_header, build_nav, render_nav
from site_templates import render

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "docs" / "taxonomy"
DIRECTIONS = (
    (1, "segmentation", "01-spatial.md"),
    (2, "classification", "02-decision.md"),
    (3, "radiomics", "03-quantification.md"),
    (4, "prognosis", "04-longitudinal.md"),
    (5, "domain-generalization", "05-generalization.md"),
)
RELATED_LESSONS = {
    1: (5, "domain-generalization", 9, "跨中心分割接域泛化"),
    2: (1, "segmentation", 8, "分类前的定位与分割"),
    3: (4, "prognosis", 4, "纵向特征接轨迹建模"),
    4: (3, "radiomics", 7, "轨迹建模前的 delta 特征"),
    5: (1, "segmentation", 9, "域偏移在分割任务中的评价"),
}
DIRECTION_SLUGS = {1: "segmentation", 2: "classification", 3: "radiomics",
                   4: "prognosis", 5: "domain-generalization"}
SUPPORT_CLASS = {
    "原文已核": "verified-text",
    "题录已核": "verified-biblio",
    "教学构造": "constructed",
    "项目约定": "convention",
    "待核": "pending",
    "冲突": "conflict",
    "未找到": "not-found",
}


def chapter_name(slug: str, kind: str) -> str:
    return f"direction-{slug}-{kind}.html"


def section_blocks(manuscript: str) -> list[tuple[str, str]]:
    headings = list(re.finditer(r"(?m)^## (.+)$", manuscript))
    return [(match.group(1), manuscript[match.end():headings[i + 1].start() if i + 1 < len(headings) else len(manuscript)].strip())
            for i, match in enumerate(headings)]


def section_id(title: str) -> str | None:
    match = re.match(r"(\d+(?:\.\d+){0,2})(?=[.\s])", title)
    return "section-" + match.group(1).replace(".", "-") if match else None


def section_targets(catalog: dict, manuscripts: dict[int, str]) -> dict[tuple[int, str], str]:
    targets = {}
    for direction in catalog["directions"]:
        number, slug = direction["number"], direction["slug"]
        manuscript = manuscripts[number]
        for title, body in section_blocks(manuscript):
            code = re.match(r"(\d+(?:\.\d+){0,2})(?=[.\s])", title)
            if not code:
                continue
            key = code.group(1)
            kind = "foundation" if key == "0" or key == f"{number}.0" else (
                "lesson" if re.fullmatch(rf"{number}\.[1-9]", key) else "appendix")
            page = lesson_name(slug, number, int(key.split(".")[1])) if kind == "lesson" else chapter_name(slug, kind)
            targets[(number, key)] = f"{page}#section-{key.replace('.', '-')}"
            for heading in re.findall(r"(?m)^### (.+)$", body):
                child = re.match(r"(\d+(?:\.\d+){1,2})(?=[.\s])", heading)
                if child:
                    child_key = child.group(1)
                    targets[(number, child_key)] = f"{page}#section-{child_key.replace('.', '-')}"
    return targets


def link_sections(body: str, owner: int, targets: dict[tuple[int, str], str]) -> str:
    def replace(match: re.Match[str]) -> str:
        direction = int(match.group(1)) if match.group(1) else owner
        code = match.group(2)
        target = targets.get((direction, code))
        if not target:
            matches = [value for (number, key), value in targets.items() if key == code]
            if len(matches) == 1:
                target = matches[0]
        if not target:
            parent = code
            while "." in parent and not target:
                parent = parent.rsplit(".", 1)[0]
                target = targets.get((direction, parent))
                if not target:
                    matches = [value for (number, key), value in targets.items() if key == parent]
                    if len(matches) == 1:
                        target = matches[0]
        if not target and code in {str(number) for number in range(1, 6)}:
            target = f"direction-{DIRECTION_SLUGS[int(code)]}.html"
        return f"[{match.group(0)}]({target})" if target else match.group(0)
    pattern = r"(?:(0[1-5])\s+)?§\s*(\d+(?:\.\d+){0,2})"
    chunks = re.split(r"(```[\s\S]*?```|`[^`\n]*`)", body)
    return "".join(re.sub(pattern, replace, chunk) if i % 2 == 0 else chunk
                   for i, chunk in enumerate(chunks))


def render_body(body: str, owner: int, targets: dict[tuple[int, str], str],
                heading_offset: int = 0) -> tuple[str, list]:
    body = link_sections(body, owner, targets)
    body = re.sub(r"\[S(\d+)\]", lambda match: f"[S{match.group(1)}](#source-s{match.group(1)})", body)
    rendered = markdown.markdown(body, extensions=["tables", "fenced_code", "sane_lists"])
    rendered = re.sub(r"(<table>[\s\S]*?</table>)", r'<div class="table-wrap">\1</div>', rendered)
    fragment = BeautifulSoup(rendered, "html.parser")
    headings = fragment.find_all(["h2", "h3"])
    for index, heading in enumerate(headings, heading_offset + 1):
        heading["id"] = section_id(heading.get_text(" ", strip=True)) or f"topic-{owner}-{index}"
    return str(fragment), headings


def lesson_name(slug: str, number: int, item: int) -> str:
    return f"direction-{slug}-{number}-{item}.html"


def source_catalog(manuscript: str) -> dict[int, tuple[str, str, str]]:
    catalog = {}
    for line in manuscript.splitlines():
        match = re.match(r"^\| S(\d+) \| (.+?) \| (.+?) \| (.+?) \|", line)
        if not match:
            continue
        number, title, identifier, status = match.groups()
        doi = re.search(r"10\.\d{4,9}/[A-Za-z0-9./()_:;<>-]+", identifier)
        arxiv = re.search(r"arXiv[: ]+(\d{4}\.\d{4,5})", identifier, re.I)
        url = re.search(r"https?://[^\s，；）（|]+", identifier)
        link = ("https://doi.org/" + quote(doi.group().rstrip(".,"), safe="/") if doi else
                "https://arxiv.org/abs/" + arxiv.group(1) if arxiv else
                url.group().rstrip(".,") if url else "")
        if not link and "PyRadiomics" in title:
            filename = "imageoperations.py" if "imageoperations.py" in title else "featureextractor.py"
            link = f"https://github.com/AIM-Harvard/pyradiomics/blob/master/radiomics/{filename}"
        if link and re.search(r"[，；（）\s]", link):
            raise ValueError(f"Invalid source URL for S{number}: {link}")
        catalog[int(number)] = (title, link, status)
    return catalog


def subsection(manuscript: str, section: str) -> str:
    match = re.search(
        rf"(?ms)^## {re.escape(section)} (.+?)\n(.*?)(?=^## |\Z)", manuscript
    )
    if not match:
        raise ValueError(f"Missing manuscript section {section}")
    body = re.sub(r"(?m)^---\s*$", "", match.group(2)).strip()
    return body


def evidence_badge(level: str, detail: str = "") -> str:
    css = SUPPORT_CLASS.get(level, "pending")
    title = f' title="{html.escape(detail, quote=True)}"' if detail else ""
    return (f'<span class="source-status evidence-badge evidence-{css}" '
            f'aria-label="证据等级：{html.escape(level)}"{title}>{html.escape(level)}</span>')


def references(ids: set[int], catalog: dict[int, tuple[str, str, str]]) -> str:
    rows = []
    for number in sorted(ids):
        if number not in catalog:
            raise ValueError(f"Source S{number} is absent from the manuscript catalog")
        title, url, status = catalog[number]
        label = html.escape(title)
        if url:
            label = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{label}</a>'
        state = classify_source_status(status)
        rows.append(f'<li id="source-s{number}">[S{number}] {label} '
                    f'{evidence_badge(state, status)}</li>')
    return "<ol class=\"sources\">" + "\n".join(rows) + "</ol>"


def _normal_heading(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def render_starter(teaching: dict | None, theme_ids: dict[str, str],
                   course: dict, by_id: dict, terms: dict) -> str:
    if not teaching:
        return ""
    intro = teaching["starter"]
    concept, practice = [layer["headings"][0] for layer in teaching["layers"][:2]]
    related = by_id[intro["related"]]
    before = "".join(
        f'<a href="{by_id[key]["page"]}">{key} {html.escape(by_id[key]["title"])}</a>'
        for key in course["prerequisites"]
    ) or '<a href="index.html#map-image">影像基础</a>'
    after = by_id.get(f'{course["direction_number"]}.{course["order"] + 1}')
    next_link = (f'<a href="{after["page"]}">{after["id"]} {html.escape(after["title"])}</a>'
                 if after else '<a href="direction-courses.html">其他方向</a>')
    return (
        '<div class="lesson-starter">'
        f'<h2>{html.escape(intro["title"])}</h2>'
        f'<p>{html.escape(intro["example"])}</p>{term_links(intro, terms)}'
        '<nav class="topic-neighbors" aria-label="知识关联">'
        f'<div><small>先了解</small>{before}</div>'
        f'<div><small>接着看</small>{next_link}</div>'
        f'<div><small>跨方向 · {html.escape(related["direction_name"])}</small>'
        f'<a href="{related["page"]}">{html.escape(intro["connection"])}</a></div></nav>'
        '<nav class="topic-jumps" aria-label="本篇内容">'
        f'<a href="#{theme_ids[concept]}">概念讲解</a>'
        f'<a href="#{theme_ids[practice]}">具体示例</a>'
        '<a href="#lesson-research">研究方法</a><a href="#lesson-sources">资料来源</a></nav></div>'
    )


def render_teaching_path(course: dict, teaching: dict | None,
                         theme_ids: dict[str, str],
                         next_course: dict | None = None) -> str:
    if not teaching:
        return ('<p class="lesson-empty">本课的分层教学导航尚未配置；'
                '先按正文主题顺序阅读，并用文末来源核对关键数字。</p>')
    objectives = "".join(f"<li>{html.escape(item)}</li>" for item in teaching["objectives"])
    prerequisites = " · ".join(
        f'<a href="{html.escape(item["href"], quote=True)}">{html.escape(item["label"])}</a>'
        for item in teaching["prerequisites"]
    )
    layers = []
    for layer in teaching["layers"]:
        links = []
        for heading in layer["headings"]:
            anchor = theme_ids[heading]
            links.append(f'<li><a href="#{anchor}">{html.escape(heading)}</a></li>')
        layers.append(
            f'<article class="lesson-layer"><span class="lesson-layer-label">'
            f'{html.escape(layer["label"])}</span>'
            f'<p class="lesson-layer-desc">{html.escape(layer["description"])}</p>'
            f'<ol class="lesson-layer-links">{"".join(links)}</ol></article>'
        )
    if next_course:
        next_html = (
            f'<p class="lesson-next"><strong>下一步</strong>：'
            f'<a href="{html.escape(next_course["page"], quote=True)}">'
            f'{next_course["id"]} {html.escape(next_course["title"])} →</a>。'
            '先试着不看答案讲一遍本课例子，再做自测。'
        )
    else:
        next_html = (
            '<p class="lesson-next"><strong>下一步</strong>：本方向已到最后一课，'
            '回到<a href="direction-courses.html">课程地图</a>选择下一方向，'
            '或进入<a href="roadmap.html#first-project">实践项目</a>。'
        )
    return (
        '<section id="lesson-path" class="deep-lesson lesson-path">'
        '<h2>本课怎么学</h2>'
        '<div class="lesson-objectives"><h3>学完能做什么</h3>'
        f'<ul>{"".join(objectives)}</ul></div>'
        f'<p class="lesson-prereq"><strong>需要时查阅</strong>　{prerequisites}</p>'
        f'<div class="lesson-layer-grid">{"".join(layers)}</div>'
        f'{next_html}'
        '</section>'
    )


def _answer_details(question: dict) -> str:
    steps = "".join(f"<li>{html.escape(item)}</li>" for item in question["steps"])
    misconceptions = "".join(
        f"<li>{html.escape(item)}</li>" for item in question["misconceptions"])
    self_check = "".join(f"<li>{html.escape(item)}</li>" for item in question["self_check"])
    if question["format"] == "choice":
        answer_text = f'{chr(65 + question["answer"])}. {question["options"][question["answer"]]}'
        label = "查看完整解析与自查点"
    else:
        answer_text = question["answer"]
        label = "查看答案、步骤与自查点"
    return (
        f'<details class="question-answer"><summary>{label}</summary>'
        f'<div class="answer-body"><p><strong>答案</strong>：{html.escape(answer_text)}</p>'
        f'<p><strong>为什么</strong>：{html.escape(question["explanation"])}</p>'
        f'<p><strong>解题步骤</strong></p><ol>{steps}</ol>'
        f'<p><strong>常见误解</strong></p><ul>{misconceptions}</ul>'
        f'<p><strong>自查点</strong></p><ul>{self_check}</ul></div></details>'
    )


def render_questions(course: dict, data: dict | None) -> str:
    if not data:
        return ('<p class="lesson-empty">本课的自测题库尚未配置。先用“本课怎么学”的三层目标自查；'
                '题库完成后会在这里提供概念、计算与解释题。</p>')
    rendered = ['<p class="lesson-guide">先独立作答，再展开解析。选择题点击选项会立即判分；'
                '简答题的答案默认折叠。每题都给出步骤、常见误解与自查点。</p>']
    for question in data["questions"]:
        qid = html.escape(question["id"], quote=True)
        kind = html.escape(question["kind"])
        format_label = "选择题" if question["format"] == "choice" else "简答题"
        block = [f'<article class="lesson-question" id="{qid}" data-question-id="{qid}">',
                 f'<p class="question-meta">{kind} · {format_label}</p>',
                 f'<h3>{html.escape(question["prompt"])}</h3>']
        if question["format"] == "choice":
            answer_letter = chr(65 + question["answer"])
            options = "".join(
                f'<button type="button" class="quiz-option" data-choice="{chr(65 + index)}">'
                f'{chr(65 + index)}. {html.escape(option)}</button>'
                for index, option in enumerate(question["options"])
            )
            block.append(
                f'<div class="quiz lesson-quiz" data-quiz data-answer="{answer_letter}" '
                f'data-explain="{html.escape(question["explanation"], quote=True)}">'
                f'<div class="quiz-options">{options}</div>'
                '<p class="quiz-feedback" role="status" aria-live="polite"></p></div>'
            )
        block.append(_answer_details(question))
        block.append('</article>')
        rendered.append("".join(block))
    return "".join(rendered)


def render_claims(course_id: str, claims: list[dict] | None,
                  catalog: dict[int, tuple[str, str, str]], claims_data: dict) -> str:
    if not claims:
        return ""
    rows = []
    for claim in claims:
        support = claim["support"]
        levels = []
        for source in claim["sources"]:
            if source not in catalog:
                raise ValueError(f"{claim['id']} 引用了来源表之外的 S{source}")
            levels.append(classify_source_status(catalog[source][2]))
        if support == "原文已核":
            if "原文已核" not in levels:
                raise ValueError(f"{claim['id']} 标为原文已核，但所列来源没有原文级核验")
        if support == "题录已核":
            if not any(level in ("题录已核", "原文已核") for level in levels):
                raise ValueError(f"{claim['id']} 标为题录已核，但所列来源没有题录级核验")
        links = " ".join(
            f'<a href="#source-s{source}">[S{source}]</a>' for source in claim["sources"]
        ) or "—"
        rows.append(
            '<tr>'
            f'<td>{html.escape(claim["claim"])}</td>'
            f'<td>{evidence_badge(support, claim["note"])}</td>'
            f'<td>{links}</td>'
            f'<td>{html.escape(claim["location"])}</td>'
            f'<td>{html.escape(claim["note"])}</td>'
            '</tr>'
        )
    legend = "".join(
        f'<li><strong>{html.escape(level)}</strong>：{html.escape(claims_data["legend"][level])}</li>'
        for level in SUPPORT_CLASS
    )
    return (
        '<section id="lesson-claims" class="deep-lesson lesson-claims">'
        '<h2>关键论断与证据等级</h2>'
        '<p class="lesson-guide">这里记录本课最容易被误引的论断，以及每条论断到底核到了哪一步。'
        '证据等级不替代原文阅读，也不把教学构造或项目约定抬成文献结论。</p>'
        '<div class="table-wrap"><table class="claims-table">'
        '<thead><tr><th>论断</th><th>证据等级</th><th>来源</th><th>核验位置</th><th>说明</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        f'<details class="evidence-legend"><summary>证据等级怎么读（核验日期 {html.escape(claims_data["checked_at"])}）</summary>'
        f'<ul>{legend}</ul></details>'
        '</section>'
    )


def render_topics_sections(catalog: dict, cards: dict[str, dict],
                           direction_number: int) -> str:
    courses = courses_for(catalog, direction_number)
    links = "\n".join(
        f'<a href="#sub-{course["id"].replace(".", "-")}">'
        f'{course["id"]} {html.escape(course["title"], quote=False)}</a>'
        for course in courses
    )
    return (
        f'<nav class="subdir-index" aria-label="细分方向索引">\n{links}\n</nav>\n'
        f'<div class="subdir-grid">\n{render_course_cards(catalog, cards, direction_number)}\n</div>'
    )


def build_topics_page(direction: dict, catalog: dict, cards: dict[str, dict],
                      source_root: Path, out_root: Path) -> None:
    page = direction["topics_page"]
    source_path = source_root / "content" / "topic-pages" / page
    try:
        raw = source_path.read_bytes().decode("utf-8")
    except OSError as exc:
        raise ValueError(f"无法读取 topics 维护源 {source_path}: {exc}") from exc

    start = "<!-- course-cards:start -->"
    end = "<!-- course-cards:end -->"
    if raw.count(start) != 1 or raw.count(end) != 1 or raw.index(start) >= raw.index(end):
        raise ValueError(f"{page}: course-cards 标记缺失、重复或顺序错误")

    sections = render_topics_sections(catalog, cards, direction["number"])
    pattern = re.compile(re.escape(start) + r"[\s\S]*?" + re.escape(end))
    updated, count = pattern.subn(lambda _: sections, raw, count=1)
    if count != 1:
        raise ValueError(f"{page}: course-cards 生成区域无法替换")
    (Path(out_root) / page).write_bytes(render_nav(updated, page).encode("utf-8"))


def summary_html(course: dict) -> str:
    summary = course["summary"]
    return "\n".join((
        f'<p><strong>一句话定位</strong>：{html.escape(summary["position"])}</p>',
        f'<p><strong>必报指标</strong>：{html.escape(summary["metrics"])}</p>',
        f'<p><strong>典型实现</strong>：{html.escape(summary["implementation"])}</p>',
    ))


def _write_page(out_root: Path, template_root: Path, page: str, title: str,
                main_class: str, content: str) -> None:
    page_html = render(
        template_root, "base.html",
        title=html.escape(title),
        nav=build_header(page),
        main_class=main_class,
        content=content.rstrip("\n"),
        footer=FOOTER,
        scripts=SCRIPTS,
    )
    (out_root / page).write_text(page_html, encoding="utf-8")


def build_chapters(direction: dict, manuscript: str, catalog: dict,
                   targets: dict[tuple[int, str], str], out_root: Path,
                   template_root: Path) -> None:
    number, slug, name = direction["number"], direction["slug"], direction["name"]
    blocks = {"foundation": [], "appendix": []}
    for title, body in section_blocks(manuscript):
        match = re.match(r"(\d+(?:\.\d+){0,2})(?=[.\s])", title)
        code = match.group(1) if match else ""
        if re.fullmatch(rf"{number}\.[1-9]", code):
            continue
        kind = "foundation" if code in ("0", f"{number}.0") else "appendix"
        cited = {int(x) for x in re.findall(r"\[S(\d+)\]", body)}
        rendered, _ = render_body(body, number, targets)
        anchor = section_id(title) or f"appendix-{len(blocks[kind]) + 1}"
        blocks[kind].append((title, anchor, rendered, cited))
    for kind, chapters in blocks.items():
        label = "第 0 课：共享基础" if kind == "foundation" else "附录：接口、清单与来源"
        toc = "".join(f'<li><a href="#{anchor}">{html.escape(title)}</a></li>'
                      for title, anchor, _, _ in chapters)
        content = "".join(f'<section id="{anchor}" class="lesson-content"><h2>{html.escape(title)}</h2>{body}</section>'
                          for title, anchor, body, _ in chapters)
        cited = set().union(*(entry[3] for entry in chapters))
        source_block = (f'<section id="lesson-sources" class="deep-lesson"><h2>章节引用来源</h2>'
                        f'{references(cited, catalog)}</section>' if cited else "")
        breadcrumb = (f'<a href="direction-{slug}.html">{name}概览</a> / '
                      f'<a href="direction-{slug}-topics.html">九课目录</a> / {label}')
        page_content = render(
            template_root, "chapter.html",
            breadcrumb=breadcrumb,
            kicker=name,
            title=label,
            intro=(f'初次阅读可以先看<a href="index.html#map-image">基础概念</a>，'
                   f'再读<a href="{lesson_name(slug, number, 1)}">本方向第一个专题</a>。'
                   '做研究时，回到这里核对数据划分、评分规则和来源标记。'
                   if kind == "foundation" else "按章节查找实验清单和参考来源。"),
            toc=toc,
            content=content,
            source_block=source_block,
            pagination=f'<a href="direction-{slug}-topics.html">九课目录</a>',
        )
        _write_page(out_root, template_root, chapter_name(slug, kind),
                    f"{label} · {name} · 医学影像学习地图", "shell lesson-page", page_content)


def build_course_map(catalog: dict, out_root: Path, template_root: Path, starters: dict) -> None:
    groups = []
    by_id = {course["id"]: course for course in catalog["courses"]}
    for direction in catalog["directions"]:
        number, slug, name = direction["number"], direction["slug"], direction["name"]
        links = []
        for course in courses_for(catalog, number):
            prerequisites = course.get("prerequisites") or []
            prereq_html = ""
            if prerequisites:
                labels = ", ".join(
                    f'<a href="{by_id[item]["page"]}">{item}</a>' for item in prerequisites
                )
                prereq_html = f' <span class="course-prereq">先修 {labels}</span>'
            badge = (f'<span class="course-progress-badge" '
                     f'data-course-progress-badge="{course["id"]}">未标记</span>')
            prompt = starters.get(course["id"])
            hint = f'<span class="course-prompt">{html.escape(prompt["title"])}</span>' if prompt else ""
            links.append(
                f'<li><a href="{course["page"]}" data-course-link '
                f'data-course-id="{course["id"]}" '
                f'data-course-title="{html.escape(course["title"], quote=True)}">'
                f'{course["id"]} {html.escape(course["title"])}</a>'
                f'{prereq_html}{badge}{hint}</li>'
            )
        groups.append(
            f'<section id="direction-{slug}" class="deep-lesson"><h2>{html.escape(name)}</h2>'
            f'<p><a href="{direction["overview_page"]}">方向概览</a> · '
            f'<a href="{direction["foundation_page"]}">第 0 课</a> · '
            f'<a href="{direction["appendix_page"]}">附录与来源</a></p>'
            f'<ol>{"".join(links)}</ol></section>'
        )
    first = catalog["courses"][0]
    continue_block = (
        '<section id="continue-learning" class="deep-lesson continue-learning" '
        'data-continue-learning><h2>继续学习</h2>'
        '<p class="continue-copy" data-continue-copy>按课程顺序，从第一门尚未完成的课继续；'
        '进度只保存在当前浏览器或本地学习库。</p>'
        f'<a class="continue-link" data-continue-link href="{first["page"]}">'
        f'从 {first["id"]} {html.escape(first["title"])} 开始 →</a></section>'
    )
    content = render(template_root, "course-map.html",
                     continue_block=continue_block, groups="".join(groups))
    _write_page(out_root, template_root, "direction-courses.html",
                "研究方向与课程地图 · 医学影像学习地图", "shell lesson-page", content)


def update_overview(direction: dict, source_root: Path, out_root: Path) -> None:
    slug, number = direction["slug"], direction["number"]
    overview_path = source_root / "pages" / direction["overview_page"]
    overview_html = render_nav(overview_path.read_text(encoding="utf-8"), direction["overview_page"])
    for item in range(1, 10):
        anchor = f"sub-{number}-{item}"
        old = f'href="direction-{slug}-topics.html#{anchor}"'
        new = f'href="{lesson_name(slug, number, item)}"'
        if old in overview_html:
            overview_html = overview_html.replace(old, new)
        elif new not in overview_html:
            raise ValueError(f"Missing overview link to {anchor}")
    overview_html = re.sub(r"<!-- subdirections:start -->[\s\S]*?<!-- subdirections:end -->", "", overview_html)
    path_links = [f'<li><a href="{direction["foundation_page"]}">第 0 课：共享基础</a></li>']
    path_links += [f'<li><a href="{lesson_name(slug, number, item)}">第 {number}.{item} 课</a></li>'
                   for item in range(1, 10)]
    path_links += [f'<li><a href="{direction["appendix_page"]}">附录、清单与来源</a></li>',
                   '<li><a href="roadmap.html#first-project">实践项目与复现报告</a></li>']
    next_section = ('<section id="next" class="deep-lesson"><h2>建议学习顺序</h2>'
                    '<p>从共享基础开始，逐课学习方法与评价，最后完成一个项目。</p>'
                    f'<ol>{"".join(path_links)}</ol></section>')
    overview_html, next_count = re.subn(r'<section id="next"[\s\S]*?</section>',
                                        next_section, overview_html, count=1)
    if next_count != 1:
        raise ValueError(f"Missing learning path in {direction['overview_page']}")
    related_no, related_slug, related_item, related_label = RELATED_LESSONS[number]
    related_link = (f'<p class="related-course">跨方向课程：<a href="{lesson_name(related_slug, related_no, related_item)}">'
                    f'{html.escape(related_label)} →</a></p>')
    overview_html = re.sub(r'<p class="related-course">.*?</p>', '', overview_html)
    overview_html = re.sub(r'(<section id="combinations"[^>]*>\s*<h2>.*?</h2>)',
                           lambda match: match.group(1) + related_link, overview_html, count=1, flags=re.S)
    (out_root / direction["overview_page"]).write_text(overview_html, encoding="utf-8")


def build_direction(direction: dict, courses: list[dict], targets: dict[tuple[int, str], str],
                    source_root: Path, out_root: Path, template_root: Path,
                    claims_data: dict, manuscript: str, by_id: dict, terms: dict) -> dict:
    number, slug = direction["number"], direction["slug"]
    starters = {}
    catalog = source_catalog(manuscript)
    build_chapters(direction, manuscript, catalog, targets, out_root, template_root)
    for course in courses:
        body = subsection(manuscript, course["body_section"])
        rendered, headings = render_body(body, number, targets)
        extra = ""
        walkthrough = ""
        if course["extra_source"]:
            extra = (source_root / course["extra_source"]).read_text(encoding="utf-8")
            examples, example_headings = render_body(extra, number, targets, heading_offset=len(headings))
            headings = example_headings + headings
            walkthrough = (f'<div class="lesson-examples">{examples}</div>'
                           f'<a href="index.html#{map_anchor(course["id"])}">返回知识导航 ↑</a>'
                           '<h2 id="lesson-research">进阶阅读 · 研究问题与方法</h2>')
        cited = {int(x) for x in re.findall(r"\[S(\d+)\]", body + "\n" + extra)}
        themes = [heading for heading in headings if heading.name == "h3"]
        if not themes:
            raise ValueError(f"{course['id']} has no h3 teaching themes")
        theme_ids = {}
        for heading in themes:
            text = _normal_heading(heading.get_text(" ", strip=True))
            if text in theme_ids:
                raise ValueError(f"{course['id']} 有重复 h3: {text}")
            theme_ids[text] = heading["id"]
        materials = load_course_materials(course, source_root, set(theme_ids), claims_data)
        if materials["teaching"]:
            starters[course["id"]] = materials["teaching"]["starter"]
        next_course = next((item for item in courses if item["order"] == course["order"] + 1), None)
        path_html = render_teaching_path(course, materials["teaching"], theme_ids, next_course)
        questions_html = render_questions(course, materials["questions"])
        claims_html = render_claims(course["id"], materials["claims"], catalog, claims_data)
        if materials["claims"]:
            cited |= {source for claim in materials["claims"] for source in claim["sources"]}
        toc_links = "".join(
            f'<a href="#{heading["id"]}">{html.escape(heading.get_text(" ", strip=True))}</a>'
            for heading in themes
        )
        toc_links += '<a href="#lesson-check">本课自测</a>'
        if claims_html:
            toc_links += '<a href="#lesson-claims">证据等级</a>'
        toc = ('<nav class="lesson-toc" aria-label="本课目录"><strong>本课目录</strong>'
               f'{toc_links}<a href="#lesson-sources">本课来源</a></nav>')
        item = course["order"]
        prev_link = (f'<a href="{lesson_name(slug, number, item - 1)}">← 上一课</a>'
                     if item > 1 else '<span></span>')
        next_link = (f'<a href="{lesson_name(slug, number, item + 1)}">下一课 →</a>'
                     if item < 9 else '<span></span>')
        related_no, related_slug, related_item, related_label = RELATED_LESSONS[number]
        related = (f'<p class="lesson-related">跨方向继续：<a href="{lesson_name(related_slug, related_no, related_item)}">'
                   f'{html.escape(related_label)} →</a></p>')
        breadcrumb = (f'<a href="index.html#{map_anchor(course["id"])}">知识导航</a> / '
                      f'<a href="direction-{slug}.html#subdirections">{direction["name"]}</a> / '
                      f'<a href="direction-{slug}-topics.html#subdir-details">方向目录</a> / {course["id"]}')
        page_content = render(
            template_root, "lesson.html",
            breadcrumb=breadcrumb,
            kicker=f'{direction["name"]} · 第 {item} 课，共 9 课',
            starter=render_starter(materials["teaching"], theme_ids, course, by_id, terms),
            course_id=course["id"],
            title=html.escape(course["title"]),
            scope=html.escape(course["scope"]),
            summary=summary_html(course),
            path=path_html,
            toc=toc,
            content_anchor=f'section-{number}-{item}',
            walkthrough=walkthrough,
            body=rendered,
            questions=questions_html,
            claims_section=claims_html,
            sources=references(cited, catalog),
            related=related,
            pagination=(f'{prev_link}<a href="direction-{slug}-topics.html#subdir-details">九课目录</a>{next_link}'),
        )
        _write_page(out_root, template_root, course["page"],
                    f'{course["id"]} {course["title"]} · 医学影像学习地图',
                    "shell lesson-page", page_content)
    update_overview(direction, source_root, out_root)
    return starters


def build_all(source_root: Path = ROOT, out_root: Path = ROOT,
              template_root: Path | None = None, *, catalog: dict | None = None,
              manuscripts: dict[int, str] | None = None) -> dict:
    source_root = Path(source_root).resolve()
    out_root = Path(out_root).resolve()
    template_root = Path(template_root).resolve() if template_root else source_root / "templates"
    out_root.mkdir(parents=True, exist_ok=True)
    if catalog is None:
        catalog, manuscripts = load_catalog_with_sources(source_root / "content" / "courses.json", source_root)
    elif manuscripts is None:
        manuscripts = {
            d["number"]: (source_root / d["source"]).read_text(encoding="utf-8")
            for d in catalog["directions"]
        }
    cards = load_course_cards(source_root)
    for direction in catalog["directions"]:
        build_topics_page(direction, catalog, cards, source_root, out_root)
    claims_data = load_claims(source_root, {course["id"] for course in catalog["courses"]})
    targets = section_targets(catalog, manuscripts)
    by_id = {course["id"]: course for course in catalog["courses"]}
    glossary = json.loads((source_root / "content" / "glossary.json").read_text("utf-8"))
    terms = {term["id"]: term for term in glossary["terms"]}
    starters = {}
    for direction in catalog["directions"]:
        starters.update(build_direction(direction, courses_for(catalog, direction["number"]),
                                        targets, source_root, out_root, template_root, claims_data,
                                        manuscripts[direction["number"]], by_id, terms))
    build_course_map(catalog, out_root, template_root, starters)
    basics = json.loads((source_root / "content" / "map-basics.json").read_text("utf-8"))
    home = render(source_root / "pages", "index.html", nav=build_nav("index.html"),
                  knowledge_map=render_map(catalog, starters, terms, basics))
    (out_root / "index.html").write_text(home, encoding="utf-8")
    term_topics = {}
    for entry in basics + [dict(info, id=key) for key, info in starters.items()]:
        for term in entry["terms"]:
            term_topics.setdefault(term, []).append((map_anchor(entry["id"]), entry["title"]))
    return {"lessons": len(catalog["courses"]), "chapters": len(catalog["directions"]) * 2,
            "course_map": 1, "courses": len(catalog["courses"]), "term_topics": term_topics}
