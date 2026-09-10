"""Migration orchestration with dry-run and idempotent batched upserts."""
from __future__ import annotations

from .checks import document_consistency_errors
from .config import MigrationConfig
from .legacy_reader import read_legacy_sources
from .models import CollectionReport, MigrationReport
from .storage import TargetStores
from .transformers import TRANSFORM_VERSION, transform_records


async def run_migration(
    config: MigrationConfig,
    *,
    dry_run: bool,
    batch_size: int,
) -> MigrationReport:
    if batch_size < 1:
        return MigrationReport(
            dry_run=dry_run,
            transform_version=TRANSFORM_VERSION,
            batch_size=batch_size,
            fatal_errors=["batch_size must be at least 1"],
        )
    report = MigrationReport(
        dry_run=dry_run,
        transform_version=TRANSFORM_VERSION,
        batch_size=batch_size,
    )
    try:
        records, source_counts, reader_warnings = await read_legacy_sources(
            config.sqlite_path, list(config.json_paths)
        )
    except ValueError as exc:
        report.fatal_errors.append(str(exc))
        return report
    report.source_counts = source_counts
    report.warnings.extend(reader_warnings)
    transformed = transform_records(records)
    report.warnings.extend(transformed.warnings)
    report.fatal_errors.extend(transformed.fatal_errors)
    report.fatal_errors.extend(document_consistency_errors(transformed.documents))
    for collection, documents in transformed.documents.items():
        report.collections[collection] = CollectionReport(
            discovered=source_counts.get(collection, len(documents)),
            parsed=len(documents),
        )
    if report.fatal_errors:
        return report
    recipes = transformed.documents.get("recipes", [])
    if dry_run:
        report.milvus_counts = {
            "indexed": "not_checked_in_dry_run",
            "pending_planned": len(recipes),
        }
        if recipes:
            report.collections["recipes"].pending_index = len(recipes)
        return report

    stores: TargetStores | None = None
    try:
        stores = await TargetStores.open(config)
        await stores.mongo.ping()
        await stores.mongo.ensure_indexes(list(transformed.documents))
        for collection, documents in transformed.documents.items():
            report.collections[collection] = await stores.mongo.upsert_many(
                collection, documents, batch_size
            )
            report.mongo_counts[collection] = await stores.mongo.migration_count(collection)
        pending = await stores.index.stage_recipes(recipes, dry_run=False)
        if recipes:
            report.collections["recipes"].pending_index = pending
        indexed_ids, milvus_status = await stores.index.indexed_recipe_ids(
            [str(recipe["recipe_id"]) for recipe in recipes]
        )
        pending_ids = await stores.index.pending_recipe_ids()
        report.milvus_counts = {
            "expected": len(recipes),
            "indexed": len(indexed_ids),
            "pending": len(pending_ids),
            "status": milvus_status,
        }
        missing = {
            str(recipe["recipe_id"]) for recipe in recipes
        } - indexed_ids - pending_ids
        if missing:
            report.fatal_errors.append(
                f"Recipes missing from both Milvus and the index outbox: {sorted(missing)}"
            )
        elif milvus_status != "ok" and recipes:
            report.warnings.append(
                f"Milvus is {milvus_status}; recipe embeddings remain honestly pending in Mongo outbox"
            )
    except Exception as exc:
        report.fatal_errors.append(f"Target write failed: {type(exc).__name__}: {exc}")
    finally:
        if stores is not None:
            await stores.close()
    return report


async def migrate(dry_run: bool, batch_size: int) -> MigrationReport:
    """Migrate configured legacy sources; dry-run performs full parsing with zero writes."""
    return await run_migration(
        MigrationConfig.from_env(), dry_run=dry_run, batch_size=batch_size
    )
