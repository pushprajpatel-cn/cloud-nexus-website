# backend/routers/ingest.py

"""Ingestion endpoint for FastAPI backend.

Accepts JSON and PDF files, processes them using existing loaders,
and updates the FAISS vector store. Returns 202 immediately and indexes in background.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from backend.ingest_service import SavedUpload, process_uploads
from backend.models import IngestAcceptedResponse, IngestResponse
from config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


def _safe_filename(name: str) -> str:
    base = Path(name).name
    safe = re.sub(r"[^\w.\-]", "_", base)
    if not safe or safe in (".", ".."):
        raise ValueError(f"Invalid filename: {name!r}")
    return safe


async def _save_upload(file: UploadFile) -> SavedUpload:
    safe_name = _safe_filename(file.filename or "upload")
    dest_path = settings.DATA_DIR / safe_name
    content = await file.read()
    dest_path.write_bytes(content)
    kind = "pdf" if safe_name.lower().endswith(".pdf") else "json"
    return SavedUpload(path=str(dest_path), filename=file.filename or safe_name, kind=kind)


def _run_ingest_background(uploads: list[SavedUpload]) -> None:
    try:
        summary = process_uploads(uploads)
        logger.info("Background ingest complete: %s", summary)
    except Exception:
        logger.exception("Background ingest failed.")


@router.post(
    "/ingest",
    response_model=IngestAcceptedResponse,
    status_code=202,
    summary="Ingest JSON and PDF files (async)",
)
async def ingest_files(
    background_tasks: BackgroundTasks,
    json_files: Optional[List[UploadFile]] = File(None),
    pdf_files: Optional[List[UploadFile]] = File(None),
):
    """Queue uploaded files for background indexing. Returns immediately."""
    uploads: list[SavedUpload] = []

    if json_files:
        for file in json_files:
            try:
                uploads.append(await _save_upload(file))
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Failed to save JSON {file.filename}: {exc}")

    if pdf_files:
        for file in pdf_files:
            try:
                uploads.append(await _save_upload(file))
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Failed to save PDF {file.filename}: {exc}")

    if not uploads:
        raise HTTPException(status_code=400, detail="No files provided.")

    background_tasks.add_task(_run_ingest_background, uploads)
    return IngestAcceptedResponse(
        message="Ingestion accepted. Indexing runs in the background.",
        files_queued=len(uploads),
    )


@router.post(
    "/ingest/sync",
    response_model=IngestResponse,
    summary="Ingest JSON and PDF files (blocking, for scripts)",
)
async def ingest_files_sync(
    json_files: Optional[List[UploadFile]] = File(None),
    pdf_files: Optional[List[UploadFile]] = File(None),
):
    """Blocking ingest for admin scripts that need a completion summary."""
    uploads: list[SavedUpload] = []

    if json_files:
        for file in json_files:
            uploads.append(await _save_upload(file))
    if pdf_files:
        for file in pdf_files:
            uploads.append(await _save_upload(file))

    if not uploads:
        raise HTTPException(status_code=400, detail="No files provided.")

    try:
        summary = process_uploads(uploads)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return IngestResponse(
        message="Ingestion completed successfully.",
        added_records=summary["added_records"],
        added_chunks=summary["added_chunks"],
        overwritten_records=summary["overwritten_records"],
        overwritten_chunks=summary["overwritten_chunks"],
    )
