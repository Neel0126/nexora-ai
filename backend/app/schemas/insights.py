"""Labels and steps shared by tasks, reviews and the plan."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Category = Literal["career", "education", "finance", "work", "promotions", "uncertain"]
Urgency = Literal["high", "medium", "low", "uncertain"]
CATEGORIES = ("career", "education", "finance", "work", "promotions", "uncertain")
URGENCIES = ("high", "medium", "low", "uncertain")

MAX_SUBTASKS = 12


class Subtask(BaseModel):
    """One ordered step of a task. depends_on lists earlier steps that must be done first."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=20, pattern=r"^[a-z0-9_-]+$")
    title: str = Field(min_length=1, max_length=200)
    effort_minutes: int = Field(ge=5, le=480)
    depends_on: list[str] = Field(default_factory=list, max_length=MAX_SUBTASKS)
    done: bool = False


def check_subtasks(steps: list[Subtask]) -> list[Subtask]:
    """Unique ids, and every dependency names a step that comes earlier in the list."""
    seen: set[str] = set()
    for step in steps:
        if step.id in seen:
            raise ValueError("Duplicate step id")
        if any(dep not in seen or dep == step.id for dep in step.depends_on):
            raise ValueError("A step can depend only on an earlier step")
        seen.add(step.id)
    return steps


class SubtaskSelection(BaseModel):
    """Which suggested steps to keep. Unknown fields are refused."""

    model_config = ConfigDict(extra="forbid")

    selected: list[str] = Field(max_length=MAX_SUBTASKS)

    @model_validator(mode="after")
    def unique(self) -> "SubtaskSelection":
        if len(set(self.selected)) != len(self.selected):
            raise ValueError("Duplicate step id")
        return self


class SubtaskSuggestion(BaseModel):
    steps: list[Subtask]
    total_minutes: int
