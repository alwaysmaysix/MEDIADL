from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .events import DownloadEvent, EventType


@dataclass(slots=True)
class TaskState:
    task_id: str
    status: str = "queued"
    mode: str = "single"
    engine: str = "unknown"
    source: str = ""
    title: str = "Downloading Media"

    current_file: str | None = None
    current_file_index: int = 0
    total_files: int = 0

    downloaded_bytes: int = 0
    total_bytes: int = 0
    progress: float = 0.0

    speed: float = 0.0
    average_speed: float = 0.0
    peak_speed: float = 0.0

    eta: float | None = None
    elapsed: float = 0.0

    connections: int | None = None
    retries: int = 0
    skipped: int = 0
    failed: int = 0
    completed: int = 0

    cpu: float | None = None
    ram: float | None = None
    disk: float | None = None

    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    logs: list[str] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def apply(self, event: DownloadEvent) -> None:
        self.updated_at = event.created_at
        payload = event.payload

        if event.type == EventType.DOWNLOAD_STARTED:
            self.status = "downloading"
            self.engine = str(payload.get("engine", self.engine))
            self.source = str(payload.get("source", self.source))
            self.title = str(payload.get("title", self.title))
            self.total_files = int(payload.get("total_files", self.total_files) or 0)

        elif event.type == EventType.STATUS_CHANGED:
            self.status = str(payload.get("status", self.status))
            if "title" in payload:
                self.title = str(payload["title"])

        elif event.type == EventType.FILE_STARTED:
            self.current_file = payload.get("filename") or self.current_file
            self.current_file_index = int(payload.get("index", self.current_file_index) or 0)
            self.total_files = int(payload.get("total", self.total_files) or self.total_files)

        elif event.type == EventType.FILE_COMPLETED:
            self.completed = int(payload.get("completed", self.completed + 1))
            filename = payload.get("path")
            if filename:
                self.files.append(Path(filename))

        elif event.type == EventType.PROGRESS_CHANGED:
            self.downloaded_bytes = int(payload.get("downloaded_bytes", self.downloaded_bytes) or 0)
            self.total_bytes = int(payload.get("total_bytes", self.total_bytes) or 0)
            if "progress" in payload:
                self.progress = float(payload["progress"] or 0)
            elif self.total_bytes > 0:
                self.progress = min(100.0, (self.downloaded_bytes / self.total_bytes) * 100)
            if "eta" in payload:
                self.eta = payload["eta"]
            self.details.update(payload.get("details", {}))

        elif event.type == EventType.SPEED_CHANGED:
            self.speed = float(payload.get("speed", self.speed) or 0)
            self.peak_speed = max(self.peak_speed, self.speed)
            elapsed = max((self.updated_at - self.started_at).total_seconds(), 0.001)
            self.average_speed = self.downloaded_bytes / elapsed if self.downloaded_bytes else self.average_speed

        elif event.type == EventType.RETRY:
            self.retries = int(payload.get("retries", self.retries + 1))
            if payload.get("message"):
                self.warnings.append(str(payload["message"]))

        elif event.type == EventType.WARNING:
            message = str(payload.get("message", "Warning"))
            self.warnings.append(message)

        elif event.type == EventType.ERROR:
            message = str(payload.get("message", "Error"))
            self.status = "failed"
            self.failed += 1
            self.errors.append(message)

        elif event.type == EventType.FINISHED:
            self.status = str(payload.get("status", "finished"))
            if self.total_bytes and self.downloaded_bytes >= self.total_bytes:
                self.progress = 100.0

        elif event.type == EventType.LOG:
            message = payload.get("message")
            if message:
                self.logs.append(str(message))

        self.elapsed = (self.updated_at - self.started_at).total_seconds()
        self._apply_system_stats(payload.get("system"))

    def _apply_system_stats(self, system: dict[str, Any] | None) -> None:
        if not system:
            return
        self.cpu = system.get("cpu", self.cpu)
        self.ram = system.get("ram", self.ram)
        self.disk = system.get("disk", self.disk)
