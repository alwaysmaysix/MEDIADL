from __future__ import annotations

import asyncio
import re

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult
from .utils import parse_eta, parse_size_to_bytes


class GalleryDLAdapter(BaseDownloader):
    engine = "gallerydl"
    title = "Downloading Gallery"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        cmd = ["gallery-dl", "-d", str(context.dest)]
        filters = self._date_filters(context)
        if filters:
            cmd.extend(["--filter", filters])
        cmd.append(context.url)

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stderr_lines: list[str] = []
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=context.url))

        while True:
            line = await proc.stderr.readline()
            if not line:
                break
            text = line.decode("utf-8", errors="ignore").strip()
            stderr_lines.append(text)
            parsed = self._parse_progress(text)
            if parsed:
                await self.emit(events.progress(context.task_id, **parsed))
                if parsed.get("speed"):
                    await self.emit(events.speed(context.task_id, speed=parsed["speed"]))

        stdout, _ = await proc.communicate()
        if proc.returncode == 0:
            await self.emit(events.file_completed(context.task_id))
            return await self.completed(context, stdout.decode("utf-8", errors="ignore"))
        return await self.failed(context, "\n".join(stderr_lines[-10:]) or "gallery-dl failed")

    @staticmethod
    def _parse_progress(line: str) -> dict[str, object] | None:
        match = re.search(r"\[download\]\s+(\d+\.?\d*)%\s+of\s+([\d.]+\s*\w+)\s+at\s+([\d.]+\s*\w+/s)(?:\s+ETA\s+([\d:]+))?", line)
        if not match:
            return None
        progress = float(match.group(1))
        total_bytes = parse_size_to_bytes(match.group(2))
        downloaded_bytes = int(total_bytes * progress / 100) if total_bytes else 0
        speed_bytes = parse_size_to_bytes(match.group(3))
        return {
            "progress": progress,
            "downloaded_bytes": downloaded_bytes,
            "total_bytes": total_bytes,
            "eta": parse_eta(match.group(4)),
            "details": {"downloaded": f"{progress:.1f}%", "queued": None},
            "speed": speed_bytes,
        }

    @staticmethod
    def _date_filters(context: DownloadContext) -> str | None:
        if not context.date_min and not context.date_max:
            return None
        fields = ["date", "published", "created", "timestamp", "post_date", "upload_date"]
        filters = []
        if context.date_min:
            d = context.date_min
            filters.append("(" + " or ".join(f"({field} and {field} >= datetime({d[:4]},{d[4:6]},{d[6:8]}))" for field in fields) + ")")
        if context.date_max:
            d = context.date_max
            filters.append("(" + " or ".join(f"({field} and {field} <= datetime({d[:4]},{d[4:6]},{d[6:8]}))" for field in fields) + ")")
        return " and ".join(filters)
