from __future__ import annotations

from urllib.parse import urlparse

from core.progress_queue import ProgressQueue

from .baddiehub import BaddieHubAdapter
from .base import BaseDownloader
from .cyberdrop import CyberdropAdapter
from .direct_http import DirectHTTPAdapter
from .gallerydl import GalleryDLAdapter
from .gdrive import GoogleDriveAdapter
from .mega import MegaAdapter
from .terabox import TeraboxAdapter
from .telegram_link import TelegramLinkAdapter
from .torrent import TorrentAdapter
from .ytdlp import YTDLPAdapter


def select_downloader(url: str, queue: ProgressQueue) -> BaseDownloader:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "baddiehub.com" in host:
        return BaddieHubAdapter(queue)
    if "terabox.com" in host or "teraboxapp.com" in host:
        return TeraboxAdapter(queue)
    if "drive.google.com" in host:
        return GoogleDriveAdapter(queue)
    if "t.me" in host:
        return TelegramLinkAdapter(queue)
    if "youtube.com" in host or "youtu.be" in host or "x.com" in host or "twitter.com" in host:
        return YTDLPAdapter(queue)
    if url.startswith("magnet:?"):
        return TorrentAdapter(queue)
    if "mega.nz" in host:
        return MegaAdapter(queue)
    if parsed.path.lower().endswith((".mp4", ".mkv", ".webm", ".mp3", ".zip", ".rar", ".7z", ".jpg", ".png")):
        return DirectHTTPAdapter(queue)
    if "cyberdrop" in host or "bunkr" in host:
        return CyberdropAdapter(queue)
    return GalleryDLAdapter(queue)
