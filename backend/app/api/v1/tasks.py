"""Confirmed task CRUD endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import CurrentUser, get_task_service
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate
from app.services.task_service import ScheduleConflict, TaskService

router = APIRouter()


@router.get("", response_model=list[TaskRead])
def list_tasks(user: CurrentUser, service: TaskService = Depends(get_task_service)) -> list[TaskRead]:
    """List confirmed tasks for the current user."""
    return service.list_tasks(user)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    user: CurrentUser,
    service: TaskService = Depends(get_task_service),
) -> TaskRead:
    """Confirm and persist a task."""
    return service.create_task(payload, user)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(
    task_id: str,
    payload: TaskUpdate,
    user: CurrentUser,
    service: TaskService = Depends(get_task_service),
) -> TaskRead:
    """Update a confirmed task."""
    try:
        updated = service.update_task(task_id, payload, user)
    except ScheduleConflict:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="remove_from_calendar_first") from None
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return updated


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: str,
    user: CurrentUser,
    service: TaskService = Depends(get_task_service),
) -> None:
    """Delete a confirmed task."""
    if not service.delete_task(task_id, user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
