from __future__ import annotations

from dataclasses import replace

import aiohttp

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult
from .direct_http import DirectHTTPAdapter


class TeraboxAdapter(BaseDownloader):
    engine = "terabox"
    title = "Resolving Terabox Link"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        api = "https://ytshorts.savetube.me/api/v1/terabox-downloader"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        async with aiohttp.ClientSession() as session:
            async with session.post(api, data={"url": context.url}, headers=headers) as response:
                if response.status != 200:
                    return await self.failed(context, f"Terabox resolver failed with HTTP {response.status}.")
                data = await response.json()

        link = _extract_link(data)
        if not link:
            return await self.failed(context, "Terabox resolver did not return a download link.")
        await self.emit(events.progress(context.task_id, details={"resolved": "yes"}))
        direct = DirectHTTPAdapter(self.queue, self.logger)
        return await direct.run(replace(context, url=link))


def _extract_link(data: dict[str, object]) -> str | None:
    response = data.get("response")
    if not isinstance(response, list) or not response:
        return None
    first = response[0]
    if not isinstance(first, dict):
        return None
    resolutions = first.get("resolutions")
    if not isinstance(resolutions, dict):
        return None
    return resolutions.get("Fast Download") or resolutions.get("HD Video")
