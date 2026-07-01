from __future__ import annotations

import asyncio
from pathlib import Path

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult


class CyberdropAdapter(BaseDownloader):
    engine = "cyberdrop"
    title = "Downloading Cyberdrop Media"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        await self.emit(
            events.warning(
                context.task_id,
                message="Cyberdrop-DL does not expose a stable public progress API here; subprocess integration is isolated in CyberdropAdapter.",
            )
        )
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=context.url))

        cmd = ["cyberdrop-dl", "--download", "--ui", "simple", "-d", str(context.dest), context.url]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        monitor = asyncio.create_task(self._monitor_directory(context, context.dest, proc))
        stdout, stderr = await proc.communicate()
        monitor.cancel()
        try:
            await monitor
        except asyncio.CancelledError:
            pass

        if proc.returncode == 0:
            await self.emit(events.file_completed(context.task_id))
            return await self.completed(context, stdout.decode("utf-8", errors="ignore"))
        return await self.failed(context, stderr.decode("utf-8", errors="ignore") or "Cyberdrop-DL failed")

    async def _monitor_directory(self, context: DownloadContext, dest: Path, proc: asyncio.subprocess.Process) -> None:
        while proc.returncode is None:
            downloaded = 0
            completed = 0
            for file in dest.rglob("*"):
                if file.is_file() and file.suffix != ".part":
                    completed += 1
                    downloaded += file.stat().st_size
            await self.emit(
                events.progress(
                    context.task_id,
                    downloaded_bytes=downloaded,
                    total_bytes=0,
                    progress=0,
                    details={"completed": completed, "skipped": self.queue.state.skipped, "retries": self.queue.state.retries},
                )
            )
            await asyncio.sleep(2)
