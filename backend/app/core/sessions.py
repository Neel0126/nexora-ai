"""Server-side sessions. The browser only holds a random, HttpOnly session ID.

Signing out deletes the record, so a copied cookie stops working immediately.
Records live in memory in Week 2; a restart signs everyone out.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import secrets
from threading import Lock

SESSION_COOKIE = "nexora_session"
OAUTH_STATE_COOKIE = "nexora_oauth_state"
PENDING_LOGIN_MINUTES = 10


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


def _now() -> datetime:
    return datetime.now(UTC)


class SessionStore:
    def __init__(self, ttl_hours: float = 8) -> None:
        self._ttl = timedelta(hours=max(ttl_hours, 0.05))
        self._sessions: dict[str, Session] = {}
        self._pending: dict[str, PendingLogin] = {}
        self._lock = Lock()

    def create(self, user_id: str, email: str, name: str, provider: str) -> Session:
        session = Session(secrets.token_urlsafe(32), user_id, email, name, provider, _now() + self._ttl)
        with self._lock:
            self._purge()
            self._sessions[session.id] = session
        return session

    def get(self, session_id: str | None) -> Session | None:
        if not session_id:
            return None
        with self._lock:
            session = self._sessions.get(session_id)
            if session and session.expires_at <= _now():
                del self._sessions[session_id]
                return None
            return session

    def delete(self, session_id: str | None) -> None:
        if session_id:
            with self._lock:
                self._sessions.pop(session_id, None)

    def delete_user(self, user_id: str) -> int:
        """End every session of one user (used when they delete their data)."""
        with self._lock:
            ids = [sid for sid, session in self._sessions.items() if session.user_id == user_id]
            for sid in ids:
                del self._sessions[sid]
            return len(ids)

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
