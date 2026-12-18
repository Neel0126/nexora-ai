"""Security helpers for token protection and session validation."""

import hashlib
import hmac
import secrets


def generate_state_token() -> str:
    """Generate a cryptographically secure OAuth state token."""
    return secrets.token_urlsafe(32)


def sign_value(value: str, secret: str) -> str:
    """Return an HMAC-SHA256 signature for an arbitrary string."""
    return hmac.new(secret.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_signature(value: str, signature: str, secret: str) -> bool:
    """Constant-time verification of an HMAC-SHA256 signature."""
    expected = sign_value(value, secret)
    return hmac.compare_digest(expected, signature)
