import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv
from langchain_groq import ChatGroq

# Find the root directory of the workspace and load the environment variables from .env
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env")

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# LLM Configuration
# llama-3.1-8b-instant: fast Groq model, ideal for grounded RAG factual Q&A.
# Set GROQ_MODEL_NAME=llama-3.3-70b-versatile in .env to restore the larger model.
GROQ_MODEL_NAME = os.getenv("GROQ_MODEL_NAME", "llama-3.1-8b-instant")

# Vector DB Configuration
PERSIST_DIRECTORY = os.getenv("PERSIST_DIRECTORY", str(BASE_DIR / "faiss_db"))
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5")

# Application Settings
DATA_DIR = BASE_DIR / "data"
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(PERSIST_DIRECTORY, exist_ok=True)

# Reranker settings
RERANKER_MODEL: str = "BAAI/bge-reranker-base"
RERANKER_TOP_N: int = int(os.getenv("RERANKER_TOP_N", "5"))
RETRIEVAL_K: int = int(os.getenv("RETRIEVAL_K", "10"))  # candidates before reranking
RERANKER_MAX_LENGTH: int = int(os.getenv("RERANKER_MAX_LENGTH", "256"))
FILTER_OVERFETCH_MULTIPLIER: int = int(os.getenv("FILTER_OVERFETCH_MULTIPLIER", "3"))

# Cache settings
CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
SEMANTIC_SIMILARITY_THRESHOLD: float = float(os.getenv("SEMANTIC_SIMILARITY_THRESHOLD", "0.95"))

# Embedding device: "cpu" (default) or "cuda" when GPU is available
EMBEDDING_DEVICE: str = os.getenv("EMBEDDING_DEVICE", "cpu")

# Backend configuration
# URL of the FastAPI backend service. Can be overridden via .env.
BACKEND_URL: str = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

# Comma-separated allowed CORS origins for the FastAPI service.
CORS_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGIN", "*").split(",")
    if origin.strip()
]

@lru_cache(maxsize=8)
def get_llm(temperature: float = 0.0, max_tokens: int = 200) -> ChatGroq:
    """Create a LangChain Groq LLM configured with the global settings.

    The Groq model name and API key are read from environment variables via this module.
    Temperature can be overridden per call for flexibility.
    max_tokens hard-caps the output length to keep responses concise (default 200 ≈ 3–4 lines).

    Instances are cached per (temperature, max_tokens) so HTTP connections are reused.
    """
    return ChatGroq(model=GROQ_MODEL_NAME, temperature=temperature, api_key=GROQ_API_KEY, max_tokens=max_tokens)

def validate_config():
    """Validates that critical configurations are present."""
    if not GROQ_API_KEY:
        return False, "GROQ_API_KEY environment variable is missing. Please set it in your .env file."
    return True, "Configuration is valid."

__all__ = [
    "get_llm", "validate_config", "BASE_DIR", "GROQ_API_KEY", "GROQ_MODEL_NAME",
    "PERSIST_DIRECTORY", "EMBEDDING_MODEL_NAME", "DATA_DIR", "BACKEND_URL", "CORS_ORIGINS",
    "CACHE_TTL_SECONDS", "SEMANTIC_SIMILARITY_THRESHOLD", "EMBEDDING_DEVICE",
    "RERANKER_MAX_LENGTH", "FILTER_OVERFETCH_MULTIPLIER",
]
