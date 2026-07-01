from __future__ import annotations

ENGINE_THEME = {
    "cyberdrop": ("🟢", "Cyberdrop-DL"),
    "gallerydl": ("🟣", "Gallery-DL"),
    "ytdlp": ("🔴", "yt-dlp"),
    "mega": ("🟡", "MegaDL"),
    "gdrive": ("🔵", "Google Drive"),
    "direct": ("⚪", "Direct HTTP"),
    "aria2": ("⚪", "aria2"),
    "torrent": ("🟠", "Torrent"),
    "telegram": ("🟢", "Telegram"),
    "baddiehub": ("🟢", "BaddieHub"),
    "terabox": ("🔵", "Terabox"),
    "unknown": ("⚪", "Unknown"),
}


def engine_label(engine: str) -> str:
    icon, label = ENGINE_THEME.get(engine, ENGINE_THEME["unknown"])
    return f"{icon} {label}"
