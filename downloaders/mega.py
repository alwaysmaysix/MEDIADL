from __future__ import annotations

import asyncio
import re

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult
from .utils import parse_size_to_bytes


class MegaAdapter(BaseDownloader):
    engine = "mega"
    title = "Downloading Mega Link"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=context.url))
        proc = await asyncio.create_subprocess_exec(
            "megadl",
            "--no-ask-password",
            "--path",
            str(context.dest),
            context.url,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        lines: list[str] = []
        regex = re.compile(r"([\d.]+)%\s*\(([\d.]+\s*\w+)\s*/\s*([\d.]+\s*\w+)\)\s*([\d.]+\s*\w+/s)")
        while True:
            line = await proc.stdout.readline()
            if not line:
                break
            text = line.decode("utf-8", "ignore").strip()
            lines.append(text)
            match = regex.search(text)
            if not match:
                continue
            progress = float(match.group(1))
            downloaded = parse_size_to_bytes(match.group(2))
            total = parse_size_to_bytes(match.group(3))
            speed = parse_size_to_bytes(match.group(4))
            await self.emit(events.progress(context.task_id, progress=progress, downloaded_bytes=downloaded, total_bytes=total))
            await self.emit(events.speed(context.task_id, speed=speed))

        await proc.wait()
        if proc.returncode == 0:
            await self.emit(events.file_completed(context.task_id))
            return await self.completed(context)
        return await self.failed(context, "\n".join(lines[-10:]) or "Mega download failed")
