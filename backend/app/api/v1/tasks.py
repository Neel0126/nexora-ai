"""Confirmed task CRUD endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.v1.briefing import zone_or_422
from app.core.dependencies import CurrentUser, get_calendar_writer, get_task_service
from app.integrations.google_calendar import CalendarReconnectRequired, CalendarUnavailable
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate
from app.utils.dates import DEFAULT_TIME_ZONE
from app.services.task_service import ScheduleConflict, TaskService

router = APIRouter()
log = logging.getLogger("nexora.tasks")


def _calendar_failure(error: Exception) -> HTTPException:
    if isinstance(error, CalendarReconnectRequired):
        return HTTPException(status.HTTP_409_CONFLICT, "calendar_reconnect_required")
    return HTTPException(status.HTTP_502_BAD_GATEWAY, "calendar_unavailable")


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


@router.put("/{task_id}/calendar", response_model=TaskRead)
def put_on_calendar(
    task_id: str,
    user: CurrentUser,
    time_zone: str = Query(default=DEFAULT_TIME_ZONE, max_length=64),
    service: TaskService = Depends(get_task_service),
    writer=Depends(get_calendar_writer),
) -> TaskRead:
    """Add the task's time block to Google Calendar, or update the event that is already there.

    Only the person pressing the button reaches this. It needs the "add events" permission."""
    task = service.get_task(task_id, user)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    if not (task.scheduled_start and task.scheduled_end):
        raise HTTPException(status.HTTP_409_CONFLICT, "schedule_required")
    if writer is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "calendar_write_not_connected")
    zone = zone_or_422(time_zone)
    try:
        event_id = writer.upsert_event(task.id, task.title, task.scheduled_start, task.scheduled_end,
                                       str(zone), task.calendar_event_id)
    except (CalendarReconnectRequired, CalendarUnavailable) as error:
        raise _calendar_failure(error) from None
    return service.set_calendar_event(task.id, user, event_id) or task


@router.delete("/{task_id}/calendar", response_model=TaskRead)
def take_off_calendar(
    task_id: str,
    user: CurrentUser,
    service: TaskService = Depends(get_task_service),
    writer=Depends(get_calendar_writer),
) -> TaskRead:
    """Remove the task's Google Calendar event. The task and its time block stay in Nexora."""
    task = service.get_task(task_id, user)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    if not task.calendar_event_id:
        return task
    if writer is not None:
        try:
            writer.delete_event(task.calendar_event_id)
        except (CalendarReconnectRequired, CalendarUnavailable) as error:
            raise _calendar_failure(error) from None
    # Without the permission the event cannot be removed from here, so only the link is dropped.
    return service.set_calendar_event(task.id, user, None) or task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: str,
    user: CurrentUser,
    service: TaskService = Depends(get_task_service),
    writer=Depends(get_calendar_writer),
) -> None:
    """Delete a confirmed task, and its Google Calendar event if one was added."""
    task = service.get_task(task_id, user)
    if task is not None and task.calendar_event_id and writer is not None:
        try:
            writer.delete_event(task.calendar_event_id)
        except (CalendarReconnectRequired, CalendarUnavailable) as error:
            # The task still goes. The event can be removed in Google Calendar.
            log.warning("Could not remove a calendar event (%s)", type(error).__name__)
    if not service.delete_task(task_id, user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
