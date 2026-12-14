"""Shared page shell fragments used by the builders and the service catalog."""

from __future__ import annotations

NAV_ITEMS = (
    ('index.html', '总览'),
    ('panorama.html', '科研全景'),
    ('direction-courses.html', '研究方向'),
    ('evolution.html', '算法演进'),
    ('roadmap.html', '学习路线'),
    ('viewer.html', '真实影像浏览'),
    ('glossary.html', '术语词典'),
    ('library.html', '学习库'),
)


def build_nav(page: str) -> str:
    links = ''.join(
        f'<a href="{url}"{(" aria-current=\"page\"" if url == page else "")}>{label}</a>'
        for url, label in NAV_ITEMS
    )
    return ('<nav class="nav shell" aria-label="主导航">'
            '<a class="brand" href="index.html"><span class="brand-mark">✳</span>医学影像学习地图</a>'
            f'<div class="nav-links">{links}</div></nav>')


def render_nav(text: str, page: str) -> str:
    if text.count("{{nav}}") != 1:
        raise ValueError(f"{page}: expected one navigation slot")
    return text.replace("{{nav}}", build_nav(page))


def build_header(page: str) -> str:
    return f'<header class="topbar">{build_nav(page)}</header>'


FOOTER = ('<footer class="footer"><div class="footer-inner shell">'
          '<span>医学影像学习地图 · 本地静态网页</span>'
          '<span><a href="panorama.html#directions">科研全景</a></span></div></footer>')

SCRIPTS = ('<script src="search-index.js"></script><script src="glossary-data.js"></script>'
           '<script src="app.js"></script><script src="learning.js"></script>')
