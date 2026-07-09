#!/bin/sh
# Production entrypoint: validate required env and seed FAISS when using a volume.
set -eu

PERSIST_DIR="${PERSIST_DIRECTORY:-/app/faiss_db}"
SEED_DIR="/app/_seed/faiss_db"

if [ -z "${GROQ_API_KEY:-}" ]; then
  echo "ERROR: GROQ_API_KEY is required. Set it in the container environment or .env file." >&2
  exit 1
fi

mkdir -p "${PERSIST_DIR}" /app/.cache/responses /app/.cache/huggingface

# When /app/faiss_db is a Docker volume it starts empty — copy baked-in index once.
if [ ! -f "${PERSIST_DIR}/index.faiss" ] && [ -f "${SEED_DIR}/index.faiss" ]; then
  echo "Seeding FAISS index into ${PERSIST_DIR}..."
  cp -a "${SEED_DIR}/." "${PERSIST_DIR}/"
fi

exec "$@"
