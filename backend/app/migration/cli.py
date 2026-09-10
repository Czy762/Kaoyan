"""Shared command-line parsing and report rendering."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from .config import MigrationConfig


def add_source_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--sqlite-path", help="Legacy SQLite path opened read-only")
    parser.add_argument(
        "--json-path",
        action="append",
        dest="json_paths",
        help="UTF-8 legacy JSON path; repeat for multiple files",
    )
    parser.add_argument("--mongodb-uri", help="PyMongo connection URI")
    parser.add_argument("--mongodb-database", help="MongoDB database name")
    parser.add_argument("--milvus-uri", help="Milvus connection URI")
    parser.add_argument("--json", action="store_true", dest="json_output", help="Print JSON")
    parser.add_argument("--report-file", help="Also write the JSON report to this file")


def config_from_args(args: argparse.Namespace) -> MigrationConfig:
    return MigrationConfig.from_env().with_overrides(
        sqlite_path=args.sqlite_path,
        json_paths=args.json_paths,
        mongodb_uri=args.mongodb_uri,
        mongodb_database=args.mongodb_database,
        milvus_uri=args.milvus_uri,
    )


def _data(report: Any) -> dict[str, Any]:
    if hasattr(report, "to_dict"):
        return report.to_dict()
    if is_dataclass(report):
        return asdict(report)
    raise TypeError("Report is not serializable")


def render_report(report: Any, *, json_output: bool, report_file: str | None) -> None:
    data = _data(report)
    encoded = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    if report_file:
        target = Path(report_file).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(encoded + "\n", encoding="utf-8")
    if json_output:
        print(encoded)
        return
    print(f"status: {'OK' if data.get('ok') else 'FAILED'}")
    if "dry_run" in data:
        print(f"dry_run: {data['dry_run']}")
    print(f"transform_version: {data.get('transform_version')}")
    for title in ("source_counts", "mongo_counts", "milvus_counts", "collections", "checks"):
        if data.get(title):
            print(f"{title}:")
            for key, value in data[title].items():
                print(f"  {key}: {value}")
    for warning in data.get("warnings", []):
        print(f"WARNING: {warning}")
    for error in data.get("fatal_errors", []):
        print(f"FATAL: {error}")
