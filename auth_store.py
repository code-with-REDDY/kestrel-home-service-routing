from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator


ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = ROOT / "sql" / "auth_schema.sql"
SESSION_LIFETIME = timedelta(days=7)
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_LENGTH = 32
DUMMY_SALT = b"kestrel-dummy-salt"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_LENGTH,
    )


class AuthStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        with self._connection() as connection:
            connection.executescript(schema)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _user(row: sqlite3.Row) -> dict[str, int | str]:
        return {
            "id": row["id"],
            "email": row["email"],
            "display_name": row["display_name"],
            "created_at": row["created_at"],
        }

    def create_user(
        self, email: str, display_name: str, password: str
    ) -> dict[str, int | str]:
        salt = secrets.token_bytes(16)
        digest = _password_digest(password, salt)
        created_at = _timestamp(_utc_now())
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO users (email, display_name, password_hash, password_salt, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (email, display_name, digest.hex(), salt.hex(), created_at),
            )
            row = connection.execute(
                """
                SELECT id, email, display_name, created_at
                FROM users WHERE id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()
        if row is None:
            raise RuntimeError("The new account could not be read back from the database.")
        return self._user(row)

    def authenticate_password(
        self, email: str, password: str
    ) -> dict[str, int | str] | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id, email, display_name, created_at, password_hash, password_salt
                FROM users WHERE email = ? AND is_active = 1
                """,
                (email,),
            ).fetchone()

        if row is None:
            _password_digest(password, DUMMY_SALT)
            return None

        candidate = _password_digest(password, bytes.fromhex(row["password_salt"]))
        if not hmac.compare_digest(candidate.hex(), row["password_hash"]):
            return None
        return self._user(row)

    def create_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        now = _utc_now()
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE expires_at <= ? OR revoked_at IS NOT NULL",
                (_timestamp(now),),
            )
            connection.execute(
                """
                INSERT INTO sessions (user_id, token_hash, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    user_id,
                    hashlib.sha256(token.encode("utf-8")).hexdigest(),
                    _timestamp(now),
                    _timestamp(now + SESSION_LIFETIME),
                ),
            )
        return token

    def get_user_for_session(self, token: str) -> dict[str, int | str] | None:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.email, users.display_name, users.created_at
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ?
                  AND sessions.expires_at > ?
                  AND sessions.revoked_at IS NULL
                  AND users.is_active = 1
                """,
                (token_hash, _timestamp(_utc_now())),
            ).fetchone()
        return self._user(row) if row is not None else None

    def revoke_session(self, token: str) -> None:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._connection() as connection:
            connection.execute(
                "UPDATE sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
                (_timestamp(_utc_now()), token_hash),
            )
