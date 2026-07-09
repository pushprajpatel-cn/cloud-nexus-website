import os
import shutil
import logging
import pickle
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Tuple

from config import settings
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

logger = logging.getLogger(__name__)

try:
    from langchain_community.vectorstores.faiss import FAISS
except ImportError:
    try:
        from langchain.vectorstores import FAISS
    except ImportError as exc:
        logger.error(
            "Unable to import FAISS vector store. Please install a compatible LangChain package."
        )
        raise exc

# Cache embedding model and DB instance to avoid reloading
_embeddings = None
_vector_store = None
_all_documents = None  # Cache for all documents (needed for BM25)
_QUERY_EMBED_CACHE_SIZE = 256


class _QueryEmbeddingCache:
    """Wraps HuggingFaceEmbeddings to cache embed_query results (read-only path)."""

    def __init__(self, base: HuggingFaceEmbeddings) -> None:
        self._base = base

    @lru_cache(maxsize=_QUERY_EMBED_CACHE_SIZE)
    def _cached_embed_query(self, text: str) -> tuple[float, ...]:
        return tuple(self._base.embed_query(text))

    def embed_query(self, text: str) -> List[float]:
        return list(self._cached_embed_query(text))

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._base.embed_documents(texts)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._base, name)


def _get_faiss_path() -> str:
    return settings.LOOKUP_INDEX_PATH


def _get_documents_path() -> str:
    """Path to persisted documents pickle file."""
    from vector_store.lookup_index import get_documents_path

    return str(get_documents_path())


def _cleanup_vector_path(path: str) -> None:
    if os.path.exists(path):
        try:
            if os.path.isfile(path):
                os.remove(path)
            else:
                shutil.rmtree(path)
            logger.info(f"Removed old FAISS index path: {path}")
        except Exception as e:
            logger.warning(f"Failed to remove old FAISS files at {path}: {e}")


def get_embeddings():
    """Initializes and returns the HuggingFace embeddings model with BGE configuration."""
    global _embeddings
    if _embeddings is None:
        logger.info(f"Loading HuggingFace embeddings: {settings.EMBEDDING_MODEL_NAME}...")
        try:
            base = HuggingFaceEmbeddings(
                model_name=settings.EMBEDDING_MODEL_NAME,
                model_kwargs={"device": settings.EMBEDDING_DEVICE},
                encode_kwargs={
                    "normalize_embeddings": True,   # Required for BGE models
                },
            )
            _embeddings = _QueryEmbeddingCache(base)
            logger.info(f"Successfully loaded embeddings model: {settings.EMBEDDING_MODEL_NAME}")
        except Exception as e:
            logger.error(f"Failed to load embeddings: {e}")
            raise e
    return _embeddings


def invalidate_retrieval_caches() -> None:
    """Clear in-memory document and embedding caches after ingest."""
    global _all_documents
    _all_documents = None

    embeddings = _embeddings
    if embeddings is not None and hasattr(embeddings, "_cached_embed_query"):
        embeddings._cached_embed_query.cache_clear()

    try:
        from agents.retrieval_agent import invalidate_hybrid_retriever_cache
        from utils.retrieval_cache import invalidate_retrieval_cache

        invalidate_hybrid_retriever_cache()
        invalidate_retrieval_cache()
    except ImportError:
        pass


def get_vector_store() -> FAISS:
    """Initializes and returns the persistent FAISS vector store."""
    global _vector_store
    if _vector_store is None:
        embeddings = get_embeddings()
        os.makedirs(settings.LOOKUP_INDEX_PATH, exist_ok=True)
        faiss_path = _get_faiss_path()

        logger.info(f"Initializing FAISS store at: {faiss_path}")
        if os.path.exists(faiss_path):
            try:
                logger.info("Loading existing FAISS index...")
                _vector_store = FAISS.load_local(
                    faiss_path,
                    embeddings,
                    allow_dangerous_deserialization=True,
                )
            except Exception as e:
                logger.warning(
                    f"Failed to load existing FAISS index; rebuilding from scratch: {e}"
                )
                _cleanup_vector_path(faiss_path)

        if _vector_store is None:
            logger.info("Creating new FAISS index...")
            dummy_doc = Document(
                page_content="[init] placeholder document",
                metadata={
                    "source_type": "init",
                    "source_file": "init",
                    "source_path": "init",
                },
            )
            _vector_store = FAISS.from_documents([dummy_doc], embeddings)
            _vector_store.save_local(faiss_path)
    return _vector_store


def _persist_vector_store(db: FAISS) -> None:
    """Persist the FAISS vector store to disk."""
    try:
        faiss_path = _get_faiss_path()
        db.save_local(faiss_path)
        logger.info(f"FAISS store persisted to {faiss_path}")
    except Exception as e:
        logger.error(f"Failed to persist FAISS vector store: {e}")


def _persist_documents(documents: List[Document]) -> None:
    """Persist all documents to disk for BM25 store initialization."""
    try:
        docs_path = _get_documents_path()
        with open(docs_path, 'wb') as f:
            pickle.dump(documents, f)
        logger.info(f"Persisted {len(documents)} documents to {docs_path}")
    except Exception as e:
        logger.error(f"Failed to persist documents: {e}")


def load_all_documents() -> List[Document]:
    """Load all documents from disk. Used for BM25 store initialization."""
    global _all_documents
    if _all_documents is not None:
        return _all_documents
    
    docs_path = _get_documents_path()
    if not os.path.exists(docs_path):
        logger.warning(f"Documents file not found at {docs_path}. BM25 store will be empty.")
        return []
    
    try:
        with open(docs_path, 'rb') as f:
            _all_documents = pickle.load(f)
        logger.info(f"Loaded {len(_all_documents)} documents from {docs_path}")
        return _all_documents
    except Exception as e:
        logger.error(f"Failed to load documents: {e}")
        return []


def reset_vector_store() -> None:
    """Completely removes the current index and initializes a fresh empty store."""
    global _vector_store
    faiss_path = _get_faiss_path()
    _cleanup_vector_path(faiss_path)
    _vector_store = None
    get_vector_store()


def _resolve_docstore(db: FAISS) -> Dict[Any, Any]:
    docstore = getattr(db.docstore, "_dict", None)
    if docstore is None and isinstance(db.docstore, dict):
        docstore = db.docstore
    if docstore is None and hasattr(db.docstore, "docstore"):
        docstore = getattr(db.docstore, "docstore")
    if docstore is None:
        logger.warning(
            "Unable to resolve FAISS docstore container, statistics or delete operations may be incomplete."
        )
        docstore = {}
    return docstore


def delete_documents_by_file(file_path: str) -> int:
    """
    Deletes all documents that originated from the specified file path.
    For FAISS, we iterate through documents and collect indices to delete.
    """
    db = get_vector_store()
    normalized_path = str(Path(file_path).resolve())

    try:
        docstore = _resolve_docstore(db)
        index_to_docstore = getattr(db, "index_to_docstore_id", {})

        ids_to_delete = []
        for idx, doc_id in index_to_docstore.items():
            doc = docstore.get(doc_id) if hasattr(docstore, "get") else None
            if not doc:
                continue
            if doc.metadata.get("source_path") == normalized_path:
                ids_to_delete.append(idx)

        if ids_to_delete:
            logger.info(
                f"Deleting {len(ids_to_delete)} existing documents for source: {normalized_path}"
            )
            try:
                db.delete(ids_to_delete)
                _persist_vector_store(db)
            except Exception as del_err:
                logger.warning(
                    f"Some IDs could not be deleted (may not exist yet): {del_err}"
                )
            return len(ids_to_delete)
        return 0
    except Exception as e:
        logger.error(f"Error deleting documents for {file_path}: {e}")
        return 0


def add_documents_to_store(file_path: str, documents: List[Document]) -> Tuple[int, int]:
    """
    Adds documents to the vector store after removing any existing records
    from the same file path (incremental update).
    Also persists all documents for BM25 store.
    Returns (num_deleted, num_added).
    """
    if not documents:
        return 0, 0

    db = get_vector_store()
    num_deleted = delete_documents_by_file(file_path)

    try:
        logger.info(f"Adding {len(documents)} documents to vector store...")
        db.add_documents(documents)
        _persist_vector_store(db)
        
        # Reload all documents and persist for BM25 lookup index
        all_docs = _get_all_documents_from_store(db)
        _persist_documents(all_docs)
        invalidate_retrieval_caches()

        try:
            from vector_store.bm25_store import BM25Store
            from vector_store.lookup_index import ensure_lookup_index

            ensure_lookup_index(BM25Store(all_docs))
        except Exception:
            logger.exception("Failed to persist BM25 lookup index after ingest.")

        return num_deleted, len(documents)
    except Exception as e:
        logger.error(f"Error adding documents to vector store: {e}")
        raise e


def _get_all_documents_from_store(db: FAISS) -> List[Document]:
    """Extract all documents currently in the FAISS store."""
    docstore = _resolve_docstore(db)
    index_to_docstore = getattr(db, "index_to_docstore_id", {})
    
    all_docs = []
    for _, doc_id in index_to_docstore.items():
        doc = docstore.get(doc_id) if hasattr(docstore, "get") else None
        if doc and doc.metadata.get("source_type") != "init":
            all_docs.append(doc)
    
    return all_docs


def filtered_search(
    query: str,
    k: int = 20,
    metadata_filter: dict | None = None,
    query_embedding: list | None = None,
) -> list:
    """
    Vector similarity search with optional post-retrieval metadata filtering.

    Strategy:
      1. Retrieve k * 4 candidates from FAISS (over-fetch)
      2. Filter by metadata_filter (key/value equality)
      3. Return top-k of filtered set

    If metadata_filter is None or empty, behaves identically to
    similarity_search_with_score(query, k=k).

    Parameters
    ----------
    query           : user query string
    k               : number of results to return after filtering
    metadata_filter : dict of metadata key→value to match (equality)
                      e.g. {"source_type": "team_roster", "team": "beyonders"}

    Returns
    -------
    List of (Document, score) tuples, same format as
    similarity_search_with_score.
    """
    db = get_vector_store()
    if query_embedding is None:
        from utils.embedding_context import get_request_query_embedding

        query_embedding = get_request_query_embedding(query)

    def _search_by_vector(k_search: int) -> list:
        return db.similarity_search_with_score_by_vector(query_embedding, k=k_search)

    if not metadata_filter:
        return _search_by_vector(k)

    overfetch = k * settings.FILTER_OVERFETCH_MULTIPLIER
    candidates = _search_by_vector(overfetch)

    def _matches(doc_metadata: dict) -> bool:
        for key, value in metadata_filter.items():
            doc_val = doc_metadata.get(key, "")
            if isinstance(doc_val, str) and isinstance(value, str):
                if doc_val.lower() != value.lower():
                    return False
            elif doc_val != value:
                return False
        return True

    filtered = [
        (doc, score)
        for doc, score in candidates
        if _matches(doc.metadata)
    ]

    # If filter is too restrictive and returns nothing, fall back to unfiltered
    if not filtered:
        logger.warning(
            "metadata_filter %s matched 0 documents; falling back to unfiltered search.",
            metadata_filter,
        )
        return _search_by_vector(k)

    return filtered[:k]


def get_collection_stats() -> Dict[str, Any]:
    """
    Retrieves statistics about the items in the vector store.
    """
    try:
        db = get_vector_store()
        docstore = _resolve_docstore(db)
        index_to_docstore = getattr(db, "index_to_docstore_id", {})

        total_count = 0
        employee_count = 0
        pdf_count = 0
        unique_files = set()

        for _, doc_id in index_to_docstore.items():
            doc = docstore.get(doc_id) if hasattr(docstore, "get") else None
            if not doc:
                continue
            metadata = getattr(doc, "metadata", {}) or {}
            if metadata.get("source_type") == "init":
                continue

            total_count += 1
            if metadata.get("source_type") == "employee":
                employee_count += 1
            elif metadata.get("source_type") == "pdf":
                pdf_count += 1

            if "source_file" in metadata:
                unique_files.add(metadata["source_file"])

        return {
            "total_records": total_count,
            "employee_records": employee_count,
            "pdf_records": pdf_count,
            "ingested_files": sorted(list(unique_files)),
            "file_count": len(unique_files),
        }
    except Exception as e:
        logger.error(f"Error fetching database statistics: {e}")
        return {
            "total_records": 0,
            "employee_records": 0,
            "pdf_records": 0,
            "ingested_files": [],
            "file_count": 0,
        }
