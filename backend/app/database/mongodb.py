"""Choose where confirmed tasks are stored and report it.

MONGODB_URI set: tasks are saved in MongoDB. If it cannot be reached in development the app
falls back to memory and says so in /health (tasks are then lost on restart). Outside
development an unreachable database stops the app instead of silently losing data.
"""

import logging

from app.core.config import Settings
from app.database.state_store import MongoStateStore
from app.repositories.mongo_task_repository import MongoTaskRepository
from app.repositories.task_repository import InMemoryTaskRepository, TaskRepository

log = logging.getLogger("nexora.storage")


def build_task_repository(settings: Settings) -> tuple[TaskRepository, dict[str, str]]:
    """Returns the repository and a status dict for /health. Never includes the URI."""
    memory = {"driver": "in-memory", "configured_db": settings.mongodb_db}
    if not settings.mongodb_uri:
        return InMemoryTaskRepository(), memory
    try:
        repository = MongoTaskRepository(settings.mongodb_uri, settings.mongodb_db)
        repository.ping()
        repository.ensure_schema()
        return repository, {"driver": "mongodb", "configured_db": settings.mongodb_db}
    except Exception as exc:
        if not settings.is_development:
            raise RuntimeError("MongoDB is configured but unavailable") from None
        log.warning("MongoDB unavailable (%s). Tasks will be kept in memory and lost on restart.",
                    type(exc).__name__)
        return InMemoryTaskRepository(), {**memory, "driver": "in-memory-fallback",
                                           "warning": "MongoDB unavailable; tasks are lost on restart"}


def build_state_store(repository: TaskRepository) -> MongoStateStore | None:
    """Sessions and tokens persist only when tasks are really in MongoDB. Otherwise everything is memory."""
    if not isinstance(repository, MongoTaskRepository):
        return None
    try:
        return MongoStateStore.from_database(repository.database)
    except Exception as exc:
        log.warning("Could not prepare session storage (%s). Sessions stay in memory.", type(exc).__name__)
        return None
