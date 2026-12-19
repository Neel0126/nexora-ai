"""Sessions and encrypted provider tokens kept in MongoDB so a restart does not sign everyone out.

Only a SHA-256 of each session ID is stored, never the cookie value itself, so a copy of the
database cannot be used to sign in. Tokens are stored exactly as the TokenStore encrypts them
(Fernet, with the owner and service sealed inside). Every call may fail. The in-memory stores
treat a failure as "not stored" and keep working, and never as a reason to allow access.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256

from pymongo.collection import Collection
from pymongo.database import Database

from app.core.sessions import Session


def session_key(session_id: str) -> str:
    return sha256(session_id.encode("utf-8")).hexdigest()


@dataclass
class MongoStateStore:
    sessions: Collection
    tokens: Collection

    @classmethod
    def from_database(cls, database: Database) -> "MongoStateStore":
        store = cls(database["sessions"], database["provider_tokens"])
        # Mongo removes expired sessions on its own. The app also checks expires_at on every read.
        store.sessions.create_index("expires_at", expireAfterSeconds=0)
        store.sessions.create_index("user_id")
        return store

    # ---- sessions
    def save_session(self, session: Session) -> None:
        self.sessions.replace_one({"_id": session_key(session.id)}, {
            "_id": session_key(session.id), "user_id": session.user_id, "email": session.email,
            "name": session.name, "provider": session.provider, "expires_at": session.expires_at,
        }, upsert=True)

    def load_session(self, session_id: str) -> Session | None:
        doc = self.sessions.find_one({"_id": session_key(session_id)})
        if not doc:
            return None
        expires = doc["expires_at"]
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= datetime.now(UTC):
            return None
        return Session(session_id, doc["user_id"], doc["email"], doc["name"], doc["provider"], expires)

    def delete_session(self, session_id: str) -> None:
        self.sessions.delete_one({"_id": session_key(session_id)})

    def delete_user_sessions(self, user_id: str) -> int:
        return self.sessions.delete_many({"user_id": user_id}).deleted_count

    # ---- tokens (ciphertext only)
    def save_token(self, slot: str, blob: bytes) -> None:
        self.tokens.replace_one({"_id": slot}, {"_id": slot, "blob": blob}, upsert=True)

    def load_token(self, slot: str) -> bytes | None:
        doc = self.tokens.find_one({"_id": slot})
        return bytes(doc["blob"]) if doc else None

    def delete_token(self, slot: str) -> None:
        self.tokens.delete_one({"_id": slot})
