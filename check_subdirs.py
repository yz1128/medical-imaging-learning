"""Verify the sub-directions detail pages for the five directions (stdlib only)."""
from __future__ import annotations

import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "dist"

PAGES = (
    ('direction-segmentation-topics.html', 1),
    ('direction-classification-topics.html', 2),
    ('direction-radiomics-topics.html', 3),
    ('direction-prognosis-topics.html', 4),
    ('direction-domain-generalization-topics.html', 5),
)

ORIGINAL_SECTIONS = ('subdirections', 'subdir-details')


def _classes(attrs) -> list[str]:
    for key, value in attrs:
        if key == 'class' and value:
            return value.split()
    return []


def _attr(attrs, name):
    for key, value in attrs:
        if key == name:
            return value
    return None


class SubdirParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: dict[str, int] = {}
        self.articles: list[dict] = []
        self.links: list[dict] = []
        self.nav_depth = 0
        self._article: dict | None = None
        self._link: dict | None = None
        self._text_field: tuple[dict, str] | None = None

    def handle_starttag(self, tag, attrs):
        classes = _classes(attrs)
        ident = _attr(attrs, 'id')
        if ident:
            self.ids[ident] = self.ids.get(ident, 0) + 1
        if tag == 'nav' and 'subdir-index' in classes:
            self.nav_depth = 1
        elif self.nav_depth and tag == 'nav':
            self.nav_depth += 1
        if tag == 'article' and 'subdir' in classes:
            self._article = {'id': ident, 'class_hits': 1, 'h3': None, 'scope': False,
                             'todo': False, 'sources': False, 'h4': None, 'ul': False}
            self.articles.append(self._article)
        elif self._article is not None:
            if tag == 'p' and 'subdir-scope' in classes:
                self._article['scope'] = True
            elif tag == 'p' and 'subdir-todo' in classes:
                self._article['todo'] = True
            elif tag == 'div' and 'subdir-sources' in classes:
                self._article['sources'] = True
            elif tag == 'ul' and 'sources' in classes:
                self._article['ul'] = True
        if tag == 'a' and self.nav_depth:
            self._link = {'href': _attr(attrs, 'href'), 'text': ''}
            self.links.append(self._link)
        if tag == 'h3' and self._article is not None and self._article['h3'] is None:
            self._text_field = (self._article, 'h3')
        if tag == 'h4' and self._article is not None and self._article['sources']:
            self._text_field = (self._article, 'h4')

    def handle_endtag(self, tag):
        if tag == 'nav' and self.nav_depth:
            self.nav_depth -= 1
        if tag == 'a':
            self._link = None
        if tag == 'article':
            self._article = None
        if tag in ('h3', 'h4'):
            self._text_field = None

    def handle_data(self, data):
        if self._link is not None and self.nav_depth:
            self._link['text'] += data
        if self._text_field is not None:
            field = self._text_field[1]
            current = self._text_field[0][field] or ''
            self._text_field[0][field] = (current + data).strip()


def check_page(page: str, page_no: int) -> dict:
    raw = (ROOT / page).read_text(encoding='utf-8')
    parser = SubdirParser()
    parser.feed(raw)
    parser.close()

    articles = parser.articles
    links = parser.links
    problems: list[str] = []

    def expect(ok: bool, message: str) -> None:
        if not ok:
            problems.append(message)

    expect(parser.ids.get('subdirections', 0) == 1,
           f'id=subdirections 出现 {parser.ids.get("subdirections", 0)} 次')
    expect(len(articles) == 9, f'article.subdir 有 {len(articles)} 个')
    expect(len(links) == 9, f'索引链接有 {len(links)} 个')

    expected_ids = [f'sub-{page_no}-{i}' for i in range(1, 10)]
    for i, article in enumerate(articles):
        if article['id'] != expected_ids[i]:
            problems.append(f'第 {i + 1} 个 article id={article["id"]}，期望 {expected_ids[i]}')
        for key, label in (('scope', 'subdir-scope'),
                           ('sources', 'subdir-sources'), ('ul', 'ul.sources')):
            if not article[key]:
                problems.append(f'{article["id"]} 缺 {label}')
        if not article['h4']:
            problems.append(f'{article["id"]} 缺 h4 来源标题')

    dangling = [link['href'] for link in links
                if not link['href'] or not link['href'].startswith('#')
                or link['href'][1:] not in parser.ids]
    expect(not dangling, f'断链 {dangling}')

    for i, (link, article) in enumerate(zip(links, articles)):
        expected_href = f'#{expected_ids[i]}'
        expected_text = f'{page_no}.{i + 1} {article["h3"]}'
        if link['href'] != expected_href:
            problems.append(f'第 {i + 1} 个索引 href={link["href"]}，期望 {expected_href}')
        if link['text'].strip() != expected_text:
            problems.append(f'第 {i + 1} 个索引文字「{link["text"].strip()}」≠「{expected_text}」')

    todo_count = raw.count('TODO')

    missing_sections = [sid for sid in ORIGINAL_SECTIONS if parser.ids.get(sid, 0) != 1]
    expect(not missing_sections, f'原有 section 缺失或重复 {missing_sections}')

    return {
        'page': page,
        'section': parser.ids.get('subdirections', 0),
        'articles': len(articles),
        'links': len(links),
        'dangling': len(dangling),
        'todo': todo_count,
        'sections': f'{len(ORIGINAL_SECTIONS) - len(missing_sections)}/{len(ORIGINAL_SECTIONS)}',
        'problems': problems,
    }


def main() -> int:
    rows = [check_page(page, page_no) for page, page_no in PAGES]
    header = ('页面', 'subdirections', 'article.subdir', 'nav 链接', '断链', '页面待办',
              '专题 section', '结论')
    table = [header] + [
        (row['page'], str(row['section']), str(row['articles']), str(row['links']),
         str(row['dangling']), str(row['todo']), row['sections'],
         'PASS' if not row['problems'] else f'FAIL({len(row["problems"])})')
        for row in rows
    ]
    widths = [max(len(line[i]) for line in table) for i in range(len(header))]
    for index, line in enumerate(table):
        print(' | '.join(cell.ljust(widths[i]) for i, cell in enumerate(line)))
        if index == 0:
            print('-+-'.join('-' * width for width in widths))

    failures = [row for row in rows if row['problems']]
    for row in failures:
        print(f'\n{row["page"]}:')
        for problem in row['problems']:
            print(f'  - {problem}')
    print(f'\n{len(rows) - len(failures)}/{len(rows)} 页通过')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
