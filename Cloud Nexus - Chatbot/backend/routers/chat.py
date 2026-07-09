# backend/routers/chat.py

"""Chat endpoint for FastAPI backend.

Accepts a user query, runs the LangGraph workflow, and returns the assistant response
along with routing metadata and retrieved documents.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import List

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agents.pipeline import (
    prepare_state_for_streaming,
    run_chat_pipeline,
    stream_prepared_response,
)
from agents.response_generator import format_source_labels, postprocess_response
from backend.models import ChatResponse, RetrievedDoc
from utils.cache import lookup_cache, store_cache

router = APIRouter()
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    query: str


def _state_to_chat_response(response_state: dict) -> ChatResponse:
    final_response = response_state.get("final_response", "I could not generate a response.")
    query_type = response_state.get("query_type", "general")
    retrieved_docs = response_state.get("retrieved_docs", [])
    follow_up = response_state.get("follow_up")
    source_labels = response_state.get("source_labels")

    if source_labels is None:
        source_labels = format_source_labels(retrieved_docs)

    docs_out: List[RetrievedDoc] = []
    for doc in retrieved_docs:
        meta = doc.metadata if hasattr(doc, "metadata") else {}
        docs_out.append(
            RetrievedDoc(
                source_type=meta.get("source_type", ""),
                source_file=meta.get("source_file", ""),
                content=doc.page_content,
                metadata=meta,
            )
        )

    sources_str = " · ".join(source_labels) if source_labels else ""
    return ChatResponse(
        response=final_response,
        query_type=query_type,
        retrieved_docs=docs_out,
        sources=sources_str,
        source_labels=source_labels,
        follow_up=follow_up,
    )


def _cache_payload(response: ChatResponse) -> dict:
    return {
        "response": response.response,
        "query_type": response.query_type,
        "retrieved_docs": [doc.model_dump() for doc in response.retrieved_docs],
        "sources": response.sources,
        "source_labels": response.source_labels,
        "follow_up": response.follow_up,
    }


def _response_from_cache(payload: dict) -> ChatResponse:
    return ChatResponse(
        response=payload["response"],
        query_type=payload.get("query_type", "general"),
        retrieved_docs=[RetrievedDoc(**doc) for doc in payload.get("retrieved_docs", [])],
        sources=payload.get("sources", ""),
        source_labels=payload.get("source_labels", []),
        follow_up=payload.get("follow_up"),
    )


@router.post("/chat", response_model=ChatResponse, summary="Chat with the AI assistant")
async def chat_endpoint(request: ChatRequest):
    try:
        cached, cache_kind = lookup_cache(request.query)
        if cached:
            logger.info("PERF cache_hit=%s query_preview=%r", cache_kind, request.query[:80])
            return _response_from_cache(cached)

        started = time.perf_counter()
        response_state, stage_times = await asyncio.to_thread(run_chat_pipeline, request.query)
        stage_times["cache_hit"] = 0.0
        stage_times["wall_clock"] = round((time.perf_counter() - started) * 1000, 1)
        logger.info("PERF %s", stage_times)

        response = _state_to_chat_response(response_state)
        store_cache(request.query, _cache_payload(response))
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def _stream_chat_events(query: str):
    """SSE generator: token events while generating, done event with metadata."""
    cached, cache_kind = lookup_cache(query)
    if cached:
        response = _response_from_cache(cached)
        yield f"data: {json.dumps({'type': 'token', 'content': response.response})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'query_type': response.query_type, 'response': response.response, 'source_labels': response.source_labels, 'follow_up': response.follow_up, 'cached': True, 'cache_kind': cache_kind})}\n\n"
        return

    started = time.perf_counter()
    state, stage_times = await asyncio.to_thread(prepare_state_for_streaming, query)

    response_start = time.perf_counter()
    for token in stream_prepared_response(state):
        yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
        await asyncio.sleep(0)

    stage_times["response"] = round((time.perf_counter() - response_start) * 1000, 1)
    stage_times["wall_clock"] = round((time.perf_counter() - started) * 1000, 1)
    logger.info("PERF %s", stage_times)

    response = _state_to_chat_response(state)
    store_cache(query, _cache_payload(response))
    yield f"data: {json.dumps({'type': 'done', 'query_type': response.query_type, 'response': response.response, 'source_labels': response.source_labels, 'follow_up': response.follow_up, 'cached': False})}\n\n"


@router.post("/chat/stream", summary="Stream chat response tokens (SSE)")
async def chat_stream_endpoint(request: ChatRequest):
    try:
        return StreamingResponse(
            _stream_chat_events(request.query),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
