from __future__ import annotations

import asyncio
import re

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult
from .utils import parse_size_to_bytes


class Aria2Adapter(BaseDownloader):
    engine = "aria2"
    title = "Downloading with aria2"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        proc = await asyncio.create_subprocess_exec(
            "aria2c",
            "--console-log-level=notice",
            "--summary-interval=1",
            "--dir",
            str(context.dest),
            context.url,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        lines: list[str] = []
        regex = re.compile(r"\((\d+)%\).*?DL:([\d.]+\w+)")
        while True:
            line = await proc.stdout.readline()
            if not line:
                break
            text = line.decode("utf-8", "ignore").strip()
            lines.append(text)
            match = regex.search(text)
            if match:
                progress = float(match.group(1))
                speed = parse_size_to_bytes(match.group(2))
                await self.emit(events.progress(context.task_id, progress=progress, details={"connections": "aria2"}))
                await self.emit(events.speed(context.task_id, speed=speed))
        await proc.wait()
        if proc.returncode == 0:
            return await self.completed(context)
        return await self.failed(context, "\n".join(lines[-10:]) or "aria2 download failed")
