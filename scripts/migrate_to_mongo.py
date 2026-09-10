#!/usr/bin/env python3
"""Migrate legacy SQLite/JSON records to MongoDB and stage Milvus indexing."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.migration.cli import add_source_arguments, config_from_args, render_report
from backend.app.migration.service import run_migration


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read legacy storage without mutation and idempotently upsert MongoDB"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Parse and validate with zero writes")
    mode.add_argument("--execute", action="store_true", help="Write MongoDB and index outbox")
    parser.add_argument("--batch-size", type=int, default=200, help="Bulk upsert batch size")
    add_source_arguments(parser)
    return parser.parse_args()


async def main() -> int:
    args = parse_args()
    report = await run_migration(
        config_from_args(args), dry_run=args.dry_run, batch_size=args.batch_size
    )
    render_report(report, json_output=args.json_output, report_file=args.report_file)
    return 0 if report.ok else 2


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
