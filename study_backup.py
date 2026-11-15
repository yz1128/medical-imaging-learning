"""Export, verify, and restore the local learning SQLite database.

Examples:
  .venv/Scripts/python.exe study_backup.py export --db data/learning.sqlite3 --out backup.json
  .venv/Scripts/python.exe study_backup.py verify --in backup.json
  .venv/Scripts/python.exe study_backup.py restore --db data/restored.sqlite3 --in backup.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from study_store import Store

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "data" / "learning.sqlite3"


def write_json(path: Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def read_json(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取备份 {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("备份必须是 JSON 对象")
    return data


def export(db: Path, out: Path) -> dict:
    store = Store(db)
    data = store.snapshot()
    write_json(out, data)
    return {"out": str(out), **store.validate_snapshot(data)}


def verify(path: Path) -> dict:
    data = read_json(path)
    return Store.validate_snapshot(data)


def restore(db: Path, path: Path, force: bool) -> dict:
    data = read_json(path)
    Store.restore_snapshot(data, db, overwrite=force)
    store = Store(db)
    result = store.validate_snapshot(store.snapshot())
    return {"db": str(db), **result}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    export_parser = sub.add_parser("export", help="导出一个 JSON 备份")
    export_parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    export_parser.add_argument("--out", type=Path, required=True)

    verify_parser = sub.add_parser("verify", help="只校验备份，不写入数据库")
    verify_parser.add_argument("--in", dest="source", type=Path, required=True)

    restore_parser = sub.add_parser("restore", help="恢复到新库或空库")
    restore_parser.add_argument("--db", type=Path, required=True)
    restore_parser.add_argument("--in", dest="source", type=Path, required=True)
    restore_parser.add_argument("--force", action="store_true",
                                help="允许覆盖已有非空目标库；事务失败会回滚")

    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            result = export(args.db, args.out)
        elif args.command == "verify":
            result = verify(args.source)
        else:
            result = restore(args.db, args.source, args.force)
    except (OSError, ValueError) as exc:
        print(f"失败: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
