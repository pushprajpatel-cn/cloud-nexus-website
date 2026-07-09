# backend/models.py

"""Pydantic models for FastAPI backend endpoints."""

from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class IngestResponse(BaseModel):
    message: str
    added_records: int
    added_chunks: int
    overwritten_records: int
    overwritten_chunks: int


class IngestAcceptedResponse(BaseModel):
    message: str
    status: str = "processing"
    files_queued: int


class StatsResponse(BaseModel):
    employee_records: int
    pdf_records: int
    total_records: int
    file_count: int
    ingested_files: List[str]


class ChatRequest(BaseModel):
    query: str


class RetrievedDoc(BaseModel):
    source_type: str
    source_file: str
    content: str
    metadata: Dict[str, Any]


class ChatResponse(BaseModel):
    response: str
    query_type: str
    retrieved_docs: List[RetrievedDoc]
    sources: str = ""
    source_labels: List[str] = []
    follow_up: Optional[str] = None
