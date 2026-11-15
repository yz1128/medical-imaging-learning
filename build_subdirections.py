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

# 方向名 / 页面 / (标题, 范围提示) 全部来自课程目录，避免与课程页分叉。
def directions(root: Path = ROOT):
    from course_catalog import courses_for, load_catalog

    catalog = load_catalog(root / "content" / "courses.json", root=root)
    return tuple(
        (
            direction["overview_page"],
            direction["name"],
            tuple((course["title"], course["scope"])
                  for course in courses_for(catalog, direction["number"])),
        )
        for direction in catalog["directions"]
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
    direction_list = directions(ROOT)
    for page_no, (page, direction_name, items) in enumerate(direction_list, start=1):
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
    print(f'done: {changed} 个文件已写入，{len(direction_list)} 个方向页检查完毕')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
