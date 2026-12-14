"""Build the topic navigator from the lesson catalog and glossary."""

from __future__ import annotations

from html import escape

from course_catalog import courses_for


def map_anchor(topic: str) -> str:
    return "map-" + topic.replace(".", "-")


def term_links(intro: dict, terms: dict) -> str:
    links = []
    for key in intro["terms"]:
        if key not in terms:
            raise ValueError(f'{intro["title"]} 的关联词条不存在: {key}')
        links.append(f'<a href="glossary.html#{key}">{escape(terms[key]["name"])}</a>')
    return '<div class="map-terms">' + "".join(links) + "</div>"


def render_map(catalog: dict, starters: dict, terms: dict, basics: list[dict]) -> str:
    courses = {c["id"]: c for c in catalog["courses"]}
    groups = [("basics", "基础概念", basics)]
    for direction in catalog["directions"]:
        items = []
        for course in courses_for(catalog, direction["number"]):
            intro = starters.get(course["id"])
            if intro:
                items.append(dict(intro, id=course["id"], href=course["page"]))
        if items:
            groups.append((direction["slug"], direction["name"], items))

    branches, lists, previews = [], [], []
    for group, name, items in groups:
        start = map_anchor(items[0]["id"])
        branches.append(
            f'<a href="#{start}" data-branch="{group}">'
            f'<svg aria-hidden="true" viewBox="0 0 24 24"><use href="#icon-{group}"/></svg>'
            f'{escape(name)}<span>›</span></a>'
        )
        choices = []
        for i, item in enumerate(items):
            anchor = map_anchor(item["id"])
            title = escape(item["title"])
            course = courses.get(item["id"])
            number = course["id"] if course else f"{i+1:02d}"
            label = escape(course["title"]) if course else title
            choices.append(f'<a href="#{anchor}" data-topic><small>{number}</small>{label}</a>')
            related = item["related"]
            if related not in courses:
                raise ValueError(f'{item["id"]} 的延伸阅读不存在: {related}')
            following = items[i+1] if i+1 < len(items) else None
            next_link = (
                f'<a href="#{map_anchor(following["id"])}" data-map-next>'
                f'<span>接着看</span>{escape(following["title"])} →</a>' if following else
                '<a href="direction-courses.html"><span>继续浏览</span>查看全部专题 →</a>'
            )
            previews.append(
                f'<article id="{anchor}" data-preview="{group}" tabindex="-1">'
                f'<div class="map-position">{escape(name)}　/　{i+1:02d} · {len(items):02d}</div>'
                f'<h2>{title}</h2><p>{escape(item["example"])}</p>'
                f'{term_links(item, terms)}'
                f'<a class="button primary map-read" href="{escape(item["href"], quote=True)}">'
                f'{"阅读专题" if course else "查看图解"}　↗</a>'
                f'<div class="map-related">{next_link}'
                f'<a href="#{map_anchor(related)}" data-map-related>'
                f'<span>{escape(courses[related]["direction_name"])}</span>{escape(item["connection"])} →</a>'
                f'</div></article>'
            )
        lists.append(
            f'<nav data-topic-list="{group}" aria-label="{escape(name)}主题">'
            f'<div class="map-label">{escape(name)}<span>{len(items)} 个主题</span></div>'
            f'{"".join(choices)}</nav>'
        )
    return (
        '<div class="knowledge-map" data-knowledge-map>'
        '<nav class="map-branches" aria-label="知识方向"><div class="map-label">按方向浏览</div>'
        f'{"".join(branches)}</nav>'
        f'<div class="map-lists">{"".join(lists)}</div>'
        f'<div class="map-previews" aria-live="polite">{"".join(previews)}</div></div>'
    )
