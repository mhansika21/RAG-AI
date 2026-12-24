from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
TOP_K = int(os.getenv("TOP_K", "5"))

OCR_ENABLED = os.getenv("OCR_ENABLED", "true").lower() in {"1", "true", "yes", "on"}
OCR_MIN_TEXT_LENGTH = int(os.getenv("OCR_MIN_TEXT_LENGTH", "20"))
OCR_LANGUAGE = os.getenv("OCR_LANGUAGE", "eng")

DATABASE_URL = os.getenv("DATABASE_URL", "")
FAISS_PATH = BASE_DIR / os.getenv("FAISS_PATH", "faiss_index")
UPLOAD_PATH = BASE_DIR / os.getenv("UPLOAD_PATH", "uploads")
OUTPUT_PATH = BASE_DIR / os.getenv("OUTPUT_PATH", "outputs")
PAGE_PREVIEW_PATH = OUTPUT_PATH / os.getenv("PAGE_PREVIEW_DIR", "page_previews")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")


def ensure_directories() -> None:
    """Create all runtime folders required by the application."""
    try:
        for path in (FAISS_PATH, UPLOAD_PATH, OUTPUT_PATH, PAGE_PREVIEW_PATH):
            path.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        raise RuntimeError(f"Could not create runtime folders: {exc}") from exc
