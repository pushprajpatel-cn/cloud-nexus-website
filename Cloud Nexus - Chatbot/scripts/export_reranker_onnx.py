"""One-time script to export the reranker to ONNX for faster CPU inference.

Usage:
    pip install optimum[onnxruntime]
    python scripts/export_reranker_onnx.py
"""

from __future__ import annotations

from pathlib import Path

from config import settings

MODEL_ID = settings.RERANKER_MODEL
SAVE_PATH = settings.BASE_DIR / "models" / "bge-reranker-onnx"


def main() -> None:
    from optimum.onnxruntime import ORTModelForSequenceClassification
    from transformers import AutoTokenizer

    SAVE_PATH.mkdir(parents=True, exist_ok=True)
    print(f"Exporting {MODEL_ID} to {SAVE_PATH} ...")

    model = ORTModelForSequenceClassification.from_pretrained(MODEL_ID, export=True)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model.save_pretrained(str(SAVE_PATH))
    tokenizer.save_pretrained(str(SAVE_PATH))

    onnx_file = SAVE_PATH / "model.onnx"
    if not onnx_file.exists():
        # optimum may name the file differently
        candidates = list(SAVE_PATH.glob("*.onnx"))
        if candidates:
            candidates[0].rename(onnx_file)

    print(f"Done. ONNX model at: {SAVE_PATH}")


if __name__ == "__main__":
    main()
