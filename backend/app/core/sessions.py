"""Server-side sessions. The browser only holds a random, HttpOnly session ID.

Signing out deletes the record, so a copied cookie stops working immediately.
Records live in memory. When MongoDB is the storage they are also saved (as a hash of the ID),
so a restart does not sign everyone out.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging
import secrets
from threading import Lock

SESSION_COOKIE = "nexora_session"
OAUTH_STATE_COOKIE = "nexora_oauth_state"
PENDING_LOGIN_MINUTES = 10


log = logging.getLogger("nexora.sessions")


@dataclass(frozen=True)
class Session:
    id: str
    user_id: str
    email: str
    name: str
    provider: str
    expires_at: datetime


@dataclass(frozen=True)
class PendingLogin:
    state: str
    code_verifier: str
    nonce: str
    expires_at: datetime
    purpose: str = "login"  # "login" or "gmail" (connect Gmail for an already signed-in user)
    user_id: str | None = None


class _BackendFailed(Exception):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


class SessionStore:
    """Sessions live in memory. With a backend (MongoDB) they also survive a restart.

    A backend failure never grants access: a session that cannot be loaded is simply absent.
    A session whose removal could not be saved is remembered as revoked for this run.
    """

    def __init__(self, ttl_hours: float = 8, backend=None) -> None:
        self._ttl = timedelta(hours=max(ttl_hours, 0.05))
        self._sessions: dict[str, Session] = {}
        self._pending: dict[str, PendingLogin] = {}
        self._revoked: set[str] = set()
        self._backend = backend
        self._lock = Lock()

    def _try(self, action, *args):
        if self._backend is None:
            return None
        try:
            return action(*args)
        except Exception as exc:
            log.warning("Session storage failed (%s). Continuing in memory.", type(exc).__name__)
            raise _BackendFailed from None

    def create(self, user_id: str, email: str, name: str, provider: str) -> Session:
        session = Session(secrets.token_urlsafe(32), user_id, email, name, provider, _now() + self._ttl)
        with self._lock:
            self._purge()
            self._sessions[session.id] = session
        try:
            self._try(self._backend.save_session, session) if self._backend else None
        except _BackendFailed:
            pass  # still signed in, but this session will not survive a restart
        return session

    def get(self, session_id: str | None) -> Session | None:
        if not session_id:
            return None
        with self._lock:
            if session_id in self._revoked:
                return None
            session = self._sessions.get(session_id)
            if session and session.expires_at <= _now():
                del self._sessions[session_id]
                return None
        if session is None and self._backend is not None:
            try:
                session = self._try(self._backend.load_session, session_id)
            except _BackendFailed:
                return None
            if session is not None:
                with self._lock:
                    self._sessions[session_id] = session
        return session

    def delete(self, session_id: str | None) -> None:
        if not session_id:
            return
        with self._lock:
            self._sessions.pop(session_id, None)
        try:
            self._try(self._backend.delete_session, session_id) if self._backend else None
        except _BackendFailed:
            with self._lock:
                self._revoked.add(session_id)  # keep it dead for this run even though storage failed

    def delete_user(self, user_id: str) -> int:
        """End every session of one user (used when they delete their data)."""
        with self._lock:
            ids = [sid for sid, session in self._sessions.items() if session.user_id == user_id]
            for sid in ids:
                del self._sessions[sid]
                self._revoked.add(sid)
        removed = len(ids)
        if self._backend is not None:
            try:
                removed = max(removed, self._try(self._backend.delete_user_sessions, user_id) or 0)
            except _BackendFailed:
                pass
        return removed

    def start_login(self, purpose: str = "login", user_id: str | None = None) -> PendingLogin:
        pending = PendingLogin(
            purpose=purpose, user_id=user_id,
            state=secrets.token_urlsafe(32),
            code_verifier=secrets.token_urlsafe(64),
            nonce=secrets.token_urlsafe(24),
            expires_at=_now() + timedelta(minutes=PENDING_LOGIN_MINUTES),
        )
        with self._lock:
            self._purge()
            self._pending[pending.state] = pending
        return pending

    def finish_login(self, state: str | None) -> PendingLogin | None:
        """Each state value can be used once."""
        if not state:
            return None
        with self._lock:
            pending = self._pending.pop(state, None)
        if pending and pending.expires_at > _now():
            return pending
        return None

    def _purge(self) -> None:
        now = _now()
        for key in [k for k, v in self._sessions.items() if v.expires_at <= now]:
            del self._sessions[key]
        for key in [k for k, v in self._pending.items() if v.expires_at <= now]:
            del self._pending[key]
