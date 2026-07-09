# backend/routers/stats.py

"""Stats endpoint for FastAPI backend.

Returns collection statistics for the vector store.
"""

from fastapi import APIRouter, HTTPException
from backend.models import StatsResponse
from vector_store.database import get_collection_stats

router = APIRouter()

@router.get("/stats", response_model=StatsResponse, summary="Get collection statistics")
async def get_stats():
    try:
        stats = get_collection_stats()
        return StatsResponse(**stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
