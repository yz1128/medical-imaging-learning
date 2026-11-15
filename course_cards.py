"""Load course-card details and render cards from the course catalog."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from course_catalog import courses_for

ROOT = Path(__file__).resolve().parent
CARDS_PATH = ROOT / "content" / "course-cards.json"
COURSE_IDS = {f"{direction}.{order}" for direction in range(1, 6) for order in range(1, 10)}
SOURCE_PATTERN = re.compile(r"([a-z0-9][a-z0-9-]*\.html)#ref-s([1-9]\d*)")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load_course_cards(root: Path = ROOT) -> dict[str, dict]:
    path = Path(root) / "content" / "course-cards.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取课程卡片 {path}: {exc}") from exc

    _require(isinstance(data, dict), "课程卡片必须是 JSON 对象")
    _require(data.get("schema_version") == 1, "课程卡片 schema_version 必须为 1")
    cards = data.get("cards")
    _require(isinstance(cards, dict), "课程卡片必须包含 cards 对象")
    _require(set(cards) == COURSE_IDS,
             f"课程卡片必须恰好覆盖 45 个课程 ID，当前为 {len(cards)} 个")

    for course_id, card in cards.items():
        _require(isinstance(card, dict) and set(card) == {"pitfall", "reproduction", "sources"},
                 f"{course_id} 的卡片字段不完整")
        for key in ("pitfall", "reproduction"):
            _require(isinstance(card[key], str) and card[key].strip(),
                     f"{course_id} 的 {key} 不能为空")
        sources = card["sources"]
        _require(isinstance(sources, list) and sources,
                 f"{course_id} 的 sources 必须是非空列表")
        for source in sources:
            _require(isinstance(source, dict) and set(source) == {"label", "href"},
                     f"{course_id} 的来源字段不完整")
            label, href = source["label"], source["href"]
            _require(isinstance(label, str) and re.fullmatch(r"\[S[1-9]\d*\]", label),
                     f"{course_id} 的来源 label 非法: {label!r}")
            match = SOURCE_PATTERN.fullmatch(href) if isinstance(href, str) else None
            _require(match is not None, f"{course_id} 的来源 href 非法: {href!r}")
            _require(label == f"[S{match.group(2)}]",
                     f"{course_id} 的 label 与 href 来源编号不一致: {label!r} {href!r}")
    return cards


def render_course_cards(catalog: dict, cards: dict[str, dict],
                        direction_number: int) -> str:
    courses = courses_for(catalog, direction_number)
    _require(len(courses) == 9, f"方向 {direction_number} 必须包含九门课程")
    rendered = []
    for course in courses:
        course_id = course["id"]
        _require(course_id in cards, f"缺少课程卡片: {course_id}")
        card = cards[course_id]
        anchor = f"sub-{course_id.replace('.', '-')}"
        summary = course["summary"]
        source_html = "、".join(
            f'<a href="{html.escape(source["href"], quote=True)}">'
            f'{html.escape(source["label"], quote=False)}</a>'
            for source in card["sources"]
        )
        rendered.append("\n".join((
            f'<article class="subdir" id="{anchor}">',
            f'<span class="number">{course_id} · SUB-DIRECTION</span>',
            f'<h3>{html.escape(course["title"], quote=False)}</h3>',
            f'<p class="subdir-scope">范围提示：{html.escape(course["scope"], quote=False)}</p>',
            f'<p><strong>一句话定位</strong>：{html.escape(summary["position"], quote=False)}</p>',
            f'<p><strong>必报指标</strong>：{html.escape(summary["metrics"], quote=False)}</p>',
            f'<p><strong>典型实现</strong>：{html.escape(summary["implementation"], quote=False)}</p>',
            f'<p><strong>特有坑</strong>：{html.escape(card["pitfall"], quote=False)}</p>',
            f'<p><strong>最小复现</strong>：{html.escape(card["reproduction"], quote=False)}</p>',
            '<div class="subdir-sources">',
            '<h4>参考来源</h4>',
            f'<ul class="sources"><li>{source_html}</li></ul>',
            '</div>',
            f'<p class="lesson-start"><a href="{html.escape(course["page"], quote=True)}">'
            f'完整学习 {course_id} →</a></p>',
            '</article>',
        )))
    return "\n".join(rendered)
