"""Encrypted storage for Google refresh tokens.

A refresh token is encrypted with Fernet (AES-128-CBC + HMAC) before it is kept, and the
owner's user ID is sealed inside the ciphertext. A record copied to another user's slot
fails to decrypt for that user. Nothing here logs or returns a token. Records are in
memory until the MongoDB week, so a restart disconnects everyone.
"""

from dataclasses import dataclass
import json
import logging
from threading import Lock

from cryptography.fernet import Fernet, InvalidToken


@dataclass(frozen=True)
class StoredToken:
    refresh_token: str
    scope: str
    extra: str = ""  # a small note kept with the token, such as the id of the Nexora tasks calendar


log = logging.getLogger("nexora.tokens")


class TokenStore:
    def __init__(self, key: str | None, backend=None) -> None:
        self._fernet: Fernet | None = None
        if key:
            try:
                self._fernet = Fernet(key.encode("ascii"))
            except Exception:
                self._fernet = None  # an invalid key fails closed: Gmail stays unavailable
        self._records: dict[str, bytes] = {}
        self._absent: set[str] = set()  # slots known to be empty, so a user with no token costs no query
        self._backend = backend
        self._lock = Lock()

    @property
    def available(self) -> bool:
        return self._fernet is not None

    # Each service ("gmail", "calendar") has its own record, so one can be disconnected alone.
    @staticmethod
    def _slot(user_id: str, service: str) -> str:
        return f"{service}\x00{user_id}"

    def save(self, user_id: str, refresh_token: str, scope: str, service: str = "gmail", extra: str = "") -> None:
        if self._fernet is None:
            raise RuntimeError("Token encryption is not configured")
        payload = json.dumps({"user": user_id, "service": service, "refresh_token": refresh_token, "scope": scope,
                              "extra": extra})
        slot = self._slot(user_id, service)
        blob = self._fernet.encrypt(payload.encode("utf-8"))
        with self._lock:
            self._records[slot] = blob
            self._absent.discard(slot)
        if self._backend is not None:
            try:
                self._backend.save_token(slot, blob)
            except Exception as exc:
                log.warning("Token storage failed (%s). It will not survive a restart.", type(exc).__name__)

    def _blob(self, slot: str) -> bytes | None:
        with self._lock:
            blob = self._records.get(slot)
            known_absent = slot in self._absent
        if blob is not None or self._backend is None or known_absent:
            return blob
        try:
            blob = self._backend.load_token(slot)
        except Exception as exc:
            log.warning("Token storage failed (%s). Treating it as not connected.", type(exc).__name__)
            return None  # not remembered as absent: the next call tries again
        with self._lock:
            if blob is None:
                self._absent.add(slot)
            else:
                self._records[slot] = blob
        return blob

    def get(self, user_id: str, service: str = "gmail") -> StoredToken | None:
        blob = self._blob(self._slot(user_id, service))
        if blob is None or self._fernet is None:
            return None
        try:
            data = json.loads(self._fernet.decrypt(blob))
            if data.get("user") != user_id or data.get("service", "gmail") != service:
                raise InvalidToken
            return StoredToken(str(data["refresh_token"]), str(data.get("scope", "")), str(data.get("extra", "")))
        except Exception:
            self.delete(user_id, service)  # unreadable or foreign record: treat as disconnected
            return None

    def has(self, user_id: str, service: str = "gmail") -> bool:
        return self._blob(self._slot(user_id, service)) is not None

    def delete(self, user_id: str, service: str = "gmail") -> None:
        slot = self._slot(user_id, service)
        with self._lock:
            self._records.pop(slot, None)
            self._absent.add(slot)  # even if storage fails below, this run treats it as removed
        if self._backend is not None:
            try:
                self._backend.delete_token(slot)
            except Exception as exc:
                log.warning("Token storage failed (%s). Removal may not have been saved.", type(exc).__name__)
