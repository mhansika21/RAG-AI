from __future__ import annotations

import hashlib
import re
import secrets
from typing import Any

from database import create_session, get_connection, now


def hash_password(password: str, salt: str) -> str:
    """Hash a password with SHA-256 and a unique salt."""
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def signup_user(full_name: str, email: str, password: str) -> tuple[bool, str]:
    """Create a new user account."""
    try:
        full_name = full_name.strip()
        email = email.strip().lower()
        if not full_name or not email or not password:
            return False, "Please fill all signup fields."
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            return False, "Please enter a valid email address."
        if len(password) < 8:
            return False, "Password must contain at least 8 characters."

        salt = secrets.token_hex(16)
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (full_name, email, password_hash, salt, created_at) VALUES (%s, %s, %s, %s, %s)",
                (full_name, email, hash_password(password, salt), salt, now()),
            )
            conn.commit()
        return True, "Account created successfully."
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            return False, "This email is already registered."
        return False, f"Signup failed: {exc}"


def login_user(email: str, password: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate email and password, then create a session."""
    try:
        email = email.strip().lower()
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = %s", (email,)).fetchone()
            if not row:
                return False, "Email is not registered.", None
            user = dict(row)
            if hash_password(password, user["salt"]) != user["password_hash"]:
                return False, "Incorrect password.", None
            conn.execute("UPDATE users SET last_login = %s WHERE id = %s", (now(), user["id"]))
            conn.commit()
        user["session_id"] = create_session(int(user["id"]), user["email"])
        return True, "Login successful.", user
    except Exception as exc:
        return False, f"Login failed: {exc}", None
