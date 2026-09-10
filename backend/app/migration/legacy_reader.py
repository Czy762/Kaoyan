"""Discover and read legacy SQLite and JSON inputs without modifying them."""
from __future__ import annotations

import asyncio
import json
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

from .models import LegacyRecord


SQLITE_TABLES = {
    "users": "users",
    "profiles": "profiles",
    "meal_plans": "meal_plans",
    "sessions_log": "session_turns",
    "audit_logs": "audit_logs",
}


def _read_sqlite(path: Path) -> list[LegacyRecord]:
    if not path.is_file():
        return []
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    try:
        available = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        records: list[LegacyRecord] = []
        for table, collection in SQLITE_TABLES.items():
            if table not in available:
                continue
            # Table names come exclusively from the constant allow-list above.
            rows = connection.execute(f'SELECT * FROM "{table}"').fetchall()
            for ordinal, row in enumerate(rows):
                payload = dict(row)
                raw_id = payload.get("id")
                if table == "sessions_log":
                    raw_id = raw_id or f"{payload.get('user_id', 'unknown')}:{payload.get('session_key', 'unknown')}:{payload.get('turn', ordinal)}"
                records.append(
                    LegacyRecord(
                        collection=collection,
                        source_type="sqlite",
                        source_name=f"{path.name}:{table}",
                        source_id=str(raw_id if raw_id is not None else ordinal),
                        payload=payload,
                    )
                )
        return records
    finally:
        connection.close()


def _json_collection(path: Path) -> str | None:
    stem = path.stem.lower()
    if "recipe" in stem or "dish" in stem:
        return "recipes"
    if "profile" in stem:
        return "profiles"
    if "dialog" in stem or "conversation" in stem or "session" in stem:
        return "conversations"
    if "plan" in stem:
        return "meal_plans"
    if "user" in stem:
        return "users"
    return None


def _read_json(path: Path) -> tuple[list[LegacyRecord], list[str]]:
    warnings: list[str] = []
    collection = _json_collection(path)
    if collection is None:
        return [], [f"Skipped unrecognized JSON source: {path}"]
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    items: list[Any]
    if isinstance(value, list):
        items = value
    elif isinstance(value, dict):
        candidate = value.get(collection)
        items = candidate if isinstance(candidate, list) else [value]
    else:
        raise ValueError(f"JSON root must be an object or array: {path}")
    records: list[LegacyRecord] = []
    for ordinal, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"JSON record {ordinal} in {path} is not an object")
        raw_id = (
            item.get("recipe_id")
            or item.get("id")
            or item.get("session_id")
            or item.get("conversation_id")
            or ordinal
        )
        records.append(
            LegacyRecord(
                collection=collection,
                source_type="json",
                source_name=path.name,
                source_id=str(raw_id),
                payload=item,
            )
        )
    return records, warnings


async def read_legacy_sources(
    sqlite_path: Path,
    json_paths: list[Path],
) -> tuple[list[LegacyRecord], dict[str, int], list[str]]:
    """Read SQLite in URI read-only mode and JSON explicitly as UTF-8."""
    warnings: list[str] = []
    try:
        records = await asyncio.to_thread(_read_sqlite, sqlite_path)
    except (OSError, sqlite3.Error) as exc:
        raise ValueError(f"Cannot read SQLite source {sqlite_path}: {exc}") from exc

    for path in json_paths:
        if not path.is_file():
            warnings.append(f"JSON source does not exist: {path}")
            continue
        try:
            found, source_warnings = await asyncio.to_thread(_read_json, path)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"Cannot parse JSON source {path}: {exc}") from exc
        records.extend(found)
        warnings.extend(source_warnings)

    counts = Counter(record.collection for record in records)
    return records, dict(sorted(counts.items())), warnings
