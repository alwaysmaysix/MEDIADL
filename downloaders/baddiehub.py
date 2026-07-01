from __future__ import annotations

import asyncio
import re
from urllib.parse import urlparse

import requests

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult


class BaddieHubAdapter(BaseDownloader):
    engine = "baddiehub"
    title = "Resolving BaddieHub Media"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        try:
            media_urls = await asyncio.to_thread(self._extract_media_urls, context.url)
        except Exception as exc:
            return await self.failed(context, f"BaddieHub scrape failed: {exc}")
        if not media_urls:
            return await self.failed(context, "No media URLs found on BaddieHub page.")

        await self.emit(events.progress(context.task_id, details={"urls_found": len(media_urls), "queued": len(media_urls)}))
        completed = 0
        for index, media_url in enumerate(media_urls, 1):
            await self.emit(events.file_started(context.task_id, index=index, total=len(media_urls), filename=media_url))
            proc = await asyncio.create_subprocess_exec(
                "cyberdrop-dl",
                "--download",
                "--ui",
                "DISABLED",
                "-d",
                str(context.dest),
                media_url,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()
            if proc.returncode != 0:
                await self.emit(events.warning(context.task_id, message=stderr.decode("utf-8", "ignore") or "BaddieHub media item failed"))
                continue
            completed += 1
            await self.emit(events.file_completed(context.task_id, completed=completed))
            await self.emit(events.progress(context.task_id, details={"urls_found": len(media_urls), "downloaded": completed, "queued": len(media_urls) - completed}))

        if completed:
            return await self.completed(context, f"Downloaded {completed} BaddieHub media item(s)")
        return DownloadResult(False, "", "All BaddieHub media downloads failed")

    @staticmethod
    def _extract_media_urls(url: str) -> list[str]:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        html = requests.get(url, headers=headers, timeout=30).text
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        all_media = _extract_media(html)
        iframe_pattern = r"<iframe[^>]+src=[\"']([^\"']+)[\"']"
        for iframe_url in re.findall(iframe_pattern, html, re.IGNORECASE)[:5]:
            if iframe_url.startswith("/"):
                iframe_url = base_url + iframe_url
            if "baddiehub.com" not in iframe_url:
                continue
            try:
                iframe_html = requests.get(iframe_url, headers=headers, timeout=30).text
                all_media.extend(_extract_media(iframe_html))
            except Exception:
                continue
        return sorted(set(all_media))


def _extract_media(html: str) -> list[str]:
    return re.findall(r"https?://[^\"'\s]+\.(?:mp4|hls|webm|mp3|m3u8)", html)
