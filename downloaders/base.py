from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from core import events
from core.events import DownloadEvent
from core.progress_queue import ProgressQueue
from core.system_stats import read_system_stats


@dataclass(slots=True)
class DownloadContext:
    task_id: str
    url: str
    dest: Path
    file_index: int = 1
    total_files: int = 1
    date_min: str | None = None
    date_max: str | None = None
    client: object | None = None


@dataclass(slots=True)
class DownloadResult:
    success: bool
    stdout: str = ""
    stderr: str = ""


class Downloader(Protocol):
    engine: str

    async def run(self, context: DownloadContext) -> DownloadResult:
        ...


class BaseDownloader:
    engine = "unknown"
    title = "Downloading Media"

    def __init__(self, queue: ProgressQueue, logger: logging.Logger | None = None) -> None:
        self.queue = queue
        self.logger = logger or logging.getLogger(__name__)

    async def emit(self, event: DownloadEvent) -> None:
        if "system" not in event.payload:
            event.payload["system"] = read_system_stats(self.queue.state.files[-1].parent if self.queue.state.files else Path.cwd())
        await self.queue.emit(event)

    def emit_threadsafe(self, loop: asyncio.AbstractEventLoop, event: DownloadEvent) -> None:
        loop.call_soon_threadsafe(self.queue.emit_nowait, event)

    async def started(self, context: DownloadContext, **payload: object) -> None:
        await self.emit(
            events.started(
                context.task_id,
                engine=self.engine,
                source=context.url,
                title=self.title,
                total_files=context.total_files,
                **payload,
            )
        )

    async def status(self, context: DownloadContext, message: str) -> None:
        await self.emit(events.status(context.task_id, status=message))

    async def failed(self, context: DownloadContext, message: str) -> DownloadResult:
        self.logger.error(message)
        await self.emit(events.error(context.task_id, message=message))
        return DownloadResult(False, "", message)

    async def completed(self, context: DownloadContext, stdout: str = "") -> DownloadResult:
        await self.emit(events.finished(context.task_id, status="finished"))
        return DownloadResult(True, stdout, "")
