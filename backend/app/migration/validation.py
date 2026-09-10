"""Source-to-Mongo-to-Milvus migration validation."""
from __future__ import annotations

from .checks import document_consistency_errors
from .config import MigrationConfig
from .legacy_reader import read_legacy_sources
from .models import ValidationReport
from .storage import TargetStores
from .transformers import TRANSFORM_VERSION, canonical_checksum, transform_records


def _has_chinese(value: str) -> bool:
    return any("\u3400" <= character <= "\u9fff" for character in value)


async def run_validation(config: MigrationConfig) -> ValidationReport:
    report = ValidationReport(transform_version=TRANSFORM_VERSION)
    try:
        records, source_counts, reader_warnings = await read_legacy_sources(
            config.sqlite_path, list(config.json_paths)
        )
        report.source_counts = source_counts
        report.warnings.extend(reader_warnings)
        expected = transform_records(records)
        report.warnings.extend(expected.warnings)
        report.fatal_errors.extend(expected.fatal_errors)
        expected_errors = document_consistency_errors(expected.documents)
        report.fatal_errors.extend(expected_errors)
        report.checks["source_unique_ids_and_references"] = not expected_errors
    except ValueError as exc:
        report.fatal_errors.append(str(exc))
        report.checks["source_parse"] = False
        return report

    stores: TargetStores | None = None
    try:
        stores = await TargetStores.open(config)
        await stores.mongo.ping()
        actual: dict[str, list[dict]] = {}
        for collection in expected.documents:
            actual[collection] = await stores.mongo.migration_documents(collection)
            report.mongo_counts[collection] = len(actual[collection])

        count_ok = True
        checksum_ok = True
        for collection, expected_documents in expected.documents.items():
            actual_by_key = {
                document.get("_migration", {}).get("key"): document
                for document in actual.get(collection, [])
            }
            if len(actual_by_key) != len(expected_documents):
                count_ok = False
                report.fatal_errors.append(
                    f"Count mismatch for {collection}: source={len(expected_documents)} mongo={len(actual_by_key)}"
                )
            for document in expected_documents:
                key = document["_migration"]["key"]
                actual_document = actual_by_key.get(key)
                if actual_document is None:
                    checksum_ok = False
                    report.fatal_errors.append(f"Missing Mongo document: {collection}/{key}")
                    continue
                expected_checksum = document["_migration"]["document_checksum"]
                actual_checksum = actual_document.get("_migration", {}).get("document_checksum")
                actual_payload = {
                    key: value
                    for key, value in actual_document.items()
                    if key not in {"_id", "_migration"}
                }
                recomputed_checksum = canonical_checksum(actual_payload)
                if (
                    expected_checksum != actual_checksum
                    or actual_checksum != recomputed_checksum
                ):
                    checksum_ok = False
                    report.fatal_errors.append(
                        f"Checksum mismatch: {collection}/{document.get('recipe_id', document.get('id'))}"
                    )
        report.checks["record_counts"] = count_ok
        report.checks["document_checksums"] = checksum_ok

        actual_errors = document_consistency_errors(actual)
        report.checks["mongo_unique_ids_owner_and_plan_references"] = not actual_errors
        report.fatal_errors.extend(actual_errors)

        source_chinese = [
            recipe.get("name", "")
            for recipe in expected.documents.get("recipes", [])
            if _has_chinese(str(recipe.get("name", "")))
        ]
        mongo_names = {str(recipe.get("name", "")) for recipe in actual.get("recipes", [])}
        chinese_ok = all(sample in mongo_names for sample in source_chinese[:10])
        report.checks["chinese_samples_preserved"] = chinese_ok
        if not chinese_ok:
            report.fatal_errors.append("One or more sampled Chinese recipe names changed")

        recipe_ids = [
            str(recipe["recipe_id"]) for recipe in expected.documents.get("recipes", [])
        ]
        indexed_ids, status = await stores.index.indexed_recipe_ids(recipe_ids)
        pending_ids = await stores.index.pending_recipe_ids()
        covered = indexed_ids | pending_ids
        missing = set(recipe_ids) - covered
        report.milvus_counts = {
            "mongo_recipes": len(recipe_ids),
            "indexed": len(indexed_ids),
            "pending": len(pending_ids & set(recipe_ids)),
            "status": status,
        }
        report.checks["mongo_milvus_or_pending_counts"] = not missing
        if missing:
            report.fatal_errors.append(
                f"Mongo/Milvus count mismatch: recipes without index or pending event={sorted(missing)}"
            )
        elif status != "ok" and recipe_ids:
            report.warnings.append(
                f"Milvus is {status}; validation accepted durable pending outbox records, not fake vectors"
            )
    except Exception as exc:
        report.fatal_errors.append(f"Validation target read failed: {type(exc).__name__}: {exc}")
    finally:
        if stores is not None:
            await stores.close()
    return report


async def validate_migration() -> ValidationReport:
    return await run_validation(MigrationConfig.from_env())
