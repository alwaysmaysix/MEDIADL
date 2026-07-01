from __future__ import annotations

import asyncio
import io
import re
import time
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


class GoogleDriveAdapter(BaseDownloader):
    engine = "gdrive"
    title = "Downloading Google Drive File"

    async def run(self, context: DownloadContext) -> DownloadResult:
        await self.started(context)
        creds = self._credentials()
        if not creds:
            return await self.failed(context, "Google Drive token.json is missing or invalid.")

        file_id = self._file_id(context.url)
        if not file_id:
            return await self.failed(context, "Could not parse Google Drive file ID.")

        service = build("drive", "v3", credentials=creds)
        metadata = await asyncio.to_thread(lambda: service.files().get(fileId=file_id, fields="name, size").execute())
        filename = metadata.get("name", f"gdrive_file_{file_id}")
        total = int(metadata.get("size", 0) or 0)
        target = Path(context.dest) / filename
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=filename))

        request = service.files().get_media(fileId=file_id)
        downloader = MediaIoBaseDownload(io.FileIO(str(target), "wb"), request)
        started_at = time.monotonic()
        done = False
        while not done:
            status, done = await asyncio.to_thread(downloader.next_chunk)
            if status:
                downloaded = int(status.progress() * total)
                elapsed = max(time.monotonic() - started_at, 0.001)
                speed = downloaded / elapsed
                eta = (total - downloaded) / speed if speed else None
                await self.emit(events.progress(context.task_id, downloaded_bytes=downloaded, total_bytes=total, eta=eta))
                await self.emit(events.speed(context.task_id, speed=speed))

        await self.emit(events.file_completed(context.task_id, path=str(target)))
        return await self.completed(context, f"Downloaded {filename}")

    @staticmethod
    def _credentials() -> Credentials | None:
        token_path = Path("token.json")
        if not token_path.exists():
            return None
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            token_path.write_text(creds.to_json(), encoding="utf-8")
        return creds if creds and creds.valid else None

    @staticmethod
    def _file_id(url: str) -> str | None:
        match = re.search(r"file/d/([a-zA-Z0-9_-]+)", url) or re.search(r"id=([a-zA-Z0-9_-]+)", url)
        return match.group(1) if match else None
