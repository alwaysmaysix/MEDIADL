from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import monotonic

from .events import DownloadEvent, EventType
from .task_state import TaskState

RenderCallback = Callable[[TaskState, bool], Awaitable[None]]


@dataclass(slots=True)
class UpdatePolicy:
    min_interval: float = 1.5
    percent_delta: float = 1.0


class ProgressQueue:
    def __init__(self, state: TaskState, render: RenderCallback, policy: UpdatePolicy | None = None) -> None:
        self.state = state
        self.render = render
        self.policy = policy or UpdatePolicy()
        self.queue: asyncio.Queue[DownloadEvent | None] = asyncio.Queue()
        self._last_render = 0.0
        self._last_progress = -1.0
        self._last_status = state.status
        self._last_file = state.current_file

    async def emit(self, event: DownloadEvent) -> None:
        await self.queue.put(event)

    def emit_nowait(self, event: DownloadEvent) -> None:
        self.queue.put_nowait(event)

    async def close(self) -> None:
        await self.queue.put(None)

    async def run(self) -> None:
        while True:
            event = await self.queue.get()
            if event is None:
                await self.render(self.state, True)
                return

            self.state.apply(event)
            force = event.type in {
                EventType.DOWNLOAD_STARTED,
                EventType.FILE_STARTED,
                EventType.FILE_COMPLETED,
                EventType.ERROR,
                EventType.FINISHED,
                EventType.STATUS_CHANGED,
            }
            if self._should_render(force):
                await self.render(self.state, force)

    def _should_render(self, force: bool) -> bool:
        now = monotonic()
        progress_changed = abs(self.state.progress - self._last_progress) >= self.policy.percent_delta
        status_changed = self.state.status != self._last_status
        file_changed = self.state.current_file != self._last_file
        interval_elapsed = now - self._last_render >= self.policy.min_interval

        if not (force or status_changed or file_changed or (progress_changed and interval_elapsed) or interval_elapsed):
            return False

        self._last_render = now
        self._last_progress = self.state.progress
        self._last_status = self.state.status
        self._last_file = self.state.current_file
        return True
