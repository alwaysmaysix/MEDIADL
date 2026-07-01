from __future__ import annotations

import asyncio
import itertools
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pyrogram.errors import FloodWait, MessageNotModified
from pyrogram.types import Message

from downloaders import DownloadContext, DownloadResult, select_downloader
from telegram import TelegramTaskRenderer, task_buttons

from .logging import TaskLogBuffer, build_task_logger
from .progress_queue import ProgressQueue
from .task_state import TaskState


@dataclass(slots=True)
class ManagedTask:
    state: TaskState
    queue: ProgressQueue
    render_task: asyncio.Task[None]
    message: Message
    logs: TaskLogBuffer
    downloader_task: asyncio.Task[DownloadResult] | None = None


class TaskManager:
    def __init__(self, download_path: Path) -> None:
        self.download_path = download_path
        self.renderer = TelegramTaskRenderer()
        self.tasks: dict[str, ManagedTask] = {}
        self._counter = itertools.count(1)

    async def run_download(
        self,
        *,
        client: Any,
        message: Message,
        url: str,
        mode: str,
        dest: Path,
        file_index: int,
        total_files: int,
        date_min: str | None,
        date_max: str | None,
        status_msg: Message | None = None,
    ) -> DownloadResult:
        task_id = f"{next(self._counter):03d}"
        state = TaskState(task_id=task_id, mode=mode, source=url, total_files=total_files)
        if status_msg is None:
            status_msg = await message.reply("Starting task...")

        async def render(current: TaskState, force: bool) -> None:
            text = self.renderer.render(current)
            try:
                await status_msg.edit_text(text, reply_markup=task_buttons(current))
            except MessageNotModified:
                pass
            except FloodWait as exc:
                await asyncio.sleep(exc.value)

        queue = ProgressQueue(state, render)
        logger, logs = build_task_logger(task_id)
        render_task = asyncio.create_task(queue.run())
        managed = ManagedTask(state=state, queue=queue, render_task=render_task, message=status_msg, logs=logs)
        self.tasks[task_id] = managed

        context = DownloadContext(
            task_id=task_id,
            url=url,
            dest=dest,
            file_index=file_index,
            total_files=total_files,
            date_min=date_min,
            date_max=date_max,
            client=client,
        )
        downloader = select_downloader(url, queue)
        downloader.logger = logger
        managed.downloader_task = asyncio.create_task(downloader.run(context))

        try:
            return await managed.downloader_task
        finally:
            await queue.close()
            await render_task

    def cancel(self, task_id: str) -> bool:
        managed = self.tasks.get(task_id)
        if not managed or not managed.downloader_task:
            return False
        managed.downloader_task.cancel()
        managed.state.status = "cancelled"
        return True

    def logs_for(self, task_id: str) -> str:
        managed = self.tasks.get(task_id)
        return managed.logs.text() if managed else "Task not found."

    def files_for(self, task_id: str) -> str:
        managed = self.tasks.get(task_id)
        if not managed:
            return "Task not found."
        if not managed.state.files:
            return "No files recorded yet."
        return "\n".join(str(path) for path in managed.state.files[-50:])

    def details_for(self, task_id: str) -> str:
        managed = self.tasks.get(task_id)
        if not managed:
            return "Task not found."
        state = managed.state
        return "\n".join(
            [
                f"Status: {state.status}",
                f"Engine: {state.engine}",
                f"Progress: {state.progress:.2f}%",
                f"Downloaded: {state.downloaded_bytes}",
                f"Total: {state.total_bytes}",
                f"Warnings: {len(state.warnings)}",
                f"Errors: {len(state.errors)}",
            ]
        )
