"""Compatibility entry point for course rendering.

The canonical build is ``python build_site.py``. This wrapper keeps the old
script name working for existing notes and tests while rendering from
``content/courses.json`` and ``templates/`` rather than scraping generated HTML.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from lesson_render import DIRECTIONS, ROOT, SOURCES, build_all, source_catalog


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    result = build_all(source_root=ROOT, out_root=args.out,
                       template_root=ROOT / "templates")
    print(f"Built {result['lessons']} lessons from five taxonomy manuscripts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
