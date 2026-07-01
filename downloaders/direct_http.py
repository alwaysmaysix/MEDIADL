from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import urlparse

import aiohttp

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult


class DirectHTTPAdapter(BaseDownloader):
    engine = "direct"
    title = "Downloading Direct Link"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        filename = Path(urlparse(context.url).path).name or f"{context.task_id}.bin"
        target = context.dest / filename
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=filename))

        started_at = time.monotonic()
        downloaded = 0
        async with aiohttp.ClientSession() as session:
            async with session.get(context.url) as response:
                if response.status >= 400:
                    return await self.failed(context, f"HTTP {response.status}")
                total = int(response.headers.get("content-length", "0") or 0)
                with target.open("wb") as handle:
                    async for chunk in response.content.iter_chunked(1024 * 512):
                        handle.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.monotonic() - started_at, 0.001)
                        speed = downloaded / elapsed
                        eta = (total - downloaded) / speed if total and speed else None
                        await self.emit(events.progress(context.task_id, downloaded_bytes=downloaded, total_bytes=total, eta=eta))
                        await self.emit(events.speed(context.task_id, speed=speed))

        await self.emit(events.file_completed(context.task_id, path=str(target)))
        return await self.completed(context, f"Downloaded {target.name}")
