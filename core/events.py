from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class EventType(str, Enum):
    DOWNLOAD_STARTED = "download_started"
    PROGRESS_CHANGED = "progress_changed"
    SPEED_CHANGED = "speed_changed"
    FILE_STARTED = "file_started"
    FILE_COMPLETED = "file_completed"
    RETRY = "retry"
    WARNING = "warning"
    ERROR = "error"
    FINISHED = "finished"
    STATUS_CHANGED = "status_changed"
    LOG = "log"


@dataclass(slots=True)
class DownloadEvent:
    task_id: str
    type: EventType
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def started(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.DOWNLOAD_STARTED, payload=payload)


def progress(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.PROGRESS_CHANGED, payload=payload)


def speed(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.SPEED_CHANGED, payload=payload)


def file_started(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.FILE_STARTED, payload=payload)


def file_completed(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.FILE_COMPLETED, payload=payload)


def retry(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.RETRY, payload=payload)


def warning(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.WARNING, payload=payload)


def error(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.ERROR, payload=payload)


def finished(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.FINISHED, payload=payload)


def status(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.STATUS_CHANGED, payload=payload)


def log(task_id: str, **payload: Any) -> DownloadEvent:
    return DownloadEvent(task_id=task_id, type=EventType.LOG, payload=payload)
