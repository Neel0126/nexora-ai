"""MongoDB client placeholder for user-scoped task persistence."""

from app.core.config import Settings


def get_database_status(settings: Settings) -> dict[str, str]:
    """Return configured database metadata without opening an external socket."""
    return {
        "driver": "in-memory-fallback",
        "configured_db": settings.mongodb_db,
    }
