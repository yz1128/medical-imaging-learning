"""Minimal template loader for generated study pages."""

from __future__ import annotations

import re
from pathlib import Path

PLACEHOLDER = re.compile(r"\{\{([a-z_]+)\}\}")


def render(template_root: Path, name: str, **values: object) -> str:
    text = (template_root / name).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    missing = PLACEHOLDER.findall(text)
    if missing:
        raise ValueError(f"templates/{name}: unresolved placeholders: {sorted(set(missing))}")
    return text
