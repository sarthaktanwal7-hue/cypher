"""Email sign-up, log-in, and cookie sessions for Cypher.

Accounts and sessions live in the same SQLite file as analyses. Passwords are
hashed with PBKDF2-HMAC-SHA256 and a per-user salt. Session tokens are random;
only their SHA-256 hashes are stored.
"""

import datetime as dt
import hashlib
import hmac
import re
import secrets
import sqlite3
from typing import Any, Dict, Optional

from app import cypher_db as db

COOKIE_NAME = "cypher_session"
SESSION_DAYS = 30
PBKDF2_ITERATIONS = 600_000
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 200
RESET_CODE_MINUTES = 15
RESET_MAX_ATTEMPTS = 5
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _iso(value: dt.datetime) -> str:
    return value.isoformat(timespec="seconds")


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def validate_credentials(email: str, password: str) -> str:
    normalized = normalize_email(email)
    if not normalized:
        raise AuthError("Enter your email address.")
    if len(normalized) > 254 or not EMAIL_RE.match(normalized):
        raise AuthError("Enter a valid email address.")
    if not password:
        raise AuthError("Enter a password.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError("The password must be at least %d characters." % MIN_PASSWORD_LENGTH)
    if len(password) > MAX_PASSWORD_LENGTH:
        raise AuthError("The password must be at most %d characters." % MAX_PASSWORD_LENGTH)
    return normalized


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2_sha256$%d$%s$%s" % (iterations, salt.hex(), digest.hex())


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _public_user(row: sqlite3.Row) -> Dict[str, Any]:
    return {"id": row["id"], "email": row["email"], "created_at": row["created_at"]}


def signup(email: str, password: str, db_path=None) -> Dict[str, Any]:
    normalized = validate_credentials(email, password)
    password_hash = hash_password(password)
    created_at = _iso(_now())
    connection = db.connect(db_path)
    try:
        connection.execute(
            "INSERT INTO users(email, password_hash, created_at) VALUES(?, ?, ?)",
            (normalized, password_hash, created_at),
        )
        connection.commit()
        row = connection.execute("SELECT * FROM users WHERE email=?", (normalized,)).fetchone()
    except sqlite3.IntegrityError:
        raise AuthError("An account with this email already exists.", 409)
    finally:
        connection.close()
    return _public_user(row)


def login(email: str, password: str, db_path=None) -> Dict[str, Any]:
    normalized = normalize_email(email)
    if not normalized or not password:
        raise AuthError("Email or password is incorrect.", 401)
    connection = db.connect(db_path)
    try:
        row = connection.execute("SELECT * FROM users WHERE email=?", (normalized,)).fetchone()
    finally:
        connection.close()
    if not row or not verify_password(password, row["password_hash"]):
        raise AuthError("Email or password is incorrect.", 401)
    return _public_user(row)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id: int, db_path=None) -> str:
    token = secrets.token_urlsafe(32)
    now = _now()
    expires = now + dt.timedelta(days=SESSION_DAYS)
    connection = db.connect(db_path)
    try:
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (_iso(now),))
        connection.execute(
            "INSERT INTO sessions(token_hash, user_id, created_at, expires_at) VALUES(?, ?, ?, ?)",
            (_token_hash(token), user_id, _iso(now), _iso(expires)),
        )
        connection.commit()
    finally:
        connection.close()
    return token


def user_for_token(token: Optional[str], db_path=None) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    connection = db.connect(db_path)
    try:
        row = connection.execute(
            """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token_hash=? AND s.expires_at > ?""",
            (_token_hash(token), _iso(_now())),
        ).fetchone()
    finally:
        connection.close()
    return _public_user(row) if row else None


def delete_session(token: Optional[str], db_path=None) -> None:
    if not token:
        return
    connection = db.connect(db_path)
    try:
        connection.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))
        connection.commit()
    finally:
        connection.close()


def session_max_age() -> int:
    return SESSION_DAYS * 24 * 60 * 60


def _reset_code_hash(email: str, code: str) -> str:
    return hashlib.sha256(("reset:%s:%s" % (email, code)).encode("utf-8")).hexdigest()


def create_reset_code(email: str, db_path=None) -> Optional[str]:
    """Return a fresh 6-digit reset code when the email has an account, else None."""
    normalized = normalize_email(email)
    if not normalized:
        return None
    connection = db.connect(db_path)
    try:
        user = connection.execute("SELECT id FROM users WHERE email=?", (normalized,)).fetchone()
        if not user:
            return None
        now = _now()
        code = "%06d" % secrets.randbelow(1_000_000)
        connection.execute("DELETE FROM password_resets WHERE expires_at <= ?", (_iso(now),))
        connection.execute(
            """INSERT INTO password_resets(email, code_hash, created_at, expires_at, attempts)
               VALUES(?, ?, ?, ?, 0)
               ON CONFLICT(email) DO UPDATE SET
                 code_hash=excluded.code_hash, created_at=excluded.created_at,
                 expires_at=excluded.expires_at, attempts=0""",
            (
                normalized,
                _reset_code_hash(normalized, code),
                _iso(now),
                _iso(now + dt.timedelta(minutes=RESET_CODE_MINUTES)),
            ),
        )
        connection.commit()
        return code
    finally:
        connection.close()


def reset_password(email: str, code: str, password: str, db_path=None) -> Dict[str, Any]:
    """Set a new password when the reset code matches. Ends all old sessions."""
    normalized = normalize_email(email)
    code = (code or "").strip()
    if not normalized:
        raise AuthError("Enter your email address.")
    if not code:
        raise AuthError("Enter the reset code.")
    if not password:
        raise AuthError("Enter a new password.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError("The password must be at least %d characters." % MIN_PASSWORD_LENGTH)
    if len(password) > MAX_PASSWORD_LENGTH:
        raise AuthError("The password must be at most %d characters." % MAX_PASSWORD_LENGTH)
    bad_code = AuthError("The reset code is not correct or has expired. Request a new code.")
    connection = db.connect(db_path)
    try:
        row = connection.execute("SELECT * FROM password_resets WHERE email=?", (normalized,)).fetchone()
        if not row or row["expires_at"] <= _iso(_now()) or row["attempts"] >= RESET_MAX_ATTEMPTS:
            raise bad_code
        if not hmac.compare_digest(row["code_hash"], _reset_code_hash(normalized, code)):
            connection.execute(
                "UPDATE password_resets SET attempts = attempts + 1 WHERE email=?", (normalized,)
            )
            connection.commit()
            raise bad_code
        user = connection.execute("SELECT * FROM users WHERE email=?", (normalized,)).fetchone()
        if not user:
            raise bad_code
        connection.execute(
            "UPDATE users SET password_hash=? WHERE id=?", (hash_password(password), user["id"])
        )
        connection.execute("DELETE FROM password_resets WHERE email=?", (normalized,))
        connection.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
        connection.commit()
        return _public_user(user)
    finally:
        connection.close()
