from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr

from agent import answer_question, create_explanation_diagram
from auth import login_user, signup_user
from config import FRONTEND_URL, PAGE_PREVIEW_PATH, UPLOAD_PATH, ensure_directories
from database import (
    save_query_diagram,
    duplicate_chat,
    set_chat_archived,
    bump_chat_session,
    create_chat_session,
    delete_chat_session,
    fetch_chat_messages,
    fetch_chat_session,
    fetch_chat_sessions,
    fetch_documents,
    fetch_history,
    fetch_outline,
    fetch_query,
    fetch_retrievals,
    fetch_stats,
    init_db,
    log_document,
    log_feedback,
    log_outline_entries,
    log_query,
    log_retrieval,
    rename_chat_session,
    replace_query_retrievals,
    toggle_pin,
    update_query_in_place,
)
from ingestor import extract_outline, load_documents, split_documents
from retriever import create_or_update_index


logger = logging.getLogger(__name__)


app = FastAPI(title="RAG Agentic QA API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SignupRequest(BaseModel):
    """Signup request body."""

    full_name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    """Login request body."""

    email: EmailStr
    password: str


class QuestionRequest(BaseModel):
    """Question-answer request body."""

    question: str
    explanation_format: str = "Text"
    mode: str = "Normal Search"
    selected_document: str | None = None
    user_id: int | None = None
    session_id: int | None = None
    chat_session_id: int | None = None


class FeedbackRequest(BaseModel):
    """Feedback request body."""

    query_id: int
    rating: str
    comment: str = ""


class CreateChatRequest(BaseModel):
    """Create-chat request body."""

    user_id: int
    title: str | None = None


class RenameChatRequest(BaseModel):
    """Rename-chat request body."""

    title: str


class ArchiveChatRequest(BaseModel):
    archived: bool


class EditQueryRequest(BaseModel):
    """Edit a previously asked question and re-run the pipeline."""

    question: str
    mode: str = "Normal Search"
    selected_document: str | None = None


@app.on_event("startup")
def startup() -> None:
    """Initialize folders and database when the API starts."""
    ensure_directories()
    init_db()


@app.get("/")
def health() -> dict[str, str]:
    """Return API health status."""
    return {"status": "running", "service": "RAG Agentic QA"}


@app.post("/signup")
def signup(payload: SignupRequest) -> dict[str, str]:
    """Create a new user account."""
    ok, message = signup_user(payload.full_name, payload.email, payload.password)
    if not ok:
        raise HTTPException(status_code=400, detail=message)
    return {"message": message}


@app.post("/login")
def login(payload: LoginRequest) -> dict[str, Any]:
    """Login a user and return session details."""
    ok, message, user = login_user(payload.email, payload.password)
    if not ok or user is None:
        raise HTTPException(status_code=401, detail=message)
    return {"message": message, "user": {"id": user["id"], "full_name": user["full_name"], "email": user["email"], "session_id": user["session_id"]}}


@app.post("/upload")
async def upload_documents(user_id: int = Form(...), files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Upload documents, chunk them, embed them and save to FAISS."""
    try:
        ensure_directories()
        uploaded: list[dict[str, Any]] = []
        for file in files:
            filename = Path(file.filename or "document").name
            suffix = Path(filename).suffix.lower()
            if suffix not in {".pdf", ".txt"}:
                raise HTTPException(status_code=400, detail=f"Unsupported file type: {filename}")
            path = UPLOAD_PATH / filename
            path.write_bytes(await file.read())
            docs = load_documents([str(path)])
            chunks = split_documents(docs)
            create_or_update_index(chunks)
            pages = len({int(doc.metadata.get("page", 1) or 1) for doc in docs}) or 1
            doc_id = log_document(user_id, filename, str(path), suffix.replace(".", "").upper(), pages, len(chunks))
            chat_id = create_chat_session(user_id, filename, document_name=filename)
            uploaded.append({"id": doc_id, "filename": filename, "pages": pages, "chunks": len(chunks), "status": "Processed", "chat_id": chat_id})
            # Extract and store outline (best-effort; never blocks upload).
            if suffix == ".pdf":
                try:
                    outline = extract_outline(str(path))
                    if outline:
                        log_outline_entries(doc_id, outline)
                except Exception as exc:
                    logger.warning("Outline extraction failed for %s: %s", filename, exc)
        return {"message": "Documents uploaded and indexed successfully.", "documents": uploaded}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Upload failed: {exc}") from exc


@app.get("/documents/{user_id}")
def documents(user_id: int) -> dict[str, Any]:
    """Return uploaded documents."""
    return {"documents": fetch_documents(user_id)}


@app.get("/documents/{document_id}/outline")
def document_outline(document_id: int) -> dict[str, Any]:
    """Return the stored outline for a document (ordered list of headings)."""
    return {"outline": fetch_outline(document_id)}


@app.get("/history/{user_id}")
def history(user_id: int) -> dict[str, Any]:
    """Return saved chat history."""
    return {"history": fetch_history(user_id)}


@app.get("/stats/{user_id}")
def stats(user_id: int) -> dict[str, Any]:
    """Return dashboard statistics."""
    return fetch_stats(user_id)


def add_preview_url(source: dict[str, Any]) -> dict[str, Any]:
    """Attach a PDF page preview URL to a single retrieved source chunk."""
    item = dict(source)
    document_name = Path(str(item.get("document_name", ""))).name
    page_number = int(item.get("page_number", 1) or 1)
    if document_name.lower().endswith(".pdf"):
        item["preview_url"] = f"/page-preview?document_name={quote(document_name)}&page_number={page_number}"
    return item


def add_preview_urls(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach PDF page preview URLs to retrieved source chunks."""
    return [add_preview_url(source) for source in sources]


@app.post("/ask")
def ask(payload: QuestionRequest) -> dict[str, Any]:
    """Answer a user question using RAG."""
    history = []
    if payload.chat_session_id:
        # Fetch recent messages for this chat session
        messages = fetch_chat_messages(payload.chat_session_id)
        # Limit to last 10 messages for context window
        history = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": m["query" if i % 2 == 0 else "answer"]}
            for i, m in enumerate(messages[-10:])
        ]
        # Note: Above logic assumes query/answer alternating.
        # Better to check based on what we stored.
        # Since queries table stores (query, answer) in one row:
        history = []
        for m in messages[-5:]:
            history.append({"role": "user", "content": m["query"]})
            if m["answer"]:
                history.append({"role": "assistant", "content": m["answer"]})

    result = answer_question(
        payload.question,
        payload.mode,
        payload.selected_document,
        user_id=payload.user_id,
        history=history
    )
    result["sources"] = add_preview_urls(result.get("sources", []))
    import re
    visual = payload.explanation_format in {"Diagram", "Text + Diagram"} or bool(
        re.search(r"\b(flowchart|flow chart|diagram|diagrammatic|mind map|concept map)\b", payload.question, re.I)
    )
    if visual and result.get("sources"):
        try:
            result["diagram"] = create_explanation_diagram(payload.question, result["answer"], result["sources"])
            result["explanation_format"] = payload.explanation_format
            result["diagram"]["explanation_format"] = payload.explanation_format
        except Exception:
            logger.exception("Diagram generation failed")
            result["diagram_error"] = "Diagram generation failed. Please try again."
    query_id = None
    if payload.user_id and payload.session_id:
        query_id = log_query(
            payload.session_id,
            payload.user_id,
            payload.question,
            result.get("answer", ""),
            payload.mode,
            float(result.get("confidence", 0.0)),
            chat_session_id=payload.chat_session_id
        )
        for source in result.get("sources", []):
            log_retrieval(query_id, source.get("document_name", "Document"), int(source.get("page_number", 1)), source.get("content", ""), float(source.get("score", 0.0)))
        if result.get("diagram"):
            save_query_diagram(query_id, result["diagram"])
    result["query_id"] = query_id
    return result


@app.post("/chats")
def create_chat(payload: CreateChatRequest) -> dict[str, int]:
    return {"id": create_chat_session(payload.user_id, payload.title)}


@app.get("/chats/user/{user_id}")
def list_chats(user_id: int) -> dict[str, Any]:
    return {"chats": fetch_chat_sessions(user_id)}


@app.get("/chats/{chat_id}")
def get_chat(chat_id: int) -> dict[str, Any]:
    chat = fetch_chat_session(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found.")
    messages = fetch_chat_messages(chat_id)
    for message in messages:
        import json
        if message.get("diagram_json"):
            message["diagram"] = json.loads(message.pop("diagram_json"))
            message["explanation_format"] = message["diagram"].get("explanation_format", "Text + Diagram")
        message["sources"] = add_preview_urls([
            {**source, "content": source["chunk"]} for source in fetch_retrievals(message["id"])
        ])
    return {"chat": chat, "messages": messages}


@app.post("/chats/{chat_id}/pin")
def pin_chat(chat_id: int) -> dict[str, bool]:
    return {"pinned": toggle_pin(chat_id)}


@app.post("/chats/{chat_id}/archive")
def archive_chat(chat_id: int, payload: ArchiveChatRequest) -> dict[str, bool]:
    set_chat_archived(chat_id, payload.archived)
    return {"archived": payload.archived}


@app.post("/chats/{chat_id}/duplicate")
def copy_chat(chat_id: int) -> dict[str, int]:
    if not fetch_chat_session(chat_id):
        raise HTTPException(status_code=404, detail="Chat not found.")
    return {"id": duplicate_chat(chat_id)}


@app.patch("/chats/{chat_id}")
def rename_chat(chat_id: int, payload: RenameChatRequest) -> dict[str, str]:
    rename_chat_session(chat_id, payload.title)
    return {"message": "Chat renamed."}


@app.delete("/chats/{chat_id}")
def remove_chat(chat_id: int) -> dict[str, str]:
    delete_chat_session(chat_id)
    return {"message": "Chat deleted."}


@app.post("/queries/{query_id}/regenerate")
@app.post("/queries/{query_id}/edit")
def regenerate_query(query_id: int, payload: EditQueryRequest) -> dict[str, Any]:
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Enter a message first.")
    query = fetch_query(query_id)
    if not query:
        raise HTTPException(status_code=404, detail="Question not found.")
    history = []
    if query.get("chat_session_id"):
        for previous in fetch_chat_messages(query["chat_session_id"]):
            if previous["id"] == query_id:
                break
            history.append({"role": "user", "content": previous["query"]})
            if previous["answer"]:
                history.append({"role": "assistant", "content": previous["answer"]})
    result = answer_question(payload.question, payload.mode, payload.selected_document, user_id=query["user_id"], history=history[-10:])
    if result.get("answer", "").startswith("Answer generation failed:"):
        raise HTTPException(status_code=502, detail=result["answer"])
    update_query_in_place(query_id, payload.question, result.get("answer", ""), payload.mode, float(result.get("confidence", 0)))
    replace_query_retrievals(query_id, result.get("sources", []))
    result["sources"] = add_preview_urls(result.get("sources", []))
    result["query_id"] = query_id
    return result


@app.post("/feedback")
def feedback(payload: FeedbackRequest) -> dict[str, str]:
    """Save answer feedback."""
    log_feedback(payload.query_id, payload.rating, payload.comment)
    return {"message": "Feedback saved."}


@app.get("/page-preview")
def page_preview(document_name: str, page_number: int = 1) -> FileResponse:
    """Render and return a PNG preview of a cited PDF page."""
    try:
        ensure_directories()
        safe_name = Path(document_name).name
        pdf_path = UPLOAD_PATH / safe_name
        if pdf_path.suffix.lower() != ".pdf" or not pdf_path.exists():
            raise HTTPException(status_code=404, detail="PDF file not found for preview.")
        if page_number < 1:
            raise HTTPException(status_code=400, detail="Page number must be 1 or greater.")

        preview_file = PAGE_PREVIEW_PATH / f"{pdf_path.stem}_page_{page_number}.png"
        if not preview_file.exists():
            try:
                import fitz
            except Exception as exc:
                raise RuntimeError("Install PyMuPDF to enable PDF page previews.") from exc

            pdf_doc = fitz.open(str(pdf_path))
            try:
                if page_number > pdf_doc.page_count:
                    raise HTTPException(status_code=404, detail="Requested page does not exist in PDF.")
                page = pdf_doc.load_page(page_number - 1)
                pixmap = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
                pixmap.save(str(preview_file))
            finally:
                pdf_doc.close()

        return FileResponse(str(preview_file), media_type="image/png", filename=preview_file.name)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Page preview failed: {exc}") from exc
