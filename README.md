# Medical Imaging Learning

A self-hosted study site for medical-image analysis: 45 courses across 5 research directions, built from structured Markdown sources, plus a localhost-only learning library that stores your notes and tracks progress.

The audience is a second-year medical-imaging student who has not studied deep learning. Every claim carries an explicit evidence level, so a reader can tell a verified literature result from a teaching example.

![Knowledge map of the study site](docs/screenshot-home.png)

## What is in the repo

| Part | Contents |
| --- | --- |
| `content/` + `docs/` | Structured sources: 45 course records, 73 glossary terms, 45 teaching paths, 45 question sets, and an evidence ledger with 193 claims |
| `pages/` + `static/` + `templates/` | Hand-maintained pages, browser assets, page templates — plain HTML/CSS/JS, no framework |
| `build_site.py` | Single build entry point: 45 lesson pages, 10 chapter pages, 5 direction topic pages, course map, search index, glossary graph (71 generated files) |
| `server.py` + `study_api.py` + `study_store.py` | Local server on the Python standard library (`http.server` + `sqlite3`) serving the built site and a JSON API for notes, progress, published articles and volume slices |
| `tests/` | 104 Python tests and 22 Node tests for the browser editor and learning client |

## Design decisions worth knowing

**One source, generated output.** Course metadata lives only in `content/courses.json`; prose lives only in `docs/taxonomy/*.md` and `docs/lesson-extras/`. The 71 generated files under `dist/` are never edited by hand — change the source, rebuild. `build_site.py --check` fails if the generated output has drifted from its sources.

**Evidence levels are derived, not asserted.** Each claim in `docs/research-evidence/claims.json` carries a level. The build rejects a teaching construct that has been re-labelled as literature-verified. Current distribution over 193 claims:

| Level | Count | Meaning |
| --- | --- | --- |
| 原文已核 | 7 | full text or official source checked, with location recorded |
| 题录已核 | 79 | bibliographic identity confirmed, conclusions not read line by line |
| 项目约定 | 51 | a convention this site fixes for consistency, not a literature result |
| 教学构造 | 44 | constructed arithmetic or demo, not a real cohort |
| 待核 | 9 | known to need checking, no sufficient evidence yet |
| 冲突 | 2 | sources disagree, unresolved |
| 未找到 | 1 | no citable source found |

So the site is a study aid, not a clinical reference. The level is computed from the source record, and a claim is never upgraded by editing prose alone.

**No framework, no build toolchain.** The front end is hand-written HTML/CSS/JS. The back end is `http.server` plus `sqlite3` from the standard library. The only runtime dependencies are the imaging and parsing libraries needed to build the site and read DICOM/NIfTI data.

**The learning database is treated as user data.** Tests point `STUDY_DB` at a temporary database and never touch `data/learning.sqlite3`. Backups go through `study_backup.py export|verify|restore`, which restores inside a single transaction and only into a new or empty database unless `--force` is given.

## Quick start

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # POSIX: .venv/bin/pip

.venv/Scripts/python.exe build_site.py             # generate dist/
.venv/Scripts/python.exe server.py                 # http://127.0.0.1:8766
```

`启动学习站.cmd` does the build-if-missing and start on Windows. The server binds loopback only.

## Tests

```bash
.venv/Scripts/python.exe -m unittest discover -p "test_*.py"
.venv/Scripts/python.exe build_site.py --check
cd tests/js && npm test
```

Current state: 104 Python tests pass (1 skipped), 22 Node tests pass, `check passed: 71 generated files match`.

Two volume tests need an external dataset at `STUDY_VOLUME_DIR` (default `E:/datasets/NSCLC-Radiomics/LUNG1-001/`) and skip when it is absent.

## Layout

```
content/     course metadata, glossary, teaching paths, question sets, topic-page text
docs/        taxonomy prose, lesson extras, research evidence ledger
pages/       hand-maintained HTML pages
templates/   page templates used by the build
static/      CSS/JS assets
build_site.py, lesson_render.py, lesson_materials.py, site_*.py, build_*.py
server.py, study_api.py, study_store.py, study_backup.py, volume.py
tests/       Python tests; tests/js holds the Node tests
dist/        generated site (git-ignored)
data/        local learning database (git-ignored)
```

## Language

Site content is written in Chinese for its intended readers. Code, identifiers and this README are in English.

## License

MIT for the code. Course prose and the evidence ledger are also MIT-licensed so they can be reused, but they are study material: nothing here is medical advice or a clinical reference.
