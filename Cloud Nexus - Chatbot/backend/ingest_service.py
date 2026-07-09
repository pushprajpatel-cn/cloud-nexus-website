"""Background ingestion worker — rebuilds indexes without blocking HTTP."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from data_loaders.json_loader import load_employee_json, load_knowledge_base_json
from data_loaders.pdf_loader import load_pdf_document
from utils.cache import invalidate_all
from vector_store.database import add_documents_to_store

logger = logging.getLogger(__name__)


@dataclass
class SavedUpload:
    path: str
    filename: str
    kind: str  # "json" | "pdf"


def process_uploads(uploads: list[SavedUpload]) -> dict:
    added_records = 0
    added_chunks = 0
    overwritten_records = 0
    overwritten_chunks = 0

    for upload in uploads:
        try:
            if upload.kind == "json":
                if Path(upload.filename).name == "knowledge_base.json":
                    docs = load_knowledge_base_json(upload.path)
                else:
                    docs = load_employee_json(upload.path)
                if docs:
                    del_cnt, add_cnt = add_documents_to_store(upload.path, docs)
                    overwritten_records += del_cnt
                    added_records += add_cnt
            else:
                docs = load_pdf_document(upload.path)
                if docs:
                    del_cnt, add_cnt = add_documents_to_store(upload.path, docs)
                    overwritten_chunks += del_cnt
                    added_chunks += add_cnt
        except Exception:
            logger.exception("Failed to ingest %s", upload.filename)
            raise

    invalidate_all()
    return {
        "added_records": added_records,
        "added_chunks": added_chunks,
        "overwritten_records": overwritten_records,
        "overwritten_chunks": overwritten_chunks,
    }
