from __future__ import annotations

from functools import lru_cache

from config import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_embedding_model():
    """Load and cache the MiniLM HuggingFace embedding model."""
    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    except Exception as exc:
        raise RuntimeError(f"Could not load embedding model: {exc}") from exc
