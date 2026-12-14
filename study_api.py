"""Endpoints for learning records, course progress, AI drafts and volume browsing."""

from copy import deepcopy
import re
from threading import Lock
from weakref import WeakKeyDictionary

from ai_draft import config_view, generate, read_config, save_config
from study_store import UnknownCourse
from volume import load, meta, parse_slice, render, select, sources, voxel_spacing


NOT_FOUND = (404, {"error": "接口不存在"})
_volume_lock = Lock()
_metadata = WeakKeyDictionary()


def volume_response(state, path, params):
    if path == "/api/volume/cases":
        return 200, {"cases": [s.listing() for s in sources(state.data_dir, state.volume_dir)]}
    if path not in ("/api/volume/meta", "/api/volume/slice"):
        return NOT_FOUND
    case = params.get("case", [""])[0][:1000] or "phantom"
    source = select(case, state.data_dir, state.volume_dir)
    with _volume_lock:
        images, arrays, names = load(source)
        if path == "/api/volume/meta":
            image = images[0]
            if image not in _metadata:
                _metadata[image] = meta(source, images, arrays, names)
            return 200, deepcopy(_metadata[image])
    args = parse_slice(params, arrays[0].shape, source, names)
    return 200, render(arrays, names, *args, voxel_spacing(images[0]))


def ai_response(state, method, path, data):
    if path == "/api/ai-config":
        if method == "GET":
            return 200, config_view(read_config(state.ai_config))
        if method == "POST":
            return 200, save_config(state.ai_config, data)
    if method == "POST" and path == "/api/ai-draft":
        note_id = data.get("note_id")
        if type(note_id) is not int:
            raise ValueError("记录编号无效")
        note = state.store.get(note_id)
        if note["kind"] != "confused":
            raise ValueError("仅支持不懂记录起草词条")
        return 200, generate(read_config(state.ai_config), note)
    return NOT_FOUND


def notes_response(store, method, path, params, data):
    if path == "/api/notes":
        if method == "GET":
            fields = [params.get(k, [""])[0][:1000] for k in ("q", "kind", "status")]
            return 200, {"notes": store.list(*fields)}
        if method == "POST":
            note, duplicate = store.create(data)
            return (200 if duplicate else 201), {"note": note, "duplicate": duplicate}
    match = re.fullmatch(r"/api/notes/([0-9]+)(/publish)?", path)
    if not match:
        return NOT_FOUND
    note_id = int(match[1])
    if match[2]:
        if method == "POST":
            return 200, store.update(note_id, data, True)
        return NOT_FOUND
    if method == "GET":
        return 200, store.get(note_id)
    if method == "PATCH":
        return 200, store.update(note_id, data, False)
    if method == "DELETE":
        store.delete(note_id)
        return 200, {"deleted": note_id}
    return NOT_FOUND


def dispatch(state, method, path, params, data):
    store = state.store
    if path.startswith("/api/notes"):
        return notes_response(store, method, path, params, data)
    if path.startswith("/api/ai-"):
        return ai_response(state, method, path, data)
    if method == "GET":
        if path.startswith("/api/volume/"):
            return volume_response(state, path, params)
        if path == "/api/health":
            ok = store.health()
            return (200 if ok else 503), {"ok": ok, "storage": "SQLite", "version": 1}
        if path == "/api/published":
            return 200, {"articles": store.articles()}
        if path == "/api/export":
            return 200, store.snapshot()
        if path == "/api/progress":
            return 200, {"progress": store.progress()}
    if method == "POST" and path.startswith("/api/progress/"):
        key = path.removeprefix("/api/progress/")
        try:
            return 200, store.set_progress(key, data.get("status"))
        except UnknownCourse:
            return NOT_FOUND
    return NOT_FOUND
