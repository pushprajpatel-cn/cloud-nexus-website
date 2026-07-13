# backend/routers/chat.py
 
"""Chat endpoint for FastAPI backend.
 
Provides streaming and non-streaming chat endpoints using the fast chat engine.
"""
 
import logging
from typing import List
 
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
 
from agents.pipeline import prepare_state_for_streaming, run_chat_pipeline, stream_prepared_response
from backend.models import ChatRequest, ChatResponse, RetrievedDoc
 
router = APIRouter()
logger = logging.getLogger(__name__)
 
 
@router.post("/chat", response_model=ChatResponse, summary="Chat endpoint (non-streaming)")
async def chat(request: ChatRequest):
    """Process a chat query and return the complete response."""
    try:
        query = request.query.strip()
        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty")
 
        logger.info(f"Processing chat request: {query[:100]}")
       
        # Run the full pipeline synchronously
        state, timings = run_chat_pipeline(query)
       
        # Extract response data
        response_text = state.get("final_response", "")
        query_type = state.get("query_type", "unknown")
        retrieved_docs_raw = state.get("retrieved_docs", [])
       
        # Convert retrieved docs to response model format
        # Documents are LangChain Document objects with .page_content and .metadata
        retrieved_docs = []
        for doc in retrieved_docs_raw:
            # Handle both Document objects and plain dicts
            if hasattr(doc, 'page_content'):
                # LangChain Document object
                metadata = getattr(doc, 'metadata', {})
                content = getattr(doc, 'page_content', '')
                source_type = metadata.get("source_type", "unknown")
                source_file = metadata.get("source_file", "unknown")
            else:
                # Plain dictionary (fallback)
                content = doc.get("content", "")
                metadata = doc.get("metadata", {})
                source_type = doc.get("source_type", "unknown")
                source_file = doc.get("source_file", "unknown")
           
            retrieved_docs.append(RetrievedDoc(
                source_type=source_type,
                source_file=source_file,
                content=content,
                metadata=metadata
            ))
       
        # Extract sources
        sources = state.get("sources", "")
        source_labels = state.get("source_labels", [])
        follow_up = state.get("follow_up")
       
        logger.info(f"Chat completed in {timings.get('total', 0)}ms - query_type: {query_type}")
       
        return ChatResponse(
            response=response_text,
            query_type=query_type,
            retrieved_docs=retrieved_docs,
            sources=sources,
            source_labels=source_labels,
            follow_up=follow_up
        )
       
    except Exception as e:
        logger.exception("Chat endpoint error")
        raise HTTPException(status_code=500, detail=str(e))
 
 
@router.post("/chat/stream", summary="Chat endpoint (streaming)")
async def chat_stream(request: ChatRequest):
    """Process a chat query and stream the response token by token."""
    try:
        query = request.query.strip()
        if not query:
            raise HTTPException(status_code=400, detail="Query cannot be empty")
 
        # Prepare state (router, fast paths, retrieval - but no generation yet)
        state, timings, phase = prepare_state_for_streaming(query)
       
        logger.info(f"Stream prep completed in {timings.get('total', 0)}ms - phase: {phase}")
       
        async def generate():
            """Stream response tokens."""
            try:
                for token in stream_prepared_response(state):
                    yield token
            except Exception as e:
                logger.exception("Streaming error")
                yield f"\n\n[Error: {str(e)}]"
       
        return StreamingResponse(
            generate(),
            media_type="text/plain",
            headers={
                "X-Query-Type": state.get("query_type", "unknown"),
                "X-Phase": phase,
                "Cache-Control": "no-cache",
            }
        )
       
    except Exception as e:
        logger.exception("Chat stream endpoint error")
        raise HTTPException(status_code=500, detail=str(e))
 
 