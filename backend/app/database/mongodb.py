"""MongoDB client placeholder for user-scoped task persistence."""

from app.core.config import get_settings


def get_database_status() -> dict[str, str]:
    """Return configured database metadata without opening an external socket."""
    settings = get_settings()
    return {
        "driver": "in-memory-fallback",
        "configured_db": settings.mongodb_db,
    }
