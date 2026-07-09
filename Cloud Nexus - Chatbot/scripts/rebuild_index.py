#!/usr/bin/env python3
"""
Rebuild the FAISS vector store from all available employee and PDF sources.

This script clears any existing FAISS index and re-ingests:
- JSON employee sources
- PDF documents

It is intended for full re-indexing after data updates or when retrieval
results are incomplete.
"""
import logging
import sys
from pathlib import Path

from config.settings import BASE_DIR
from data_loaders.json_loader import load_employee_json, load_knowledge_base_json
from data_loaders.pdf_loader import load_pdf_document
from vector_store.database import (
    add_documents_to_store,
    get_collection_stats,
    reset_vector_store,
)

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

SOURCE_DIRS = [BASE_DIR, BASE_DIR / "data"]
SKIP_DIRS = {"__pycache__", ".venv", "faiss_db", ".git"}


def find_source_files() -> list[Path]:
    files = []
    for directory in SOURCE_DIRS:
        if not directory.exists():
            continue
        for path in directory.rglob("*"):
            if path.is_dir():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            suffix = path.suffix.lower()
            if suffix in {".json", ".pdf"}:
                files.append(path)
    return sorted(files)


def ingest_file(path: Path) -> tuple[int, int]:
    if path.suffix.lower() == ".json":
        # Use the dedicated Q&A loader for the knowledge base file so each
        # entry becomes a well-structured embedding rather than going through
        # the generic/team-directory loader.
        if path.name == "knowledge_base.json":
            documents = load_knowledge_base_json(str(path))
        else:
            documents = load_employee_json(str(path))
    elif path.suffix.lower() == ".pdf":
        documents = load_pdf_document(str(path))
    else:
        return 0, 0

    if not documents:
        logger.warning(f"Skipped {path.name}: no documents extracted")
        return 0, 0

    deleted, added = add_documents_to_store(str(path), documents)
    logger.info(
        f"Indexed {path.name}: +{added} docs (overwrote {deleted})"
    )
    return deleted, added


def main() -> int:
    logger.info("🔁 Resetting FAISS vector store and rebuilding all indexes...")
    reset_vector_store()

    source_files = find_source_files()
    if not source_files:
        logger.error("No JSON or PDF source files found to ingest.")
        return 1

    logger.info(f"Found {len(source_files)} source files to ingest.")

    total_deleted = 0
    total_added = 0
    for source_path in source_files:
        deleted, added = ingest_file(source_path)
        total_deleted += deleted
        total_added += added

    stats = get_collection_stats()
    logger.info("\n✅ Rebuild complete")
    logger.info(f"Total source files processed: {len(source_files)}")
    logger.info(f"Total documents indexed: {total_added}")
    logger.info(f"Employee records: {stats['employee_records']}")
    logger.info(f"PDF chunks: {stats['pdf_records']}")
    logger.info(f"Unique source files: {stats['file_count']}")
    if stats["ingested_files"]:
        for name in stats["ingested_files"]:
            logger.info(f"  - {name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
