# syntax=docker/dockerfile:1
# -----------------------------------------------------------------------------
# Cloud Nexus Chatbot — production multi-stage image
# FastAPI + LangGraph RAG (CPU). Models warm up on startup via lifespan hook.
# -----------------------------------------------------------------------------

# ── Stage 1: build Python dependencies (not shipped) ─────────────────────────
FROM python:3.11-slim-bookworm AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIRTUAL_ENV=/opt/venv

RUN python -m venv "${VIRTUAL_ENV}"
ENV PATH="${VIRTUAL_ENV}/bin:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

# CPU-only PyTorch (much smaller than the default CUDA bundle)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements-docker.txt /tmp/requirements-docker.txt
RUN pip install --no-cache-dir -r /tmp/requirements-docker.txt


# ── Stage 2: minimal runtime ─────────────────────────────────────────────────
FROM python:3.11-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="Cloud Nexus Chatbot" \
      org.opencontainers.image.description="FastAPI RAG chatbot service for Cloud Nexus" \
      org.opencontainers.image.source="https://github.com/cloudnexus/cn-website"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    PERSIST_DIRECTORY=/app/faiss_db \
    LOOKUP_INDEX_PATH=/app/faiss_db \
    HF_HOME=/app/.cache/huggingface \
    TRANSFORMERS_CACHE=/app/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/app/.cache/sentence-transformers \
    PORT=8000 \
    HOST=0.0.0.0

# curl for HEALTHCHECK; no compiler toolchain in the final image
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1000 app \
    && useradd --uid 1000 --gid app --shell /usr/sbin/nologin --create-home app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

# Application code — split COPY layers so dependency cache survives code edits
COPY --chown=app:app config/ ./config/
COPY --chown=app:app agents/ ./agents/
COPY --chown=app:app backend/ ./backend/
COPY --chown=app:app data_loaders/ ./data_loaders/
COPY --chown=app:app tools/ ./tools/
COPY --chown=app:app utils/ ./utils/
COPY --chown=app:app vector_store/ ./vector_store/
COPY --chown=app:app data/ ./data/
COPY --chown=app:app faiss_db/ ./_seed/faiss_db/

COPY --chown=app:app scripts/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /app/faiss_db /app/.cache/responses /app/.cache/huggingface \
    && chown -R app:app /app

USER app

EXPOSE 8000

# Warmup loads ML models during lifespan; allow generous start period
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=5 \
  CMD curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "backend.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--proxy-headers", \
     "--forwarded-allow-ips", "*"]
