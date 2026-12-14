"""Canonical build entry: validate content, render pages, then rebuild navigation and search."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import build_navigation
import lesson_render
from site_shell import render_nav
from course_catalog import load_catalog
from site_catalog import validate_page_registry

ROOT = Path(__file__).resolve().parent
SOURCE_DIRS = ("content", "docs", "templates")
PAGES_DIR = Path("pages")
STATIC_DIR = Path("static")
DIST_DIR = Path("dist")


def _copy_site_sources(source_root: Path, out_root: Path) -> None:
    """Copy maintained pages and browser assets into an isolated build tree."""
    if source_root == out_root:
        raise ValueError("source_root and out_root must be different directories")
    pages_root = source_root / PAGES_DIR
    static_root = source_root / STATIC_DIR
    if not pages_root.is_dir():
        raise ValueError(f"manual page source directory is missing: {pages_root}")
    if not static_root.is_dir():
        raise ValueError(f"static source directory is missing: {static_root}")
    out_root.mkdir(parents=True, exist_ok=True)
    for path in sorted(pages_root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(pages_root)
        destination = out_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(render_nav(path.read_text("utf-8"), path.name), encoding="utf-8")
    shutil.copytree(static_root, out_root, dirs_exist_ok=True)


def build_learning_script(source_root: Path, out_root: Path) -> None:
    modules = ("client", "progress", "selection", "articles", "main")
    folder = source_root / "templates" / "learning"
    code = "\n".join((folder / f"{name}.js").read_text("utf-8") for name in modules)
    (out_root / "learning.js").write_text("(() => {\n" + code + "})();\n", encoding="utf-8")


def generated_manifest(catalog: dict) -> list[str]:
    names = [course["page"] for course in catalog["courses"]]
    for direction in catalog["directions"]:
        names.extend((direction["foundation_page"], direction["appendix_page"]))
        names.extend((direction["overview_page"], direction["topics_page"]))
    names.extend(("direction-courses.html", "search-index.js", "glossary-data.js", "glossary.html", "glossary-graph.json", "learning.js"))
    return names


def _render_site(source_root: Path, out_root: Path) -> dict[str, int]:
    missing_sources = [
        name for name in SOURCE_DIRS if not (source_root / name).is_dir()
    ]
    if missing_sources:
        raise ValueError(
            "maintained source directories are missing: " + ", ".join(missing_sources)
        )
    catalog = load_catalog(source_root / "content" / "courses.json", root=source_root)
    validate_page_registry(catalog, generated_manifest(catalog), source_root)
    _copy_site_sources(source_root, out_root)
    build_learning_script(source_root, out_root)
    result = lesson_render.build_all(
        source_root=source_root,
        out_root=out_root,
        template_root=source_root / "templates",
    )
    terms, aliases = build_navigation.build_glossary(source_root, out_root)
    result["glossary_terms"] = len(terms)
    result["indexed"] = build_navigation.build_search_index(out_root, terms, aliases)
    return result


def _replace_output(staged: Path, out_root: Path) -> None:
    """Replace a completed build while restoring the old tree if the swap fails."""
    out_root.parent.mkdir(parents=True, exist_ok=True)
    backup: Path | None = None
    if out_root.exists():
        backup = Path(tempfile.mkdtemp(prefix=f".{out_root.name}-previous-", dir=out_root.parent))
        backup.rmdir()
        out_root.replace(backup)
    try:
        staged.replace(out_root)
    except Exception:
        if backup is not None and backup.exists() and not out_root.exists():
            backup.replace(out_root)
        raise
    if backup is not None and backup.exists():
        shutil.rmtree(backup, ignore_errors=True)


def build(source_root: Path = ROOT, out_root: Path = ROOT / DIST_DIR) -> dict[str, int]:
    source_root = Path(source_root).resolve()
    out_root = Path(out_root).resolve()
    if source_root.is_relative_to(out_root):
        raise ValueError("output must not contain the project")
    if out_root != source_root / DIST_DIR:
        for name in (*SOURCE_DIRS, PAGES_DIR, STATIC_DIR, "data", ".git", ".venv"):
            if out_root.is_relative_to(source_root / name):
                raise ValueError("output must be outside maintained directories")
        if out_root.exists() and (not out_root.is_dir() or any(out_root.iterdir())):
            raise ValueError("custom output must be a new or empty directory")
    out_root.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=f".{out_root.name}-build-", dir=out_root.parent))
    try:
        result = _render_site(source_root, staged)
        _replace_output(staged, out_root)
        return result
    finally:
        if staged.exists():
            shutil.rmtree(staged)


def _relative_files(root: Path) -> set[Path]:
    if not root.is_dir():
        return set()
    return {path.relative_to(root) for path in root.rglob("*") if path.is_file()}


def check(source_root: Path = ROOT) -> int:
    source_root = Path(source_root).resolve()
    catalog = load_catalog(source_root / "content" / "courses.json", root=source_root)
    dist_root = source_root / DIST_DIR
    with tempfile.TemporaryDirectory(prefix="study-check-parent-") as temp:
        rebuilt = Path(temp) / "dist"
        build(source_root, rebuilt)
        expected = _relative_files(rebuilt)
        actual = _relative_files(dist_root)
        missing = sorted(expected - actual)
        changed = sorted(
            path
            for path in expected & actual
            if (rebuilt / path).read_bytes() != (dist_root / path).read_bytes()
        )
        stale = sorted(actual - expected)
    problems = (
        [("missing", path) for path in missing]
        + [("differs", path) for path in changed]
        + [("stale", path) for path in stale]
    )
    if problems:
        for kind, path in problems:
            print(f"{kind}: {path.as_posix()}")
        print(f"check failed: {len(problems)} file(s)")
        return 1
    print(f"check passed: {len(generated_manifest(catalog))} generated files match")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / DIST_DIR,
                        help="write to a new or empty directory (default: replace dist)")
    parser.add_argument("--check", action="store_true",
                        help="build in a temporary directory and compare with dist")
    args = parser.parse_args(argv)
    if args.check:
        return check(ROOT)
    result = build(ROOT, args.out)
    print(f"Built {result['courses']} lessons, {result['chapters']} chapter pages, "
          f"{result['course_map']} course map, {result['indexed']} search destinations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
