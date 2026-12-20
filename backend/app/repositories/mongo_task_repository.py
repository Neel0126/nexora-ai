"""MongoDB task storage. Same behaviour as the in-memory repository.

Only the chosen task and its source sentence are stored, never the full email. Every query
includes the owner's ID, so a task ID alone cannot reach another user's record. A unique
index on (owner, source, message, suggestion) makes confirming the same suggestion twice
save one task, while two different suggestions from one message both persist.
"""

from typing import Any

from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError

from app.models.task import TaskModel

MUTABLE = {"title", "deadline_text", "due_date", "needs_deadline_review", "completed",
           "scheduled_start", "scheduled_end", "calendar_event_id", "category", "urgency", "subtasks"}
# due_date was added later, so older documents may lack it. It is stored but not required.
OPTIONAL_FIELDS = ("due_date", "scheduled_start", "scheduled_end", "calendar_event_id", "category", "urgency",
                   "subtasks")
FIELDS = ("user_id", "title", "source_type", "source_message_id", "suggestion_id", "source_sentence",
          "deadline_text", "needs_deadline_review", "completed", "created_at")

SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", *FIELDS],
        "additionalProperties": False,
        "properties": {
            "_id": {"bsonType": "string"},
            "user_id": {"bsonType": "string", "minLength": 1},
            "title": {"bsonType": "string", "minLength": 1, "maxLength": 300},
            "source_type": {"enum": ["manual", "paste", "email"]},
            "source_message_id": {"bsonType": ["string", "null"], "maxLength": 160},
            "suggestion_id": {"bsonType": ["string", "null"], "maxLength": 160},
            "source_sentence": {"bsonType": ["string", "null"], "maxLength": 20000},
            "deadline_text": {"bsonType": ["string", "null"], "maxLength": 120},
            "due_date": {"bsonType": ["string", "null"], "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
            "scheduled_start": {"bsonType": ["string", "null"], "maxLength": 40},
            "scheduled_end": {"bsonType": ["string", "null"], "maxLength": 40},
            "calendar_event_id": {"bsonType": ["string", "null"], "maxLength": 200},
            "category": {"enum": ["career", "education", "finance", "work", "promotions", "uncertain"]},
            "urgency": {"enum": ["high", "medium", "low", "uncertain"]},
            "subtasks": {"bsonType": "array", "maxItems": 12},
            "needs_deadline_review": {"bsonType": "bool"},
            "completed": {"bsonType": "bool"},
            "created_at": {"bsonType": "date"},
        },
    }
}


def _to_document(task: TaskModel) -> dict[str, Any]:
    document: dict[str, Any] = {name: getattr(task, name) for name in (*FIELDS, *OPTIONAL_FIELDS)}
    document["_id"] = task.id
    document["subtasks"] = list(task.subtasks)
    return document


def _to_task(document: dict[str, Any]) -> TaskModel:
    values = {name: document[name] for name in FIELDS}
    values.update({name: document.get(name) for name in OPTIONAL_FIELDS})
    # Older documents have no labels or steps. They read as "uncertain" and none.
    values["category"] = values["category"] or "uncertain"
    values["urgency"] = values["urgency"] or "uncertain"
    values["subtasks"] = tuple(values["subtasks"] or ())
    return TaskModel(id=document["_id"], **values)


class MongoTaskRepository:
    def __init__(self, uri: str, database: str, timeout_ms: int = 3000, collection: str = "tasks") -> None:
        # tz_aware keeps created_at timezone-aware, like the in-memory repository.
        self._client: MongoClient = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms, tz_aware=True)
        self._database_name = database
        self._tasks: Collection = self._client[database][collection]
        self._collection_name = collection

    @property
    def database(self):
        return self._client[self._database_name]

    def ping(self) -> None:
        self._client.admin.command("ping")

    def ensure_schema(self) -> None:
        """Create the collection with validation and indexes. Safe to run on every start."""
        database = self._client[self._database_name]
        if self._collection_name in database.list_collection_names():
            database.command("collMod", self._collection_name, validator=SCHEMA, validationLevel="strict")
        else:
            database.create_collection(self._collection_name, validator=SCHEMA)
        self._tasks.create_index([("user_id", ASCENDING), ("completed", ASCENDING), ("created_at", DESCENDING)])
        self._tasks.create_index(
            [("user_id", ASCENDING), ("source_type", ASCENDING),
             ("source_message_id", ASCENDING), ("suggestion_id", ASCENDING)],
            unique=True, name="one_task_per_suggestion",
            partialFilterExpression={"suggestion_id": {"$type": "string"}},
        )

    def close(self) -> None:
        self._client.close()

    def list_by_user(self, user_id: str) -> list[TaskModel]:
        return [_to_task(d) for d in self._tasks.find({"user_id": user_id}).sort("created_at", ASCENDING)]

    def get_by_id(self, task_id: str, user_id: str) -> TaskModel | None:
        document = self._tasks.find_one({"_id": task_id, "user_id": user_id})
        return _to_task(document) if document else None

    def save(self, task: TaskModel) -> TaskModel:
        document = _to_document(task)
        if task.suggestion_id is None:
            try:
                self._tasks.insert_one(document)
            except DuplicateKeyError:
                raise ValueError("Task id already exists") from None
            return task
        key = {name: document[name] for name in ("user_id", "source_type", "source_message_id", "suggestion_id")}
        existing = self._upsert(key, document)
        return _to_task(existing)

    def _upsert(self, key: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
        """Insert once. A second or concurrent confirmation returns the task that won."""
        for _ in range(2):
            try:
                return self._tasks.find_one_and_update(
                    key, {"$setOnInsert": document}, upsert=True, return_document=ReturnDocument.AFTER,
                )
            except DuplicateKeyError:
                continue  # another request inserted the same key between our check and insert
        winner = self._tasks.find_one(key)
        if winner is None:
            raise RuntimeError("Could not save the task")
        return winner

    def update(self, task_id: str, user_id: str, changes: dict) -> TaskModel | None:
        if changes.keys() - MUTABLE:
            raise ValueError("Immutable task field")
        document = self._tasks.find_one_and_update(
            {"_id": task_id, "user_id": user_id}, {"$set": changes}, return_document=ReturnDocument.AFTER,
        )
        return _to_task(document) if document else None

    def delete(self, task_id: str, user_id: str) -> bool:
        return self._tasks.delete_one({"_id": task_id, "user_id": user_id}).deleted_count == 1

    def delete_all_for_user(self, user_id: str) -> int:
        return self._tasks.delete_many({"user_id": user_id}).deleted_count
