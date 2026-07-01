from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from pyrogram.errors import FloodWait, MessageNotModified
from pyrogram.types import InputMediaPhoto

from config import BotConfig
from telegram.renderer import format_bytes

logger = logging.getLogger(__name__)


def format_caption(template: str | None, filename: str, file_size: int, current: int = 1, total: int = 1) -> str:
    if not template:
        caption = f"📄 {filename}\n💾 {format_bytes(file_size)}"
        if total > 1:
            caption = f"[{current}/{total}] " + caption
        return caption[:1024]
    return (
        template.replace("{filename}", filename)
        .replace("{size}", format_bytes(file_size))
        .replace("{index}", str(current))
        .replace("{total}", str(total))
    )[:1024]


async def upload_progress(current: int, total: int, msg, start_time: float, filename: str) -> None:
    if not msg:
        return
    now = time.time()
    if now - getattr(upload_progress, "last_update", 0) < 3:
        return
    upload_progress.last_update = now
    percent = current * 100 / total if total else 0
    elapsed = max(now - start_time, 0.001)
    speed = current / elapsed
    eta = (total - current) / speed if speed else 0
    filled = int(20 * current / total) if total else 0
    bar = "█" * filled + "░" * (20 - filled)
    text = (
        f"**📤 {filename[:35]}**\n\n"
        f"`{bar}` {percent:.1f}%\n\n"
        f"✅ {format_bytes(current)} / {format_bytes(total)}\n"
        f"⚡ {format_bytes(speed)}/s | ⏳ {time.strftime('%M:%S', time.gmtime(eta))}"
    )
    try:
        await msg.edit_text(text)
    except (MessageNotModified, FloodWait):
        pass


def generate_thumbnail(video_path: Path) -> tuple[str | None, int, int, int]:
    try:
        from moviepy.editor import VideoFileClip
        from PIL import Image

        clip = VideoFileClip(str(video_path))
        duration = int(clip.duration)
        width, height = clip.size
        frame = clip.get_frame(clip.duration / 2)
        thumb_path = str(video_path.with_name(f"{video_path.stem}_thumb.jpg"))
        Image.fromarray(frame).save(thumb_path)
        clip.close()
        return thumb_path, duration, width, height
    except Exception as exc:
        logger.warning("Thumbnail generation failed: %s", exc)
        return None, 0, 0, 0


async def upload_to_telegram(client, file_chat_id: int, file_path: Path, caption: str | None, progress_chat_id: int | None = None, max_retries: int = 3) -> bool:
    filename = file_path.name
    target_chat_id = progress_chat_id or file_chat_id
    progress_msg = None
    for attempt in range(max_retries):
        try:
            progress_msg = await client.send_message(target_chat_id, f"⏳ Preparing: `{filename[:40]}`...")
            break
        except FloodWait as exc:
            if attempt == max_retries - 1:
                return False
            await asyncio.sleep(exc.value)

    try:
        ext = file_path.suffix.lower()
        file_size = file_path.stat().st_size
        cap = caption or f"{filename}\n💾 {format_bytes(file_size)}"
        for attempt in range(max_retries):
            try:
                if ext in {".mp4", ".mkv", ".webm", ".avi", ".mov"}:
                    thumb, duration, width, height = generate_thumbnail(file_path)
                    await client.send_video(
                        file_chat_id,
                        str(file_path),
                        caption=cap,
                        thumb=thumb,
                        duration=duration or None,
                        width=width or None,
                        height=height or None,
                        supports_streaming=True,
                        progress=upload_progress,
                        progress_args=(progress_msg, time.time(), filename),
                    )
                    if thumb and Path(thumb).exists():
                        Path(thumb).unlink()
                elif ext in {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}:
                    await client.send_photo(file_chat_id, str(file_path), caption=cap, progress=upload_progress, progress_args=(progress_msg, time.time(), filename))
                else:
                    await client.send_document(file_chat_id, str(file_path), caption=cap, progress=upload_progress, progress_args=(progress_msg, time.time(), filename))
                break
            except FloodWait as exc:
                if attempt == max_retries - 1:
                    return False
                await asyncio.sleep(exc.value)
        if progress_msg:
            await progress_msg.delete()
        return True
    except Exception as exc:
        logger.error("Upload error: %s", exc)
        if progress_msg:
            await progress_msg.edit_text(f"❌ Upload failed: {str(exc)[:100]}")
        return False


async def upload_files(client, file_chat_id: int, files: list[Path], config: BotConfig, caption_template: str | None, progress_chat_id: int | None = None) -> int:
    images = [path for path in files if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}]
    videos = [path for path in files if path.suffix.lower() in {".mp4", ".mkv", ".webm", ".avi", ".mov"}]
    others = [path for path in files if path not in images and path not in videos]
    uploaded = 0

    if config.send_as_album and len(images) > 1:
        for i in range(0, len(images), config.album_size):
            batch = images[i : i + config.album_size]
            media = [
                InputMediaPhoto(
                    str(path),
                    caption=format_caption(caption_template, path.name, path.stat().st_size, i + idx + 1, len(files)) if idx == 0 else "",
                )
                for idx, path in enumerate(batch)
            ]
            try:
                await client.send_media_group(file_chat_id, media)
                uploaded += len(batch)
            except Exception as exc:
                logger.error("Album upload failed: %s", exc)
            await asyncio.sleep(config.delay_between_files)
    else:
        for idx, path in enumerate(images, 1):
            caption = format_caption(caption_template, path.name, path.stat().st_size, idx, len(files))
            uploaded += int(await upload_to_telegram(client, file_chat_id, path, caption, progress_chat_id))
            await asyncio.sleep(config.delay_between_files)

    for idx, path in enumerate(videos + others, len(images) + 1):
        caption = format_caption(caption_template, path.name, path.stat().st_size, idx, len(files))
        uploaded += int(await upload_to_telegram(client, file_chat_id, path, caption, progress_chat_id))
        await asyncio.sleep(config.delay_between_files)
    return uploaded
