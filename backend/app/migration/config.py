"""Environment-backed configuration dedicated to one-off migration commands."""
from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _path(value: str, root: Path) -> Path:
    candidate = Path(value).expanduser()
    return candidate if candidate.is_absolute() else (root / candidate).resolve()


@dataclass(frozen=True, slots=True)
class MigrationConfig:
    project_root: Path
    sqlite_path: Path
    json_paths: tuple[Path, ...]
    mongodb_uri: str
    mongodb_database: str
    mongo_connect_timeout_ms: int
    mongo_server_selection_timeout_ms: int
    milvus_uri: str
    milvus_token: str
    milvus_timeout_seconds: float
    milvus_recipe_collection: str
    collection_names: dict[str, str]

    @classmethod
    def from_env(cls) -> "MigrationConfig":
        root = _path(os.getenv("MIGRATION_PROJECT_ROOT", str(PROJECT_ROOT)), PROJECT_ROOT)
        sqlite_path = _path(
            os.getenv("LEGACY_SQLITE_PATH", os.getenv("SQLITE_PATH", "data/diet.db")), root
        )
        configured_json = os.getenv("LEGACY_JSON_PATHS", "")
        if configured_json:
            json_paths = tuple(
                _path(value.strip(), root)
                for value in configured_json.split(os.pathsep)
                if value.strip()
            )
        else:
            json_paths = tuple(sorted((root / "data").glob("*.json")))
        return cls(
            project_root=root,
            sqlite_path=sqlite_path,
            json_paths=json_paths,
            mongodb_uri=os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
            mongodb_database=os.getenv("MONGODB_DATABASE", "shanshi"),
            mongo_connect_timeout_ms=int(os.getenv("MONGODB_CONNECT_TIMEOUT_MS", "5000")),
            mongo_server_selection_timeout_ms=int(
                os.getenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "5000")
            ),
            milvus_uri=os.getenv("MILVUS_URI", "http://localhost:19530"),
            milvus_token=os.getenv("MILVUS_TOKEN", ""),
            milvus_timeout_seconds=float(os.getenv("MILVUS_CONNECT_TIMEOUT_SECONDS", "5")),
            milvus_recipe_collection=os.getenv(
                "MILVUS_RECIPE_COLLECTION", "recipe_embeddings"
            ),
            collection_names={
                "users": os.getenv("MONGODB_USERS_COLLECTION", "users"),
                "profiles": os.getenv("MONGODB_PROFILES_COLLECTION", "profiles"),
                "recipes": os.getenv("MONGODB_RECIPES_COLLECTION", "recipes"),
                "meal_plans": os.getenv("MONGODB_PLANS_COLLECTION", "meal_plans"),
                "conversations": os.getenv(
                    "MONGODB_CONVERSATIONS_COLLECTION", "conversations"
                ),
                "audit_logs": os.getenv("MONGODB_AUDIT_COLLECTION", "audit_logs"),
                "outbox": os.getenv("MONGODB_MIGRATION_OUTBOX_COLLECTION", "outbox_events"),
            },
        )

    def with_overrides(
        self,
        *,
        sqlite_path: str | None = None,
        json_paths: list[str] | None = None,
        mongodb_uri: str | None = None,
        mongodb_database: str | None = None,
        milvus_uri: str | None = None,
    ) -> "MigrationConfig":
        return replace(
            self,
            sqlite_path=_path(sqlite_path, self.project_root) if sqlite_path else self.sqlite_path,
            json_paths=(
                tuple(_path(value, self.project_root) for value in json_paths)
                if json_paths is not None
                else self.json_paths
            ),
            mongodb_uri=mongodb_uri or self.mongodb_uri,
            mongodb_database=mongodb_database or self.mongodb_database,
            milvus_uri=milvus_uri or self.milvus_uri,
        )
