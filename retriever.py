from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.documents import Document

from config import FAISS_PATH, TOP_K
from embeddings import get_embedding_model


def index_exists() -> bool:
    """Check whether a saved FAISS index is available."""
    return (FAISS_PATH / "index.faiss").exists() and (FAISS_PATH / "index.pkl").exists()


def load_vector_store():
    """Load the FAISS vector store from disk."""
    try:
        from langchain_community.vectorstores import FAISS

        if not index_exists():
            return None
        return FAISS.load_local(str(FAISS_PATH), get_embedding_model(), allow_dangerous_deserialization=True)
    except Exception as exc:
        raise RuntimeError(f"Could not load FAISS index: {exc}") from exc


def create_or_update_index(chunks: list[Document]) -> Any:
    """Create or update the FAISS index using document chunks."""
    try:
        from langchain_community.vectorstores import FAISS

        if not chunks:
            raise ValueError("No document chunks found for indexing.")
        store = load_vector_store()
        if store is None:
            store = FAISS.from_documents(chunks, get_embedding_model())
        else:
            store.add_documents(chunks)
        FAISS_PATH.mkdir(parents=True, exist_ok=True)
        store.save_local(str(FAISS_PATH))
        return store
    except Exception as exc:
        raise RuntimeError(f"Could not create FAISS index: {exc}") from exc


def search(query: str, top_k: int = TOP_K, selected_document: str | None = None) -> list[dict[str, Any]]:
    """Search FAISS and return top relevant chunks with scores and page metadata."""
    try:
        store = load_vector_store()
        if store is None:
            return []
        # A selected document may fall outside the nearest global results.
        # Search the full index before applying the filename filter.
        restricted = bool(selected_document and selected_document != "All Documents")
        candidate_count = int(store.index.ntotal) if restricted else max(top_k * 3, top_k)
        if candidate_count == 0:
            return []
        raw_results = store.similarity_search_with_score(query, k=candidate_count)
        results: list[dict[str, Any]] = []
        for doc, distance in raw_results:
            filename = doc.metadata.get("filename") or Path(doc.metadata.get("source", "")).name
            if selected_document and selected_document != "All Documents" and selected_document != filename:
                continue
            score = 1 / (1 + float(distance))
            results.append(
                {
                    "content": doc.page_content,
                    "score": score,
                    "document_name": filename,
                    "page_number": int(doc.metadata.get("page", 1) or 1),
                    "metadata": dict(doc.metadata),
                }
            )
            if len(results) >= top_k:
                break
        return results
    except Exception as exc:
        raise RuntimeError(f"Could not search FAISS index: {exc}") from exc
