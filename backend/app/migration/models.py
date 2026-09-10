"""Serializable reports and internal migration records."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class LegacyRecord:
    collection: str
    source_type: Literal["sqlite", "json", "synthetic"]
    source_name: str
    source_id: str
    payload: dict[str, Any]


@dataclass(slots=True)
class CollectionReport:
    discovered: int = 0
    parsed: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    pending_index: int = 0


@dataclass(slots=True)
class MigrationReport:
    dry_run: bool
    transform_version: str
    batch_size: int
    source_counts: dict[str, int] = field(default_factory=dict)
    collections: dict[str, CollectionReport] = field(default_factory=dict)
    mongo_counts: dict[str, int] = field(default_factory=dict)
    milvus_counts: dict[str, int | str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    fatal_errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.fatal_errors

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["ok"] = self.ok
        return result


@dataclass(slots=True)
class ValidationReport:
    transform_version: str
    source_counts: dict[str, int] = field(default_factory=dict)
    mongo_counts: dict[str, int] = field(default_factory=dict)
    milvus_counts: dict[str, int | str] = field(default_factory=dict)
    checks: dict[str, bool] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    fatal_errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.fatal_errors and all(self.checks.values())

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["ok"] = self.ok
        return result
