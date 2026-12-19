"""Encrypted storage for Google refresh tokens.

A refresh token is encrypted with Fernet (AES-128-CBC + HMAC) before it is kept, and the
owner's user ID is sealed inside the ciphertext. A record copied to another user's slot
fails to decrypt for that user. Nothing here logs or returns a token. Records are in
memory until the MongoDB week, so a restart disconnects everyone.
"""

from dataclasses import dataclass
import json
from threading import Lock

from cryptography.fernet import Fernet, InvalidToken


@dataclass(frozen=True)
class StoredToken:
    refresh_token: str
    scope: str


class TokenStore:
    def __init__(self, key: str | None) -> None:
        self._fernet: Fernet | None = None
        if key:
            try:
                self._fernet = Fernet(key.encode("ascii"))
            except Exception:
                self._fernet = None  # an invalid key fails closed: Gmail stays unavailable
        self._records: dict[str, bytes] = {}
        self._lock = Lock()

    @property
    def available(self) -> bool:
        return self._fernet is not None

    # Each service ("gmail", "calendar") has its own record, so one can be disconnected alone.
    @staticmethod
    def _slot(user_id: str, service: str) -> str:
        return f"{service}\x00{user_id}"

    def save(self, user_id: str, refresh_token: str, scope: str, service: str = "gmail") -> None:
        if self._fernet is None:
            raise RuntimeError("Token encryption is not configured")
        payload = json.dumps({"user": user_id, "service": service, "refresh_token": refresh_token, "scope": scope})
        with self._lock:
            self._records[self._slot(user_id, service)] = self._fernet.encrypt(payload.encode("utf-8"))

    def get(self, user_id: str, service: str = "gmail") -> StoredToken | None:
        with self._lock:
            blob = self._records.get(self._slot(user_id, service))
        if blob is None or self._fernet is None:
            return None
        try:
            data = json.loads(self._fernet.decrypt(blob))
            if data.get("user") != user_id or data.get("service", "gmail") != service:
                raise InvalidToken
            return StoredToken(str(data["refresh_token"]), str(data.get("scope", "")))
        except Exception:
            self.delete(user_id, service)  # unreadable or foreign record: treat as disconnected
            return None

    def has(self, user_id: str, service: str = "gmail") -> bool:
        with self._lock:
            return self._slot(user_id, service) in self._records

    def delete(self, user_id: str, service: str = "gmail") -> None:
        with self._lock:
            self._records.pop(self._slot(user_id, service), None)
