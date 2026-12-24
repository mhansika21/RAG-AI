from __future__ import annotations

import psycopg
from psycopg.rows import dict_row
from datetime import datetime
from typing import Any

from config import DATABASE_URL


def now() -> str:
    """Return current timestamp as ISO text."""
    return datetime.now().isoformat(timespec="seconds")


def get_connection() -> psycopg.Connection:
    """Open a PostgreSQL connection with dictionary rows."""
    try:
        if not DATABASE_URL:
            raise RuntimeError("Set DATABASE_URL in the backend .env file.")
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    except Exception as exc:
        raise RuntimeError(f"Database connection failed: {exc}") from exc


def init_db() -> None:
    """Create all tables for users, documents, queries, retrievals and feedback."""
    try:
        with get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id BIGSERIAL PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_login TEXT
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id BIGSERIAL PRIMARY KEY,
                    user_id INTEGER,
                    email TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS documents (
                    id BIGSERIAL PRIMARY KEY,
                    user_id INTEGER,
                    filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_type TEXT,
                    pages INTEGER DEFAULT 0,
                    chunks INTEGER DEFAULT 0,
                    uploaded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS queries (
                    id BIGSERIAL PRIMARY KEY,
                    session_id INTEGER,
                    user_id INTEGER,
                    query TEXT NOT NULL,
                    answer TEXT,
                    search_mode TEXT,
                    confidence REAL DEFAULT 0,
                    timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id BIGSERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL DEFAULT 'New chat',
                    is_pinned INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chat_sessions_user
                    ON chat_sessions(user_id, is_pinned DESC, updated_at DESC);

                CREATE TABLE IF NOT EXISTS retrievals (
                    id BIGSERIAL PRIMARY KEY,
                    query_id INTEGER,
                    document_name TEXT,
                    page_number INTEGER,
                    chunk TEXT,
                    score REAL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    id BIGSERIAL PRIMARY KEY,
                    query_id INTEGER,
                    rating TEXT NOT NULL,
                    comment TEXT,
                    timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS document_outline (
                    id BIGSERIAL PRIMARY KEY,
                    document_id INTEGER NOT NULL,
                    heading_text TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    position INTEGER NOT NULL,
                    detection_method TEXT NOT NULL DEFAULT 'font',
                    detection_source TEXT,
                    confidence TEXT NOT NULL DEFAULT 'medium'
                );
                CREATE INDEX IF NOT EXISTS idx_document_outline_doc ON document_outline(document_id, position);
                """
            )
            _migrate_document_outline(conn)
            _migrate_chat_session_id(conn)
            conn.execute("ALTER TABLE queries ADD COLUMN IF NOT EXISTS diagram_json TEXT")
            conn.execute("ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS is_archived INTEGER NOT NULL DEFAULT 0")
            conn.execute("ALTER TABLE chat_sessions ADD COLUMN IF NOT EXISTS document_name TEXT")
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Database initialization failed: {exc}") from exc


def create_session(user_id: int, email: str) -> int:
    """Store a login session and return its id."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO sessions (user_id, email, timestamp) VALUES (%s, %s, %s) RETURNING id",
                (user_id, email, now()),
            )
            conn.commit()
            return int(cur.fetchone()["id"])
    except Exception as exc:
        raise RuntimeError(f"Could not create session: {exc}") from exc


def log_document(user_id: int, filename: str, file_path: str, file_type: str, pages: int, chunks: int) -> int:
    """Store metadata for one uploaded document."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO documents (user_id, filename, file_path, file_type, pages, chunks, uploaded_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
                """,
                (user_id, filename, file_path, file_type, pages, chunks, now()),
            )
            conn.commit()
            return int(cur.fetchone()["id"])
    except Exception as exc:
        raise RuntimeError(f"Could not log document: {exc}") from exc


def save_query_diagram(query_id: int, diagram: dict) -> None:
    import json
    with get_connection() as conn:
        conn.execute("UPDATE queries SET diagram_json = %s WHERE id = %s", (json.dumps(diagram), query_id))
        conn.commit()


def log_query(session_id: int, user_id: int, query: str, answer: str, search_mode: str, confidence: float, chat_session_id: int | None = None) -> int:
    """Store one question and generated answer."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO queries (session_id, user_id, chat_session_id, query, answer, search_mode, confidence, timestamp)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
                """,
                (session_id, user_id, chat_session_id, query, answer, search_mode, confidence, now()),
            )
            conn.commit()
            return int(cur.fetchone()["id"])
    except Exception as exc:
        raise RuntimeError(f"Could not log query: {exc}") from exc


def log_retrieval(query_id: int, document_name: str, page_number: int, chunk: str, score: float) -> None:
    """Store one retrieved source chunk."""
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO retrievals (query_id, document_name, page_number, chunk, score) VALUES (%s, %s, %s, %s, %s)",
                (query_id, document_name, page_number, chunk, score),
            )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not log retrieval: {exc}") from exc


def log_feedback(query_id: int, rating: str, comment: str = "") -> None:
    """Store helpful or not-helpful answer feedback."""
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO feedback (query_id, rating, comment, timestamp) VALUES (%s, %s, %s, %s)",
                (query_id, rating, comment, now()),
            )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not log feedback: {exc}") from exc


def fetch_documents(user_id: int) -> list[dict[str, Any]]:
    """Fetch all uploaded documents for a user."""
    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM documents WHERE user_id = %s ORDER BY uploaded_at DESC", (user_id,)).fetchall()
            return [dict(row) for row in rows]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch documents: {exc}") from exc


def fetch_history(user_id: int) -> list[dict[str, Any]]:
    """Fetch saved query history for a user."""
    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM queries WHERE user_id = %s ORDER BY timestamp DESC", (user_id,)).fetchall()
            return [dict(row) for row in rows]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch history: {exc}") from exc


def fetch_stats(user_id: int) -> dict[str, Any]:
    """Calculate dashboard statistics for a user."""
    try:
        with get_connection() as conn:
            docs = conn.execute("SELECT COUNT(*) AS count FROM documents WHERE user_id = %s", (user_id,)).fetchone()["count"]
            questions = conn.execute("SELECT COUNT(*) AS count FROM queries WHERE user_id = %s", (user_id,)).fetchone()["count"]
            success = conn.execute("SELECT COUNT(*) AS count FROM queries WHERE user_id = %s AND answer != ''", (user_id,)).fetchone()["count"]
            avg = conn.execute("SELECT AVG(confidence) AS avg FROM queries WHERE user_id = %s", (user_id,)).fetchone()["avg"]
            return {"documents": docs, "questions": questions, "successful_answers": success, "avg_confidence": round(float(avg or 0) * 100, 1)}
    except Exception as exc:
        raise RuntimeError(f"Could not fetch stats: {exc}") from exc


def create_document_outline_table() -> None:
    """Create the document_outline table (idempotent) and apply any pending migrations."""
    try:
        with get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS document_outline (
                    id BIGSERIAL PRIMARY KEY,
                    document_id INTEGER NOT NULL,
                    heading_text TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    position INTEGER NOT NULL,
                    detection_method TEXT NOT NULL DEFAULT 'font'
                );
                CREATE INDEX IF NOT EXISTS idx_document_outline_doc ON document_outline(document_id, position);
                """
            )
            _migrate_document_outline(conn)
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not create document_outline table: {exc}") from exc


def _migrate_chat_session_id(conn: psycopg.Connection) -> None:
    conn.execute("ALTER TABLE queries ADD COLUMN IF NOT EXISTS chat_session_id INTEGER")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_queries_chat_session ON queries(chat_session_id)")


def _migrate_document_outline(conn: psycopg.Connection) -> None:
    conn.execute("ALTER TABLE document_outline ADD COLUMN IF NOT EXISTS detection_method TEXT NOT NULL DEFAULT 'font'")
    conn.execute("ALTER TABLE document_outline ADD COLUMN IF NOT EXISTS detection_source TEXT")
    conn.execute("ALTER TABLE document_outline ADD COLUMN IF NOT EXISTS confidence TEXT NOT NULL DEFAULT 'medium'")


def log_outline_entries(document_id: int, entries: list[dict[str, Any]]) -> None:
    """Insert outline rows for one document. Each entry may include detection_method, detection_source, confidence."""
    try:
        with get_connection() as conn:
            conn.cursor().executemany(
                "INSERT INTO document_outline (document_id, heading_text, page_number, position, detection_method, detection_source, confidence) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                [
                    (
                        document_id,
                        e["heading_text"],
                        e["page_number"],
                        e["position"],
                        e.get("detection_method", "font"),
                        e.get("detection_source"),
                        e.get("confidence", "medium"),
                    )
                    for e in entries
                ],
            )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not log outline entries: {exc}") from exc


def fetch_outline(document_id: int) -> list[dict[str, Any]]:
    """Return outline rows for a document, ordered by position."""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT heading_text, page_number, position, detection_method, detection_source, confidence FROM document_outline WHERE document_id = %s ORDER BY position",
                (document_id,),
            ).fetchall()
            return [dict(row) for row in rows]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch outline: {exc}") from exc


def fetch_document_id_by_filename(user_id: int, filename: str) -> int | None:
    """Return the most recent documents.id for a (user_id, filename), or None."""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id FROM documents WHERE user_id = %s AND filename = %s ORDER BY uploaded_at DESC LIMIT 1",
                (user_id, filename),
            ).fetchone()
            return int(row["id"]) if row else None
    except Exception as exc:
        raise RuntimeError(f"Could not look up document: {exc}") from exc


def fetch_all_section_headers(document_name: str | None = None) -> list[dict[str, Any]]:
    """Return every extracted section/heading entry across ALL documents (or one,
    if document_name is given), grouped and ordered by document then page.
    """
    try:
        with get_connection() as conn:
            if document_name and document_name != "All Documents":
                rows = conn.execute(
                    """SELECT d.filename, o.page_number, o.heading_text
                       FROM document_outline o
                       JOIN documents d ON o.document_id = d.id
                       WHERE d.filename = %s
                       ORDER BY o.page_number ASC""",
                    (document_name,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT d.filename, o.page_number, o.heading_text
                       FROM document_outline o
                       JOIN documents d ON o.document_id = d.id
                       ORDER BY d.filename ASC, o.page_number ASC""",
                ).fetchall()
            return [
                {"document_name": r["filename"], "page_number": r["page_number"], "heading_text": r["heading_text"]}
                for r in rows
            ]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch all section headers: {exc}") from exc


# ---------------------------------------------------------------------------
# Chat sessions
# ---------------------------------------------------------------------------


def create_chat_session(user_id: int, title: str | None = None, document_name: str | None = None) -> int:
    """Insert a new chat session and return its id."""
    try:
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO chat_sessions (user_id, title, is_pinned, created_at, updated_at, document_name) VALUES (%s, %s, 0, %s, %s, %s) RETURNING id",
                (user_id, (title or "New chat").strip() or "New chat", now(), now(), document_name),
            )
            conn.commit()
            return int(cur.fetchone()["id"])
    except Exception as exc:
        raise RuntimeError(f"Could not create chat session: {exc}") from exc


def fetch_chat_sessions(user_id: int) -> list[dict[str, Any]]:
    """Return all chat sessions for a user, pinned first then most-recently-updated."""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, user_id, title, is_pinned, is_archived, document_name, created_at, updated_at FROM chat_sessions WHERE user_id = %s ORDER BY is_pinned DESC, updated_at DESC",
                (user_id,),
            ).fetchall()
            return [dict(row) for row in rows]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch chat sessions: {exc}") from exc


def fetch_chat_session(session_id: int) -> dict[str, Any] | None:
    """Return one chat session row, or None."""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, user_id, title, is_pinned, document_name, created_at, updated_at FROM chat_sessions WHERE id = %s",
                (session_id,),
            ).fetchone()
            return dict(row) if row else None
    except Exception as exc:
        raise RuntimeError(f"Could not fetch chat session: {exc}") from exc


def fetch_chat_messages(session_id: int) -> list[dict[str, Any]]:
    """Return queries belonging to a chat session, oldest first."""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM queries WHERE chat_session_id = %s ORDER BY timestamp ASC, id ASC",
                (session_id,),
            ).fetchall()
            return [dict(row) for row in rows]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch chat messages: {exc}") from exc


def rename_chat_session(session_id: int, title: str) -> None:
    """Update a chat session's title."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE chat_sessions SET title = %s, updated_at = %s WHERE id = %s",
                (title.strip(), now(), session_id),
            )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not rename chat session: {exc}") from exc


def set_chat_archived(session_id: int, archived: bool) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE chat_sessions SET is_archived = %s WHERE id = %s", (int(archived), session_id))
        conn.commit()


def duplicate_chat(session_id: int) -> int:
    with get_connection() as conn:
        chat = conn.execute("SELECT * FROM chat_sessions WHERE id = %s", (session_id,)).fetchone()
        if not chat:
            raise ValueError("Chat not found.")
        new_id = conn.execute(
            "INSERT INTO chat_sessions (user_id, title, is_pinned, created_at, updated_at, document_name) VALUES (%s, %s, 0, %s, %s, %s) RETURNING id",
            (chat["user_id"], chat["title"] + " (copy)", now(), now(), chat["document_name"]),
        ).fetchone()["id"]
        rows = conn.execute("SELECT * FROM queries WHERE chat_session_id = %s ORDER BY id", (session_id,)).fetchall()
        for row in rows:
            query_id = conn.execute(
                "INSERT INTO queries (session_id, user_id, chat_session_id, query, answer, search_mode, confidence, timestamp, diagram_json) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (row["session_id"], row["user_id"], new_id, row["query"], row["answer"], row["search_mode"], row["confidence"], row["timestamp"], row["diagram_json"]),
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO retrievals (query_id, document_name, page_number, chunk, score) SELECT %s, document_name, page_number, chunk, score FROM retrievals WHERE query_id = %s",
                (query_id, row["id"]),
            )
        conn.commit()
        return int(new_id)


def toggle_pin(session_id: int) -> bool:
    """Flip the is_pinned flag and return the new value."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE chat_sessions SET is_pinned = 1 - is_pinned, updated_at = %s WHERE id = %s",
                (now(), session_id),
            )
            conn.commit()
            row = conn.execute("SELECT is_pinned FROM chat_sessions WHERE id = %s", (session_id,)).fetchone()
            return bool(row["is_pinned"]) if row else False
    except Exception as exc:
        raise RuntimeError(f"Could not toggle pin: {exc}") from exc


def bump_chat_session(session_id: int) -> None:
    """Refresh updated_at so the chat sorts to the top of Recent."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE chat_sessions SET updated_at = %s WHERE id = %s",
                (now(), session_id),
            )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not bump chat session: {exc}") from exc


def delete_chat_session(session_id: int) -> None:
    """Cascade-delete a chat session, its queries, retrievals, and feedback."""
    try:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM retrievals WHERE query_id IN (SELECT id FROM queries WHERE chat_session_id = %s)",
                (session_id,),
            )
            conn.execute(
                "DELETE FROM feedback WHERE query_id IN (SELECT id FROM queries WHERE chat_session_id = %s)",
                (session_id,),
            )
            conn.execute("DELETE FROM queries WHERE chat_session_id = %s", (session_id,))
            conn.execute("DELETE FROM chat_sessions WHERE id = %s", (session_id,))
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not delete chat session: {exc}") from exc


# ---------------------------------------------------------------------------
# Query edit / retrieval hydration
# ---------------------------------------------------------------------------


def fetch_query(query_id: int) -> dict[str, Any] | None:
    """Return one query row, or None."""
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, session_id, user_id, chat_session_id, query, answer, search_mode, confidence, timestamp FROM queries WHERE id = %s",
                (query_id,),
            ).fetchone()
            return dict(row) if row else None
    except Exception as exc:
        raise RuntimeError(f"Could not fetch query: {exc}") from exc


def fetch_retrievals(query_id: int) -> list[dict[str, Any]]:
    """Return the retrievals attached to a query."""
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, document_name, page_number, chunk, score FROM retrievals WHERE query_id = %s ORDER BY id",
                (query_id,),
            ).fetchall()
            return [dict(row) for row in rows]
    except Exception as exc:
        raise RuntimeError(f"Could not fetch retrievals: {exc}") from exc


def update_query_in_place(query_id: int, query: str, answer: str, search_mode: str, confidence: float) -> None:
    """Overwrite a query's question/answer/metadata without changing its id or user."""
    try:
        with get_connection() as conn:
            conn.execute(
                "UPDATE queries SET query = %s, answer = %s, search_mode = %s, confidence = %s, diagram_json = NULL WHERE id = %s",
                (query, answer, search_mode, confidence, query_id),
            )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not update query: {exc}") from exc


def replace_query_retrievals(query_id: int, sources: list[dict[str, Any]]) -> None:
    """Delete prior retrievals for a query and insert the new ones in one transaction."""
    try:
        with get_connection() as conn:
            conn.execute("DELETE FROM retrievals WHERE query_id = %s", (query_id,))
            for source in sources:
                conn.execute(
                    "INSERT INTO retrievals (query_id, document_name, page_number, chunk, score) VALUES (%s, %s, %s, %s, %s)",
                    (
                        query_id,
                        source.get("document_name", "Document"),
                        int(source.get("page_number", 1) or 1),
                        source.get("content", ""),
                        float(source.get("score", 0.0) or 0.0),
                    ),
                )
            conn.commit()
    except Exception as exc:
        raise RuntimeError(f"Could not replace retrievals: {exc}") from exc
