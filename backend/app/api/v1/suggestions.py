"""Reject a suggestion, or take the rejection back.

A rejection is remembered for this person only, so the suggestion stays out of the way when the same email is
opened again and a rejected task never reaches the day's plan. It stores the suggestion's identity and a short
title, never the email or the source sentence.
"""

from typing import Literal

from fastapi import APIRouter, Depends, Request

from app.core.dependencies import CurrentUser, get_task_service
from app.schemas.email import SourceId, StrictInput, Title
from app.services.task_service import TaskService

router = APIRouter()


class SuggestionRef(StrictInput):
    source_type: Literal["paste", "email"]
    source_message_id: SourceId
    suggestion_id: SourceId
    title: Title


@router.post("/reject")
def reject(ref: SuggestionRef, request: Request, user: CurrentUser,
           tasks: TaskService = Depends(get_task_service)) -> dict[str, object]:
    request.app.state.rejections.reject(user, ref.source_type, ref.source_message_id, ref.suggestion_id, ref.title)
    request.app.state.audit.record(user, "suggestion_rejected", title=ref.title, source_type=ref.source_type,
                                   suggestion_id=ref.suggestion_id)
    # A task already saved from this suggestion is not deleted. It simply stops counting toward the day.
    saved = next((t.id for t in tasks.list_tasks(user) if t.suggestion_id == ref.suggestion_id
                  and t.source_message_id == ref.source_message_id), None)
    return {"rejected": True, "task_id": saved}


@router.post("/unreject")
def unreject(ref: SuggestionRef, request: Request, user: CurrentUser) -> dict[str, bool]:
    removed = request.app.state.rejections.undo(user, ref.source_type, ref.source_message_id, ref.suggestion_id)
    if removed:
        request.app.state.audit.record(user, "rejection_undone", title=ref.title, source_type=ref.source_type,
                                       suggestion_id=ref.suggestion_id)
    return {"rejected": False}
