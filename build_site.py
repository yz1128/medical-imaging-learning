"""Canonical build entry: validate content, render pages, then rebuild navigation and search."""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
import tempfile
from pathlib import Path

import build_navigation
import lesson_render
from course_catalog import load_catalog
from site_catalog import validate_page_registry

ROOT = Path(__file__).resolve().parent
COPY_SUFFIXES = (".html", ".js", ".css")
COPY_FILES = ("glossary-graph.json",)


def _copy_hand_site(source_root: Path, out_root: Path) -> None:
    """Copy hand-maintained assets so the generated site can be rendered into a temp tree."""
    if source_root == out_root:
        return
    out_root.mkdir(parents=True, exist_ok=True)
    for path in sorted(source_root.iterdir()):
        if path.is_file() and path.suffix in COPY_SUFFIXES:
            shutil.copy2(path, out_root / path.name)
        elif path.is_file() and path.name in COPY_FILES:
            shutil.copy2(path, out_root / path.name)
    assets = source_root / "assets"
    if assets.is_dir():
        destination = out_root / "assets"
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(assets, destination)


def generated_manifest(catalog: dict) -> list[str]:
    names = [course["page"] for course in catalog["courses"]]
    for direction in catalog["directions"]:
        names.extend((direction["foundation_page"], direction["appendix_page"]))
        names.extend((direction["overview_page"], direction["topics_page"]))
    names.extend(("direction-courses.html", "search-index.js", "glossary-data.js", "glossary.html"))
    return names


def build(source_root: Path = ROOT, out_root: Path = ROOT) -> dict[str, int]:
    source_root = Path(source_root).resolve()
    out_root = Path(out_root).resolve()
    catalog = load_catalog(source_root / "content" / "courses.json", root=source_root)
    validate_page_registry(catalog, generated_manifest(catalog), source_root)
    _copy_hand_site(source_root, out_root)
    result = lesson_render.build_all(source_root=source_root, out_root=out_root,
                                     template_root=source_root / "templates")
    navigation = build_navigation.build_all(out_root)
    result.update(navigation)
    return result


def check(source_root: Path = ROOT) -> int:
    catalog = load_catalog(source_root / "content" / "courses.json", root=source_root)
    with tempfile.TemporaryDirectory(prefix="study-build-") as temp:
        out_root = Path(temp)
        build(source_root, out_root)
        missing, changed = [], []
        for name in generated_manifest(catalog):
            expected = source_root / name
            actual = out_root / name
            if not actual.is_file():
                missing.append(name)
            elif not expected.is_file():
                changed.append(name)
            elif not filecmp.cmp(expected, actual, shallow=False):
                changed.append(name)
        if missing or changed:
            for name in missing:
                print(f"missing: {name}")
            for name in changed:
                print(f"differs: {name}")
            print(f"check failed: {len(missing) + len(changed)} generated file(s)")
            return 1
        print(f"check passed: {len(generated_manifest(catalog))} generated files match")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT,
                        help="write the generated site to this directory (default: repository root)")
    parser.add_argument("--check", action="store_true",
                        help="build in a temporary directory and compare with the repository")
    args = parser.parse_args(argv)
    if args.check:
        return check(ROOT)
    result = build(ROOT, args.out)
    print(f"Built {result['courses']} lessons, {result['chapters']} chapter pages, "
          f"{result['course_map']} course map, {result['indexed']} search destinations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
