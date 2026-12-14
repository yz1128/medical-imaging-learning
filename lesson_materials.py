"""Load and validate optional teaching, question, and evidence materials."""

from __future__ import annotations

import json
import re
from pathlib import Path

TEACHING_LAYERS = ("理解概念", "动手核对", "研究扩展")
QUESTION_KINDS = ("概念", "计算", "解释")
SUPPORT_LEVELS = ("原文已核", "题录已核", "教学构造", "项目约定", "待核", "冲突", "未找到")
MATERIAL_KEYS = ("teaching_source", "questions_source", "claims_source")
ORIGINAL_VERIFICATION_PATTERNS = (
    re.compile(r"页面原文抓取核对"),
    re.compile(r"源码逐行核对"),
    re.compile(r"全文\s*XML\s*逐条核对"),
    re.compile(r"原文\s*PDF\s*核对"),
    re.compile(r"页面已抓取核对"),
)
NEGATED_VERIFICATION_PATTERN = re.compile(
    r"(?:尚未|并未|没有|未|待)[^，。；;！？]{0,12}(?:核对|核验)|待核"
)
HREF_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*\.html(?:#section-[0-9]+(?:-[0-9]+)*)?$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _text(value: object, label: str) -> str:
    _require(isinstance(value, str) and bool(value.strip()), f"{label} 必须是非空字符串")
    return value.strip()


def _text_list(value: object, label: str, minimum: int = 1, maximum: int = 8) -> list[str]:
    _require(isinstance(value, list) and minimum <= len(value) <= maximum,
             f"{label} 必须是 {minimum}–{maximum} 项的列表")
    return [_text(item, f"{label}[{index}]") for index, item in enumerate(value)]


def _load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取教学材料 {path}: {exc}") from exc
    _require(isinstance(data, dict), f"{path} 必须是 JSON 对象")
    return data


def classify_source_status(status: str) -> str:
    """Derive a conservative evidence label from the manuscript's raw status text."""
    if not isinstance(status, str):
        return "待核"
    if "⚡" in status:
        return "冲突"
    if "❌" in status:
        return "未找到"
    if "教学构造" in status:
        return "教学构造"
    if "项目约定" in status:
        return "项目约定"
    if "✅" in status:
        # Match only the source-table phrases that record a completed original
        # check. This prevents metadata verification and a separate PDF fetch
        # from being combined into an original-text verification.
        verified = any(pattern.search(status) for pattern in ORIGINAL_VERIFICATION_PATTERNS)
        negated = NEGATED_VERIFICATION_PATTERN.search(status) is not None
        if verified and not negated:
            return "原文已核"
        return "题录已核"
    return "待核"


def _material_path(root: Path, course: dict, key: str) -> Path | None:
    value = course.get(key)
    if value is None:
        return None
    _require(isinstance(value, str) and bool(value.strip()), f"{course['id']} 的 {key} 必须是非空路径")
    path = root / value
    _require(path.is_file(), f"{course['id']} 的 {key} 不存在: {value}")
    return path


def validate_teaching(data: dict, course_id: str, headings: set[str] | None = None) -> dict:
    _require(data.get("schema_version") == 1, f"{course_id} teaching schema_version 必须为 1")
    _require(data.get("course_id") == course_id, f"{course_id} teaching course_id 不一致")
    starter = data.get("starter")
    _require(isinstance(starter, dict), f"{course_id} 缺少知识导航")
    for field in ("title", "example", "related", "connection"):
        _text(starter.get(field), f"{course_id} teaching.starter.{field}")
    _text_list(starter.get("terms"), f"{course_id} teaching.starter.terms")
    _text_list(data.get("objectives"), f"{course_id} teaching.objectives", 2, 5)

    prerequisites = data.get("prerequisites")
    _require(isinstance(prerequisites, list) and 1 <= len(prerequisites) <= 3,
             f"{course_id} teaching.prerequisites 必须是 1–3 项的列表")
    for index, item in enumerate(prerequisites):
        _require(isinstance(item, dict), f"{course_id} teaching.prerequisites[{index}] 必须是对象")
        _text(item.get("label"), f"{course_id} teaching.prerequisites[{index}].label")
        href = _text(item.get("href"), f"{course_id} teaching.prerequisites[{index}].href")
        _require(HREF_PATTERN.fullmatch(href) is not None,
                 f"{course_id} teaching.prerequisites[{index}].href 必须指向站内页面或小节: {href!r}")

    layers = data.get("layers")
    _require(isinstance(layers, list) and len(layers) == len(TEACHING_LAYERS),
             f"{course_id} teaching.layers 必须恰好有三层")
    for index, (layer, expected) in enumerate(zip(layers, TEACHING_LAYERS)):
        _require(isinstance(layer, dict), f"{course_id} teaching.layers[{index}] 必须是对象")
        _require(layer.get("label") == expected,
                 f"{course_id} teaching.layers[{index}].label 必须是 {expected}")
        _text(layer.get("description"), f"{course_id} teaching.layers[{index}].description")
        layer_headings = _text_list(layer.get("headings"),
                                    f"{course_id} teaching.layers[{index}].headings", 1, 3)
        if headings is not None:
            missing = [heading for heading in layer_headings if heading not in headings]
            _require(not missing, f"{course_id} teaching.layers[{index}] 未命中正文 h3: {missing}")
    return data


def validate_questions(data: dict, course_id: str) -> dict:
    _require(data.get("schema_version") == 1, f"{course_id} questions schema_version 必须为 1")
    _require(data.get("course_id") == course_id, f"{course_id} questions course_id 不一致")
    questions = data.get("questions")
    _require(isinstance(questions, list) and len(questions) == len(QUESTION_KINDS),
             f"{course_id} questions 必须恰好有三题")
    kinds = []
    ids = set()
    for index, question in enumerate(questions):
        _require(isinstance(question, dict), f"{course_id} questions[{index}] 必须是对象")
        question_id = _text(question.get("id"), f"{course_id} questions[{index}].id")
        _require(question_id not in ids, f"{course_id} 题目 ID 重复: {question_id}")
        ids.add(question_id)
        kind = question.get("kind")
        _require(kind in QUESTION_KINDS, f"{course_id} questions[{index}].kind 非法: {kind!r}")
        kinds.append(kind)
        _text(question.get("prompt"), f"{question_id}.prompt")
        _text(question.get("explanation"), f"{question_id}.explanation")
        _text_list(question.get("steps"), f"{question_id}.steps", 1, 8)
        _text_list(question.get("misconceptions"), f"{question_id}.misconceptions", 1, 6)
        _text_list(question.get("self_check"), f"{question_id}.self_check", 1, 6)
        if question.get("format") == "choice":
            options = question.get("options")
            _require(isinstance(options, list) and 3 <= len(options) <= 4,
                     f"{question_id}.options 必须是 3–4 项")
            for option_index, option in enumerate(options):
                _text(option, f"{question_id}.options[{option_index}]")
            answer = question.get("answer")
            _require(isinstance(answer, int) and 0 <= answer < len(options),
                     f"{question_id}.answer 必须是有效选项下标")
        else:
            _require(question.get("format") == "open", f"{question_id}.format 必须是 choice 或 open")
            _text(question.get("answer"), f"{question_id}.answer")
    _require(set(kinds) == set(QUESTION_KINDS), f"{course_id} 题目必须覆盖概念、计算、解释三类")
    return data


def load_claims(root: Path, course_ids: set[str] | None = None) -> dict:
    path = root / "docs" / "research-evidence" / "claims.json"
    data = _load_json(path)
    _require(data.get("schema_version") == 1, "claims schema_version 必须为 1")
    _require(isinstance(data.get("checked_at"), str) and DATE_PATTERN.fullmatch(data["checked_at"]),
             "claims.checked_at 必须是 YYYY-MM-DD")
    legend = data.get("legend")
    _require(isinstance(legend, dict), "claims.legend 必须是对象")
    for level in SUPPORT_LEVELS:
        _text(legend.get(level), f"claims.legend.{level}")
    courses = data.get("courses")
    _require(isinstance(courses, dict), "claims.courses 必须是对象")
    seen_ids = set()
    for course_id, claims in courses.items():
        _require(course_ids is None or course_id in course_ids,
                 f"claims 含未知课程: {course_id}")
        _require(isinstance(claims, list) and 1 <= len(claims) <= 12,
                 f"{course_id} claims 必须是 1–12 条的列表")
        for index, claim in enumerate(claims):
            _require(isinstance(claim, dict), f"{course_id} claims[{index}] 必须是对象")
            claim_id = _text(claim.get("id"), f"{course_id} claims[{index}].id")
            _require(claim_id not in seen_ids, f"claim ID 重复: {claim_id}")
            seen_ids.add(claim_id)
            _text(claim.get("claim"), f"{claim_id}.claim")
            support = claim.get("support")
            _require(support in SUPPORT_LEVELS, f"{claim_id}.support 非法: {support!r}")
            _text(claim.get("location"), f"{claim_id}.location")
            _text(claim.get("note"), f"{claim_id}.note")
            sources = claim.get("sources")
            _require(isinstance(sources, list), f"{claim_id}.sources 必须是列表")
            _require(all(isinstance(source, int) and source > 0 for source in sources),
                     f"{claim_id}.sources 必须是正整数编号")
            _require(len(sources) == len(set(sources)), f"{claim_id}.sources 不能重复")
            if support in ("原文已核", "题录已核"):
                _require(bool(sources), f"{claim_id} 标为{support}时必须列出至少一个来源")
    return data


def load_course_materials(course: dict, root: Path, headings: set[str] | None = None,
                          claims: dict | None = None) -> dict:
    teaching = questions = None
    teaching_path = _material_path(root, course, "teaching_source")
    if teaching_path:
        teaching = validate_teaching(_load_json(teaching_path), course["id"], headings)
    questions_path = _material_path(root, course, "questions_source")
    if questions_path:
        questions = validate_questions(_load_json(questions_path), course["id"])
    course_claims = None
    if course.get("claims_source"):
        _material_path(root, course, "claims_source")
        _require(claims is not None, f"{course['id']} 需要 claims 数据但未加载")
        course_claims = claims["courses"].get(course["id"])
        _require(course_claims, f"{course['id']} 在 claims 中没有条目")
    return {"teaching": teaching, "questions": questions, "claims": course_claims}
