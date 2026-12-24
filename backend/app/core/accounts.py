"""Private local accounts and server-side sessions for the project workspace."""

import hashlib
import logging
import secrets
import shutil
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg import errors, sql
from pydantic import BaseModel, Field, SecretStr

from app.core.config import get_settings
from app.core.db import Connection, connect, member_dir, member_schema, workspace
from app.core.migrate import ADVISORY_LOCK_ID, migrate_schema

router = APIRouter(prefix="/auth", tags=["accounts"])
COOKIE = "pm_session"
TTL = 12 * 60 * 60
Password = Annotated[SecretStr, Field(min_length=8, max_length=128)]


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_.@-]{3,80}$")
    password: Password


class Setup(Credentials):
    setup_key: Password


class PasswordChange(BaseModel):
    current: SecretStr
    password: Password


class Session(BaseModel):
    user_id: UUID
    username: str
    is_admin: bool
    session_id: UUID
    expires_at: int


def _migrate_user(conn: Connection, user_id: UUID) -> None:
    files = sorted(get_settings().migrations_dir.glob("*.sql"))
    migrate_schema(conn, member_schema(user_id), files)


def _remove_member_files(conn: Connection, user_id: UUID) -> bool:
    """Only clean a committed deletion. Never accept a client-supplied path."""
    pending = conn.execute(
        "SELECT 1 FROM pm_auth.pending_file_deletions WHERE user_id=%s FOR UPDATE", (user_id,)
    ).fetchone()
    if not pending:
        return True
    path = member_dir(user_id)
    try:
        if path.parent.is_symlink() or path.is_symlink() or path.resolve() != (
            get_settings().data_dir.resolve() / "workspaces" / member_schema(user_id)
        ):
            raise OSError("Unexpected workspace path")
        if path.exists():
            shutil.rmtree(path)
    except OSError:
        logging.getLogger("uvicorn.error").exception("Failed to clean up workspace %s", user_id)
        return False
    conn.execute("DELETE FROM pm_auth.pending_file_deletions WHERE user_id=%s", (user_id,))
    return True


def initialize_accounts() -> None:
    with connect(accounts=True) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (ADVISORY_LOCK_ID,))
        conn.execute("""
            CREATE SCHEMA IF NOT EXISTS pm_auth;
            REVOKE ALL ON SCHEMA pm_auth FROM PUBLIC;
            CREATE TABLE IF NOT EXISTS pm_auth.users (
                user_id uuid PRIMARY KEY,
                username text UNIQUE NOT NULL,
                password_hash bytea NOT NULL,
                is_admin boolean NOT NULL DEFAULT false,
                active boolean NOT NULL DEFAULT true,
                failed integer NOT NULL DEFAULT 0,
                last_failure timestamptz,
                created_at timestamptz NOT NULL DEFAULT now(),
                CHECK (active OR NOT is_admin)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS single_admin ON pm_auth.users (is_admin) WHERE is_admin;
            CREATE TABLE IF NOT EXISTS pm_auth.setup_code (
                singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
                code_hash bytea NOT NULL,
                expires_at timestamptz NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pm_auth.sessions (
                token_hash bytea PRIMARY KEY,
                session_id uuid NOT NULL UNIQUE,
                user_id uuid NOT NULL REFERENCES pm_auth.users ON DELETE CASCADE,
                expires_at timestamptz NOT NULL
            );
            CREATE INDEX IF NOT EXISTS pm_sessions_user_idx ON pm_auth.sessions (user_id);
            CREATE TABLE IF NOT EXISTS pm_auth.project_chats (
                user_id uuid NOT NULL REFERENCES pm_auth.users ON DELETE CASCADE,
                project_id text NOT NULL,
                project_created_at timestamptz NOT NULL,
                chat_id uuid NOT NULL,
                chat_name text NOT NULL,
                webhook text NOT NULL,
                last_attempt timestamptz,
                accepted boolean,
                PRIMARY KEY (user_id, project_id)
            );
            CREATE TABLE IF NOT EXISTS pm_auth.teams_templates (
                user_id uuid PRIMARY KEY REFERENCES pm_auth.users ON DELETE CASCADE,
                template text NOT NULL
            );
            ALTER TABLE pm_auth.teams_templates
                ADD COLUMN IF NOT EXISTS people jsonb NOT NULL DEFAULT '[]'::jsonb;
            CREATE UNIQUE INDEX IF NOT EXISTS pm_chat_id ON pm_auth.project_chats (chat_id);
            CREATE TABLE IF NOT EXISTS pm_auth.teams_messages (
                chat_id uuid NOT NULL REFERENCES pm_auth.project_chats(chat_id)
                    ON DELETE CASCADE,
                submission_id bigint NOT NULL,
                conversation_id text,
                message_id text,
                original_text text,
                version uuid NOT NULL,
                PRIMARY KEY (chat_id, submission_id),
                UNIQUE (chat_id, conversation_id, message_id)
            );
            ALTER TABLE pm_auth.teams_messages
                ADD COLUMN IF NOT EXISTS last_snapshot jsonb;
            CREATE TABLE IF NOT EXISTS pm_auth.pending_file_deletions (user_id uuid PRIMARY KEY);
        """)
        users = conn.execute("SELECT user_id FROM pm_auth.users WHERE NOT is_admin").fetchall()
        for user in users:
            _migrate_user(conn, user["user_id"])
        for row in conn.execute("SELECT user_id FROM pm_auth.pending_file_deletions").fetchall():
            _remove_member_files(conn, row["user_id"])


def _password_hash(password: SecretStr, salt: bytes | None = None) -> bytes:
    salt = salt or secrets.token_bytes(16)
    return salt + hashlib.scrypt(
        password.get_secret_value().encode(), salt=salt, n=32768, r=8, p=3, dklen=32, maxmem=67108864
    )


def _cookie_hash(request: Request) -> bytes:
    return hashlib.sha256(request.cookies.get(COOKIE, "").encode()).digest()


def _session(conn: Connection, request: Request) -> Session | None:
    row = conn.execute(
        """SELECT u.user_id, u.username, u.is_admin, s.session_id,
                  floor(extract(epoch FROM s.expires_at))::bigint AS expires_at
           FROM pm_auth.sessions s JOIN pm_auth.users u USING (user_id)
           WHERE s.token_hash = %s AND u.active AND s.expires_at > now()""",
        (_cookie_hash(request),),
    ).fetchone()
    return Session(**row) if row else None


def current_user(request: Request) -> Session:
    with connect(accounts=True) as conn:
        user = _session(conn, request)
    # A tab from a previous login must not be able to submit changes as a new user.
    if not user or request.headers.get("x-workspace-session") != str(user.session_id):
        raise HTTPException(401, "Please sign in again.")
    return user


SignedIn = Annotated[Session, Depends(current_user)]


def require_admin(user: SignedIn) -> None:
    if not user.is_admin:
        raise HTTPException(403, "Only the administrator can manage users.")


async def enter_workspace(user: SignedIn) -> AsyncIterator[None]:
    token = workspace.set("public" if user.is_admin else user.user_id)
    try:
        yield
    finally:
        workspace.reset(token)


def _new_session(conn: Connection, request: Request, response: Response, user_id: UUID) -> None:
    token = secrets.token_urlsafe(32)
    conn.execute(
        "DELETE FROM pm_auth.sessions WHERE expires_at <= now() OR token_hash = %s",
        (_cookie_hash(request),),
    )
    conn.execute(
        """INSERT INTO pm_auth.sessions (token_hash, session_id, user_id, expires_at)
           VALUES (%s, %s, %s, now() + %s * interval '1 second')""",
        (hashlib.sha256(token.encode()).digest(), uuid4(), user_id, TTL),
    )
    response.set_cookie(
        COOKIE, token, max_age=TTL, httponly=True, samesite="strict", path="/api",
        secure=get_settings().secure_cookies or request.url.scheme == "https",
    )


def _add_user(conn: Connection, data: Credentials, *, admin: bool = False) -> UUID:
    user_id = uuid4()
    row = conn.execute(
        """INSERT INTO pm_auth.users (user_id, username, password_hash, is_admin)
           VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING user_id""",
        (user_id, data.username.lower(), _password_hash(data.password), admin),
    ).fetchone()
    if not row:
        raise HTTPException(409, "This username or administrator already exists.")
    if not admin:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(member_schema(user_id))))
        _migrate_user(conn, user_id)
    return user_id


@router.get("/session")
def session(request: Request) -> dict:
    with connect(accounts=True) as conn:
        user = _session(conn, request)
        setup = not user and not conn.execute("SELECT 1 FROM pm_auth.users WHERE is_admin").fetchone()
        return {"user": user, "setup": setup, "local_setup": setup and get_settings().local_admin_setup}


@router.post("/setup", status_code=204)
def setup(data: Setup, request: Request, response: Response) -> None:
    settings = get_settings()
    if settings.local_admin_setup:
        # The loopback-only Docker port restricts access. A user-chosen code is
        # consumed at setup and is not an authentication factor or recovery key.
        host = request.headers.get("host", "").lower()
        if host not in {"localhost:8080", "127.0.0.1:8080"} or request.headers.get("origin") != f"http://{host}":
            raise HTTPException(403, "Open http://localhost:8080/login on this computer to set up the administrator.")
    with connect(accounts=True) as conn:
        if conn.execute("SELECT 1 FROM pm_auth.users WHERE is_admin").fetchone():
            raise HTTPException(409, "Administrator already set up.")
        if not settings.local_admin_setup:
            key = settings.admin_setup_key.get_secret_value()
            supplied = data.setup_key.get_secret_value().encode()
            if key:
                valid = len(key) >= 8 and secrets.compare_digest(key.encode(), supplied)
            else:
                # A database owner can provision a random, single-use code out of band.
                row = conn.execute(
                    "SELECT code_hash FROM pm_auth.setup_code WHERE expires_at > now()"
                ).fetchone()
                valid = row and secrets.compare_digest(bytes(row["code_hash"]), hashlib.sha256(supplied).digest())
            if not valid:
                raise HTTPException(403, "Invalid setup code.")
        _new_session(conn, request, response, _add_user(conn, data, admin=True))
        conn.execute("DELETE FROM pm_auth.setup_code")


def _verify(conn: Connection, username: str, password: SecretStr) -> UUID:
    row = conn.execute(
        """SELECT user_id, password_hash, failed, last_failure > now() - interval '5 minutes' AS recent
           FROM pm_auth.users WHERE username = %s AND active FOR UPDATE""",
        (username.lower(),),
    ).fetchone()
    if row and row["recent"] and row["failed"] >= 5:
        raise HTTPException(429, "Too many attempts. Try again in five minutes.")
    saved = bytes(row["password_hash"]) if row else bytes(48)
    valid = secrets.compare_digest(saved, _password_hash(password, saved[:16]))
    if row and valid:
        conn.execute("UPDATE pm_auth.users SET failed=0 WHERE user_id=%s", (row["user_id"],))
        return row["user_id"]
    if row:
        conn.execute(
            "UPDATE pm_auth.users SET failed=%s, last_failure=now() WHERE user_id=%s",
            (row["failed"] + 1 if row["recent"] else 1, row["user_id"]),
        )
        conn.commit()  # Keep the failed attempt even though the request fails.
    raise HTTPException(401, "Incorrect username or password.")


@router.post("/login", status_code=204)
def login(data: Credentials, request: Request, response: Response) -> None:
    with connect(accounts=True) as conn:
        user_id = _verify(conn, data.username, data.password)
        _new_session(conn, request, response, user_id)


@router.post("/logout", status_code=204)
def logout(user: SignedIn, response: Response) -> None:
    with connect(accounts=True) as conn:
        conn.execute("DELETE FROM pm_auth.sessions WHERE session_id=%s", (user.session_id,))
    response.delete_cookie(COOKIE, path="/api")


@router.post("/password", status_code=204)
def change_password(data: PasswordChange, user: SignedIn, request: Request, response: Response) -> None:
    with connect(accounts=True) as conn:
        _verify(conn, user.username, data.current)
        conn.execute("UPDATE pm_auth.users SET password_hash=%s WHERE user_id=%s",
                     (_password_hash(data.password), user.user_id))
        conn.execute("DELETE FROM pm_auth.sessions WHERE user_id=%s", (user.user_id,))
        _new_session(conn, request, response, user.user_id)


@router.get("/users", dependencies=[Depends(require_admin)])
def list_users() -> list[dict]:
    with connect(accounts=True) as conn:
        return conn.execute(
            "SELECT user_id, username, active FROM pm_auth.users WHERE NOT is_admin ORDER BY username"
        ).fetchall()


@router.post("/users", status_code=201, dependencies=[Depends(require_admin)])
def create_user(data: Credentials) -> dict:
    with connect(accounts=True) as conn:
        return {"user_id": _add_user(conn, data), "username": data.username.lower()}


class Access(BaseModel):
    active: bool


@router.patch("/users/{user_id}", status_code=204, dependencies=[Depends(require_admin)])
def set_access(user_id: UUID, data: Access) -> None:
    with connect(accounts=True) as conn:
        changed = conn.execute(
            "UPDATE pm_auth.users SET active=%s WHERE user_id=%s AND NOT is_admin RETURNING user_id",
            (data.active, user_id),
        ).fetchone()
        if not changed:
            raise HTTPException(404, "User not found.")
        if not data.active:
            conn.execute("DELETE FROM pm_auth.sessions WHERE user_id=%s", (user_id,))


class DeleteMember(BaseModel):
    username: str = Field(min_length=3, max_length=80)


@router.delete("/users/{user_id}", dependencies=[Depends(require_admin)])
def delete_member(user_id: UUID, data: DeleteMember) -> dict[str, bool]:
    with connect(accounts=True) as conn:
        try:
            row = conn.execute(
                "SELECT username FROM pm_auth.users WHERE user_id=%s AND NOT is_admin FOR UPDATE NOWAIT",
                (user_id,),
            ).fetchone()
        except errors.LockNotAvailable:
            raise HTTPException(409, "This workspace is busy. Try again in a moment.") from None
        if not row:
            raise HTTPException(404, "User not found.")
        if data.username != row["username"]:
            raise HTTPException(409, "The username does not match.")
        # The private schema and user (including sessions) disappear in one transaction.
        conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(member_schema(user_id))))
        conn.execute("DELETE FROM pm_auth.users WHERE user_id=%s AND NOT is_admin", (user_id,))
        conn.execute("INSERT INTO pm_auth.pending_file_deletions (user_id) VALUES (%s)", (user_id,))
        conn.commit()
        return {"files_deleted": _remove_member_files(conn, user_id)}
