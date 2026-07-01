from __future__ import annotations

import time
from pathlib import Path

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult


class TelegramLinkAdapter(BaseDownloader):
    engine = "telegram"
    title = "Downloading Telegram Media"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        if context.client is None:
            return await self.failed(context, "Pyrogram client is required for Telegram link downloads.")

        chat_id, message_id = await self._parse_message(context)
        message = await context.client.get_messages(chat_id, message_id)
        media = message.video or message.document or message.photo or message.audio
        if not media:
            return await self.failed(context, "Telegram message has no downloadable media.")

        filename = getattr(media, "file_name", None) or f"telegram_{message_id}"
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=filename))
        started_at = time.monotonic()

        async def progress_cb(current: int, total: int) -> None:
            elapsed = max(time.monotonic() - started_at, 0.001)
            speed = current / elapsed
            eta = (total - current) / speed if speed else None
            await self.emit(events.progress(context.task_id, downloaded_bytes=current, total_bytes=total, eta=eta))
            await self.emit(events.speed(context.task_id, speed=speed))

        filepath = await message.download(file_name=str(Path(context.dest) / ""), progress=progress_cb)
        await self.emit(events.file_completed(context.task_id, path=str(filepath)))
        return await self.completed(context, f"Downloaded {Path(filepath).name}")

    async def _parse_message(self, context: DownloadContext) -> tuple[object, int]:
        parts = context.url.rstrip("/").split("/")
        chat_id_str = parts[-2]
        message_id = int(parts[-1].split("?")[0])
        try:
            chat = await context.client.get_chat(chat_id_str)
            return chat.id, message_id
        except Exception:
            return int(chat_id_str) if chat_id_str.startswith("-100") else chat_id_str, message_id
