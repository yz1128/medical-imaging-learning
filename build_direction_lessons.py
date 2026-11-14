"""Build the 45 self-contained lessons from the reviewed taxonomy manuscripts."""

from __future__ import annotations

import html
import re
from pathlib import Path
from urllib.parse import quote

import markdown
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "docs" / "taxonomy"
DIRECTIONS = (
    (1, "segmentation", "01-spatial.md"),
    (2, "classification", "02-decision.md"),
    (3, "radiomics", "03-quantification.md"),
    (4, "prognosis", "04-longitudinal.md"),
    (5, "domain-generalization", "05-generalization.md"),
)
DIR_NAMES = {
    1: "图像分割", 2: "疾病分类", 3: "影像组学", 4: "预后预测", 5: "域泛化",
}
RELATED_LESSONS = {
    1: (5, "domain-generalization", 9, "跨中心分割接域泛化"),
    2: (1, "segmentation", 8, "分类前的定位与分割"),
    3: (4, "prognosis", 4, "纵向特征接轨迹建模"),
    4: (3, "radiomics", 7, "轨迹建模前的 delta 特征"),
    5: (1, "segmentation", 9, "域偏移在分割任务中的评价"),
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


def section_targets() -> dict[tuple[int, str], str]:
    targets = {}
    for number, slug, filename in DIRECTIONS:
        manuscript = (SOURCES / filename).read_text(encoding="utf-8")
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
            slug = DIRECTIONS[int(code) - 1][1]
            target = f"direction-{slug}.html"
        return f"[{match.group(0)}]({target})" if target else match.group(0)
    pattern = r"(?:(0[1-5])\s+)?§\s*(\d+(?:\.\d+){0,2})"
    chunks = re.split(r"(```[\s\S]*?```|`[^`\n]*`)", body)
    return "".join(re.sub(pattern, replace, chunk) if i % 2 == 0 else chunk
                   for i, chunk in enumerate(chunks))


def render_body(body: str, owner: int, targets: dict[tuple[int, str], str]) -> tuple[str, list]:
    body = link_sections(body, owner, targets)
    body = re.sub(r"\[S(\d+)\]", lambda match: f"[S{match.group(1)}](#source-s{match.group(1)})", body)
    rendered = markdown.markdown(body, extensions=["tables", "fenced_code", "sane_lists"])
    rendered = re.sub(r"(<table>[\s\S]*?</table>)", r'<div class="table-wrap">\1</div>', rendered)
    fragment = BeautifulSoup(rendered, "html.parser")
    headings = fragment.find_all(["h2", "h3"])
    for index, heading in enumerate(headings, 1):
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


def subsection(manuscript: str, number: int, item: int) -> str:
    match = re.search(
        rf"(?ms)^## {number}\.{item} (.+?)\n(.*?)(?=^## |\Z)", manuscript
    )
    if not match:
        raise ValueError(f"Missing manuscript section {number}.{item}")
    body = re.sub(r"(?m)^---\s*$", "", match.group(2)).strip()
    return body


def references(ids: set[int], catalog: dict[int, tuple[str, str, str]]) -> str:
    rows = []
    for number in sorted(ids):
        if number not in catalog:
            raise ValueError(f"Source S{number} is absent from the manuscript catalog")
        title, url, status = catalog[number]
        label = html.escape(title)
        if url:
            label = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{label}</a>'
        state = ({"✅": "已核", "⚠️": "待核", "❌": "未找到", "⚡": "冲突"}
                 .get(next((mark for mark in ("✅", "⚠️", "❌", "⚡") if mark in status), ""), "待核"))
        rows.append(f'<li id="source-s{number}">[S{number}] {label} '
                    f'<span class="source-status" aria-label="来源状态：{state}" '
                    f'title="{html.escape(status, quote=True)}">{state}</span></li>')
    return "<ol class=\"sources\">" + "\n".join(rows) + "</ol>"


def build_chapters(number: int, slug: str, manuscript: str, head: str, foot: str,
                   catalog: dict[int, tuple[str, str, str]], targets: dict[tuple[int, str], str]) -> None:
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
        page_head = re.sub(r"<title>.*?</title>",
                           f"<title>{label} · {DIR_NAMES[number]} · 医学影像学习地图</title>", head, count=1)
        page_head = re.sub(r'<meta name="description" content="[^"]*">',
                           f'<meta name="description" content="{DIR_NAMES[number]}：{label}，包含共享定义、实践清单与来源。">',
                           page_head, count=1)
        source_block = f'<section id="lesson-sources" class="deep-lesson"><h2>章节引用来源</h2>{references(cited, catalog)}</section>' if cited else ""
        page = (page_head + '<main class="shell lesson-page">'
                f'<nav class="lesson-breadcrumb"><a href="direction-{slug}.html">{DIR_NAMES[number]}概览</a> / '
                f'<a href="direction-{slug}-topics.html">九课目录</a> / {label}</nav>'
                f'<section class="deep-lesson"><span class="kicker">{DIR_NAMES[number]}</span><h1>{label}</h1>'
                f'<p>按章节阅读；课内引用可跳转到对应的课程或附录。</p><ol>{toc}</ol></section>'
                + content + source_block
                + f'<nav class="lesson-pagination"><a href="direction-{slug}-topics.html">九课目录</a></nav>'
                + foot)
        (ROOT / chapter_name(slug, kind)).write_text(page, encoding="utf-8")


def build_course_map() -> None:
    seed = (ROOT / "direction-segmentation-topics.html").read_text(encoding="utf-8")
    head = seed[:seed.index('<main class="shell">')]
    foot = seed[seed.index("</main>"):]
    head = re.sub(r"<title>.*?</title>", "<title>研究方向与课程地图 · 医学影像学习地图</title>", head, count=1)
    groups = []
    for number, slug, filename in DIRECTIONS:
        manuscript = (SOURCES / filename).read_text(encoding="utf-8")
        links = []
        for title, _ in section_blocks(manuscript):
            match = re.match(rf"{number}\.([1-9])\s", title)
            if match:
                links.append(f'<li><a href="{lesson_name(slug, number, int(match.group(1)))}">{html.escape(title)}</a></li>')
        groups.append(f'<section id="direction-{slug}" class="deep-lesson"><h2>{DIR_NAMES[number]}</h2>'
                      f'<p><a href="direction-{slug}.html">方向概览</a> · '
                      f'<a href="{chapter_name(slug, "foundation")}">第 0 课</a> · '
                      f'<a href="{chapter_name(slug, "appendix")}">附录与来源</a></p>'
                      f'<ol>{"".join(links)}</ol></section>')
    page = (head + '<main class="shell lesson-page"><section class="hero"><div>'
            '<span class="eyebrow">COURSE MAP</span><h1>研究方向与课程地图</h1>'
            '<p>每个方向按第 0 课、九节课程、附录阅读。选择一个方向后，可以沿课程末尾的链接继续。</p>'
            '</div></section>' + "".join(groups) + foot)
    (ROOT / "direction-courses.html").write_text(page, encoding="utf-8")


def build_direction(number: int, slug: str, source_file: str,
                    targets: dict[tuple[int, str], str]) -> int:
    manuscript = (SOURCES / source_file).read_text(encoding="utf-8")
    catalog = source_catalog(manuscript)
    overview_path = ROOT / f"direction-{slug}.html"
    topics_path = ROOT / f"direction-{slug}-topics.html"
    topics_html = topics_path.read_text(encoding="utf-8")
    topics = BeautifulSoup(topics_html, "html.parser")
    cards = topics.select("#subdir-details article.subdir")
    if len(cards) != 9:
        raise ValueError(f"{topics_path.name}: expected nine existing direction cards")
    head = topics_html[:topics_html.index('<main class="shell">')]
    foot = topics_html[topics_html.index("</main>"):]
    build_chapters(number, slug, manuscript, head, foot, catalog, targets)
    count = 0
    for item, card in enumerate(cards, 1):
        anchor = f"sub-{number}-{item}"
        if card.get("id") != anchor:
            raise ValueError(f"{topics_path.name}: expected {anchor}")
        title = card.h3.get_text(" ", strip=True)
        scope = card.select_one(".subdir-scope").get_text(" ", strip=True)
        body = subsection(manuscript, number, item)
        extra_path = ROOT / "docs" / "lesson-extras" / f"{number}-{item}.md"
        if extra_path.exists():
            body += "\n\n" + extra_path.read_text(encoding="utf-8")
        cited = {int(x) for x in re.findall(r"\[S(\d+)\]", body)}
        rendered, headings = render_body(body, number, targets)
        fragment = BeautifulSoup(rendered, "html.parser")
        themes = fragment.find_all("h3")
        toc = '<nav class="lesson-toc" aria-label="本课目录"><strong>本课目录</strong>' + "".join(
            f'<a href="#{heading["id"]}">{html.escape(heading.get_text(" ", strip=True))}</a>'
            for heading in themes
        ) + '<a href="#lesson-sources">本课来源</a></nav>'
        first_theme = html.escape(themes[0].get_text(" ", strip=True))
        last_theme = html.escape(themes[-1].get_text(" ", strip=True))
        rendered = str(fragment)
        page = lesson_name(slug, number, item)
        prev_link = (f'<a href="{lesson_name(slug, number, item-1)}">← 上一课</a>'
                     if item > 1 else '<span></span>')
        next_link = (f'<a href="{lesson_name(slug, number, item+1)}">下一课 →</a>'
                     if item < 9 else '<span></span>')
        related_no, related_slug, related_item, related_label = RELATED_LESSONS[number]
        related = (f'<p class="lesson-related">跨方向继续：<a href="{lesson_name(related_slug, related_no, related_item)}">'
                   f'{html.escape(related_label)} →</a></p>')
        summary = card.find_all("p", recursive=False)
        summary_html = "\n".join(str(p) for p in summary[1:4])
        title_text = f"{number}.{item} {title} · 医学影像学习地图"
        page_head = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title_text)}</title>", head, count=1)
        page_head = re.sub(r'<meta name="description" content="[^"]*">',
                           f'<meta name="description" content="{DIR_NAMES[number]}第 {number}.{item} 课：{html.escape(title, quote=True)}。学习任务、方法、评价与复现实验。">',
                           page_head, count=1)
        page_html = (
            page_head + '<main class="shell lesson-page">\n'
            f'<nav class="lesson-breadcrumb"><a href="direction-{slug}.html#subdirections">{DIR_NAMES[number]}概览</a> / '
            f'<a href="direction-{slug}-topics.html#subdir-details">九课目录</a> / {number}.{item}</nav>\n'
            f'<section id="lesson-overview" class="deep-lesson"><span class="kicker">第 {number}.{item} 课 / 9</span>'
            f'<h1>{html.escape(title)}</h1><p class="lesson-scope">{html.escape(scope)}</p>'
            f'<div class="lesson-summary">{summary_html}</div>'
            '<p class="lesson-guide">学习顺序：先读任务设定，再逐节对照方法、评价口径与最小复现实验。'
            '文中的 ✅ / ⚠️ / ❌ / ⚡ 分别表示已核、待核、未找到与来源冲突。</p></section>\n'
            f'{toc}\n'
            f'<section id="lesson-content" class="lesson-content"><h2 id="section-{number}-{item}">从问题到复现</h2>{rendered}</section>\n'
            '<section id="lesson-check" class="deep-lesson lesson-check"><h2>学完后自测</h2><ol>'
            '<li>说清本课任务的输入、输出、标注条件和评价单位。</li>'
            f'<li>以“{first_theme}”为例，解释一种方法为什么适用，并指出一个会改变结论的评价口径。</li>'
            f'<li>围绕“{last_theme}”写一张复现实验卡：数据、患者划分、基线、主指标和失败分析。</li>'
            '</ol></section>\n'
            '<section id="lesson-sources" class="deep-lesson"><h2>本课来源</h2>'
            f'{references(cited, catalog)}</section>\n'
            f'{related}<nav class="lesson-pagination">{prev_link}<a href="direction-{slug}-topics.html#subdir-details">九课目录</a>{next_link}</nav>\n'
            + foot
        )
        (ROOT / page).write_text(page_html, encoding="utf-8")
        count += 1

        card_pattern = rf'(<article class="subdir" id="{anchor}">[\s\S]*?)(</article>)'
        cta = f'<p class="lesson-start"><a href="{page}">完整学习 {number}.{item} →</a></p>\n'
        def add_cta(match: re.Match[str]) -> str:
            block = re.sub(r'<p class="lesson-start">.*?</p>\s*', '', match.group(1))
            return block + cta + match.group(2)
        topics_html, matches = re.subn(card_pattern, add_cta, topics_html, count=1)
        if matches != 1:
            raise ValueError(f"Missing direction card {anchor}")

    topics_path.write_text(topics_html, encoding="utf-8")
    overview_html = overview_path.read_text(encoding="utf-8")
    for item in range(1, 10):
        anchor = f"sub-{number}-{item}"
        old = f'href="direction-{slug}-topics.html#{anchor}"'
        new = f'href="{lesson_name(slug, number, item)}"'
        if old in overview_html:
            overview_html = overview_html.replace(old, new)
        elif new not in overview_html:
            raise ValueError(f"Missing overview link to {anchor}")
    overview_html = re.sub(r"<!-- subdirections:start -->[\s\S]*?<!-- subdirections:end -->", "", overview_html)
    path_links = [f'<li><a href="{chapter_name(slug, "foundation")}">第 0 课：共享基础</a></li>']
    path_links += [f'<li><a href="{lesson_name(slug, number, item)}">第 {number}.{item} 课</a></li>'
                   for item in range(1, 10)]
    path_links += [f'<li><a href="{chapter_name(slug, "appendix")}">附录、清单与来源</a></li>',
                   '<li><a href="roadmap.html#first-project">实践项目与复现报告</a></li>']
    next_section = ('<section id="next" class="deep-lesson"><h2>建议学习顺序</h2>'
                    '<p>从共享基础开始，逐课学习方法与评价，最后完成一个项目。</p>'
                    f'<ol>{"".join(path_links)}</ol></section>')
    overview_html, next_count = re.subn(r'<section id="next"[\s\S]*?</section>',
                                        next_section, overview_html, count=1)
    if next_count != 1:
        raise ValueError(f"Missing learning path in {overview_path.name}")
    related_no, related_slug, related_item, related_label = RELATED_LESSONS[number]
    related_link = (f'<p class="related-course">跨方向课程：<a href="{lesson_name(related_slug, related_no, related_item)}">'
                    f'{html.escape(related_label)} →</a></p>')
    overview_html = re.sub(r'<p class="related-course">.*?</p>', '', overview_html)
    overview_html = re.sub(r'(<section id="combinations"[^>]*>\s*<h2>.*?</h2>)',
                           lambda match: match.group(1) + related_link, overview_html, count=1, flags=re.S)
    overview_path.write_text(overview_html, encoding="utf-8")
    return count


if __name__ == "__main__":
    targets = section_targets()
    built = sum(build_direction(*direction, targets) for direction in DIRECTIONS)
    build_course_map()
    print(f"Built {built} lessons from five taxonomy manuscripts")
