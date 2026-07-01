from __future__ import annotations

import asyncio
import threading

import yt_dlp

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult


class _YTDLPLogger:
    def __init__(self, adapter: "YTDLPAdapter", context: DownloadContext, loop: asyncio.AbstractEventLoop) -> None:
        self.adapter = adapter
        self.context = context
        self.loop = loop

    def debug(self, msg: str) -> None:
        text = str(msg)
        if "[ffmpeg]" in text or "[ExtractAudio]" in text:
            self.adapter.emit_threadsafe(self.loop, events.progress(self.context.task_id, details={"post_processing": "ffmpeg"}))

    def warning(self, msg: str) -> None:
        self.adapter.emit_threadsafe(self.loop, events.warning(self.context.task_id, message=str(msg)))

    def error(self, msg: str) -> None:
        self.adapter.emit_threadsafe(self.loop, events.error(self.context.task_id, message=str(msg)))


class YTDLPAdapter(BaseDownloader):
    engine = "ytdlp"
    title = "Downloading yt-dlp Media"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        loop = asyncio.get_running_loop()
        done = threading.Event()
        result: dict[str, str | bool] = {"success": False, "error": ""}

        def hook(data: dict[str, object]) -> None:
            status = data.get("status")
            if status == "downloading":
                downloaded = int(data.get("downloaded_bytes") or 0)
                total = int(data.get("total_bytes") or data.get("total_bytes_estimate") or 0)
                speed = float(data.get("speed") or 0)
                eta = data.get("eta")
                filename = data.get("filename")
                if filename:
                    self.emit_threadsafe(loop, events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=str(filename)))
                details = {
                    "fragments": _fragment_text(data),
                    "post_processing": None,
                    "ffmpeg": None,
                }
                self.emit_threadsafe(loop, events.progress(context.task_id, downloaded_bytes=downloaded, total_bytes=total, eta=eta, details=details))
                self.emit_threadsafe(loop, events.speed(context.task_id, speed=speed))
            elif status == "finished":
                filename = data.get("filename")
                self.emit_threadsafe(loop, events.file_completed(context.task_id, path=str(filename) if filename else None))

        def worker() -> None:
            try:
                opts = {
                    "outtmpl": str(context.dest / "%(title)s [%(id)s].%(ext)s"),
                    "progress_hooks": [hook],
                    "logger": _YTDLPLogger(self, context, loop),
                    "writethumbnail": True,
                    "concurrent_fragment_downloads": 4,
                    "overwrites": True,
                    "writesubtitles": True,
                    "subtitleslangs": ["all"],
                    "extractor_args": {"subtitlesformat": "srt"},
                    "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                    "merge_output_format": "mp4",
                }
                if context.date_min:
                    opts["dateafter"] = context.date_min
                if context.date_max:
                    opts["datebefore"] = context.date_max
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([context.url])
                result["success"] = True
            except Exception as exc:
                result["error"] = str(exc)
                self.emit_threadsafe(loop, events.error(context.task_id, message=str(exc)))
            finally:
                done.set()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        while not done.is_set():
            await asyncio.sleep(0.25)

        if result["success"]:
            return await self.completed(context)
        return DownloadResult(False, "", str(result["error"]))


def _fragment_text(data: dict[str, object]) -> str | None:
    index = data.get("fragment_index")
    count = data.get("fragment_count")
    if index and count:
        return f"{index}/{count}"
    return None
