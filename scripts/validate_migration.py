#!/usr/bin/env python3
"""Validate legacy sources against MongoDB and Milvus/outbox state."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.migration.cli import add_source_arguments, config_from_args, render_report
from backend.app.migration.validation import run_validation


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate counts, IDs, references, checksums, Chinese text and index coverage"
    )
    add_source_arguments(parser)
    return parser.parse_args()


async def main() -> int:
    args = parse_args()
    report = await run_validation(config_from_args(args))
    render_report(report, json_output=args.json_output, report_file=args.report_file)
    return 0 if report.ok else 3


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
