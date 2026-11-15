"""One shared catalog of public root HTML pages.

The catalog is intentionally import-safe: it only inspects file names and never
writes files or reads learning data.  T2 can later replace the glob with an
explicit generated registry while keeping this API.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def page_names(root=ROOT):
    """Return the set of existing public HTML page names in the site root."""
    return frozenset(path.name for path in Path(root).glob('*.html') if path.is_file())


def is_page(value, pages=None):
    """Validate a page name or page#anchor value against the public catalog.

    Anchors are accepted but not checked for existence here; the optional
    anchor contract belongs to the page renderer.  Directory traversal, URLs,
    hidden files, empty values and non-strings are rejected.
    """
    if not isinstance(value, str):
        return False
    value = value.strip()
    if not value:
        return False
    page = value.split('#', 1)[0]
    if not page or page != Path(page).name or page in ('.', '..') or page.startswith('.'):
        return False
    if '/' in page or '\\' in page or ':' in page:
        return False
    if pages is None:
        pages = page_names()
    return page in pages
