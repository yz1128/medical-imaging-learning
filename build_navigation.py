"""Generate the glossary, its graph and the full-text search index."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from html import escape
from pathlib import Path

from bs4 import BeautifulSoup

from site_shell import build_nav
from site_templates import render


def build_glossary(source: Path, root: Path, term_topics: dict | None = None) -> tuple[dict, dict]:
    content = source / "content"
    data = json.loads((content / "glossary.json").read_text("utf-8"))
    aliases = data["aliases"]
    terms = {}
    sections = defaultdict(list)
    for item in data["terms"]:
        key = item["id"]
        name, definition = item["name"].strip(), item["definition"].strip()
        if not re.fullmatch(r"[a-z0-9-]+", key) or key in terms or not name or not definition:
            raise ValueError(f"invalid or duplicate glossary term: {key}")
        terms[key] = {"name": name, "definition": definition}
        link = ""
        if "source" in item:
            url, title = item["source"]["url"], item["source"]["title"]
            if not url.startswith("https://") or not title.strip():
                raise ValueError(f"invalid glossary reference: {key}")
            link = f' <a href="{escape(url)}" target="_blank" rel="noopener">{escape(title)}</a>'
        topics = (term_topics or {}).get(key, [])
        links = "".join(
            f'<a href="index.html#{anchor}">{escape(label)} →</a>' for anchor, label in topics
        )
        related = (f'<details class="term-topics"><summary>相关主题 · {len(topics)}</summary>'
                   f'{links}</details>' if topics else "")
        sections[item["section"]].append(
            f'<article class="term-card" id="{key}"><h3>{escape(name)}</h3>'
            f'<p>{escape(definition)}{link}</p>{related}</article>'
        )
    for alias, target in aliases.items():
        if not alias.strip() or target not in terms:
            raise ValueError(f"invalid glossary alias: {alias} -> {target}")

    html = render(source / "templates", "glossary.html", nav=build_nav("glossary.html"),
                  **{"terms_" + k: "\n".join(v) for k, v in sections.items()})
    ids = [card["id"] for card in BeautifulSoup(html, "html.parser").select(".term-card[id]")]
    if sorted(ids) != sorted(terms):
        raise ValueError("glossary template does not cover all terms exactly once")
    graph = json.loads((content / "glossary-graph.json").read_text("utf-8"))
    if sorted(n["id"] for n in graph["nodes"]) != sorted(terms):
        raise ValueError("glossary graph nodes do not match terms")
    for node in graph["nodes"]:
        key = node["id"]
        node.update(label=terms[key]["name"], anchor="glossary.html#" + key)
    for edge in graph["edges"]:
        if edge["source"] not in terms or edge["target"] not in terms:
            raise ValueError(f"unknown glossary graph endpoint: {edge}")
    (root / "glossary.html").write_text(html, encoding="utf-8")
    (root / "glossary-graph.json").write_text(
        json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "glossary-data.js").write_text(
        "window.GLOSSARY_TERMS = " + json.dumps(terms, ensure_ascii=False) + ";\n" +
        "window.GLOSSARY_ALIASES = " + json.dumps(aliases, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    return terms, aliases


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


def build_search_index(root: Path, terms: dict, aliases: dict) -> int:
    by_term = defaultdict(list)
    for name, key in aliases.items():
        by_term[key].append(name)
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
            for navigation in section.select("[data-knowledge-map], .term-topics"):
                navigation.decompose()
            heading = section.find("h2") or section.find("h1")
            if not heading:
                continue
            for tag in section.select("script, svg"):
                tag.decompose()
            for answer in section.select("[data-self-check], .question-answer, .quiz-feedback"):
                answer.decompose()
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
                    "aliases": by_term[target],
                })
    (root / "search-index.js").write_text(
        "window.SEARCH_INDEX = " + json.dumps(index, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    return len(index)
