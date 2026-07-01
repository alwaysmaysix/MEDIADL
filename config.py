from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class BotConfig:
    api_id: int
    api_hash: str
    bot_token: str
    download_path: Path = Path("/content/Downloads/")
    max_file_size_mb: int = 2000
    auto_cleanup: bool = True
    send_as_album: bool = True
    album_size: int = 10
    delay_between_files: float = 3
    enable_custom_captions: bool = True
    enable_date_filtering: bool = True
    dump_channel_id: int = 0
    message_delete_delay: int = 10


def load_config() -> BotConfig:
    import os

    return BotConfig(
        api_id=int(os.getenv("API_ID", "0")),
        api_hash=os.getenv("API_HASH", ""),
        bot_token=os.getenv("BOT_TOKEN", ""),
        download_path=Path(os.getenv("DOWNLOAD_PATH", "/content/Downloads/")),
        max_file_size_mb=int(os.getenv("MAX_FILE_SIZE_MB", "2000")),
        auto_cleanup=os.getenv("AUTO_CLEANUP", "true").lower() == "true",
        send_as_album=os.getenv("SEND_AS_ALBUM", "true").lower() == "true",
        album_size=int(os.getenv("ALBUM_SIZE", "10")),
        delay_between_files=float(os.getenv("DELAY_BETWEEN_FILES", "3")),
        enable_custom_captions=os.getenv("ENABLE_CUSTOM_CAPTIONS", "true").lower() == "true",
        enable_date_filtering=os.getenv("ENABLE_DATE_FILTERING", "true").lower() == "true",
        dump_channel_id=int(os.getenv("DUMP_CHANNEL_ID", "0")),
        message_delete_delay=int(os.getenv("MESSAGE_DELETE_DELAY", "10")),
    )
