#!/usr/bin/env python3
"""Generate, after explicit confirmation, a legacy runtime environment override."""
from __future__ import annotations

import argparse
import os
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a legacy storage override only; never deletes MongoDB or Milvus data"
    )
    parser.add_argument("--confirm-legacy-rollback", action="store_true", required=True)
    parser.add_argument("--output", required=True, help="New override file; existing files are refused")
    parser.add_argument("--sqlite-path", required=True, help="Existing legacy SQLite artifact")
    parser.add_argument("--json-path", action="append", dest="json_paths", default=[])
    parser.add_argument("--faiss-index-path", help="Existing legacy FAISS artifact")
    return parser.parse_args()


def _line(key: str, value: Path | str) -> str:
    text = str(value).replace("\\", "/").replace("\n", "")
    return f"{key}={text}"


def main() -> int:
    args = parse_args()
    output = Path(args.output).expanduser().resolve()
    if output.exists():
        print(f"Refusing to overwrite existing file: {output}")
        return 4
    sqlite_path = Path(args.sqlite_path).expanduser().resolve()
    if not sqlite_path.is_file():
        print(f"Legacy SQLite file does not exist: {sqlite_path}")
        return 4
    json_paths = [Path(value).expanduser().resolve() for value in args.json_paths]
    missing_json = [path for path in json_paths if not path.is_file()]
    if missing_json:
        print(f"Legacy JSON file does not exist: {missing_json[0]}")
        return 4
    faiss_path = Path(args.faiss_index_path).expanduser().resolve() if args.faiss_index_path else None
    if faiss_path is not None and not faiss_path.exists():
        print(f"Legacy FAISS artifact does not exist: {faiss_path}")
        return 4
    lines = [
        "# Generated only after --confirm-legacy-rollback.",
        "# This file does not delete or modify MongoDB, Milvus, SQLite, JSON, or FAISS data.",
        "STORAGE_BACKEND=legacy",
        _line("SQLITE_PATH", sqlite_path),
        _line("LEGACY_SQLITE_PATH", sqlite_path),
        _line("LEGACY_JSON_PATHS", os.pathsep.join(str(path) for path in json_paths)),
    ]
    if faiss_path is not None:
        lines.append(_line("FAISS_INDEX_PATH", faiss_path))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Legacy override generated: {output}")
    print("MongoDB and Milvus data were left untouched.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
