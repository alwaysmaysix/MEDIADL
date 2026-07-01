from __future__ import annotations

import asyncio
import logging
import shutil
from datetime import datetime
from pathlib import Path

from pyrogram import Client, filters
from pyrogram.errors import MessageNotModified
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message

from config import BotConfig
from core import TaskManager
from uploads import upload_files

logger = logging.getLogger(__name__)


class BotRuntime:
    def __init__(self, app: Client, config: BotConfig) -> None:
        self.app = app
        self.config = config
        self.task_manager = TaskManager(config.download_path)
        self.user_states: dict[int, dict[str, object]] = {}
        self.stats = {"downloads": 0, "uploads": 0, "failed": 0, "total_files": 0}


def register_handlers(runtime: BotRuntime) -> None:
    app = runtime.app

    @app.on_message(filters.command("start") & filters.private)
    async def start(_: Client, message: Message) -> None:
        await message.reply(
            "🤖 **Universal Media Bot**\n\n"
            "**Download Commands:**\n"
            "/dl - Download → Telegram\n"
            "/batch - Batch → Telegram\n\n"
            "**Other Commands:**\n"
            "/stats - View statistics\n"
            "/help - Detailed help\n"
            "/cancel - Cancel operation\n\n"
            "Supports Cyberdrop-DL, Gallery-DL, yt-dlp, Mega, Google Drive, Telegram links, torrents, Terabox, BaddieHub, and direct HTTP."
        )

    @app.on_message(filters.command("help") & filters.private)
    async def help_cmd(_: Client, message: Message) -> None:
        await message.reply(
            "📖 **Help Guide**\n\n"
            "1. Send /dl or /batch\n"
            "2. Choose caption mode\n"
            "3. Set an optional date filter\n"
            "4. Send URL(s) or upload a .txt URL list\n"
            "5. The bot downloads and uploads to Telegram\n\n"
            "**Date examples:**\n"
            "`2024-01-15 to 2024-12-31`\n"
            "`from 2024-11-01`\n"
            "`to 2024-10-31`\n"
            "`2024-06-15`"
        )

    @app.on_message(filters.command("stats") & filters.private)
    async def stats(_: Client, message: Message) -> None:
        data = runtime.stats
        await message.reply(
            f"📊 **Statistics**\n\n"
            f"✅ Downloads: {data['downloads']}\n"
            f"📁 Total Files: {data['total_files']}\n"
            f"📤 TG Uploads: {data['uploads']}\n"
            f"❌ Failed: {data['failed']}"
        )

    @app.on_message(filters.command("cancel") & filters.private)
    async def cancel(_: Client, message: Message) -> None:
        chat_id = message.chat.id
        runtime.user_states.pop(chat_id, None)
        cancelled = 0
        for task_id in list(runtime.task_manager.tasks):
            cancelled += int(runtime.task_manager.cancel(task_id))
        await message.reply(f"❌ Cancelled {cancelled} active task(s)" if cancelled else "No active operation")

    @app.on_message(filters.command("dl") & filters.private)
    async def single_dl(_: Client, message: Message) -> None:
        await _begin_flow(runtime, message, "single")

    @app.on_message(filters.command("batch") & filters.private)
    async def batch_dl(_: Client, message: Message) -> None:
        await _begin_flow(runtime, message, "batch")

    @app.on_callback_query()
    async def callback(client: Client, query: CallbackQuery) -> None:
        if query.data and query.data.startswith("task:"):
            await _task_callback(runtime, query)
            return
        await _flow_callback(runtime, query)

    @app.on_message(filters.document & filters.private)
    async def handle_file(client: Client, message: Message) -> None:
        chat_id = message.chat.id
        state = runtime.user_states.get(chat_id)
        if not state or state.get("stage") != "awaiting_urls":
            return
        if Path(message.document.file_name).suffix.lower() != ".txt":
            await message.reply("⚠️ Please send a .txt file with URLs")
            return
        status = await message.reply("📥 Reading file...")
        file_path = Path(await message.download())
        try:
            urls = [line.strip() for line in file_path.read_text(encoding="utf-8").splitlines() if _is_url(line.strip())]
        finally:
            file_path.unlink(missing_ok=True)
        await _process_urls(runtime, client, message, chat_id, urls, status)

    @app.on_message(filters.text & filters.private & ~filters.command(["start", "help", "stats", "cancel", "dl", "batch"]))
    async def text_input(client: Client, message: Message) -> None:
        chat_id = message.chat.id
        state = runtime.user_states.get(chat_id)
        if not state:
            return
        stage = state.get("stage")
        if stage == "awaiting_custom_caption":
            caption = message.text.strip()
            if len(caption) > 1024:
                await message.reply("⚠️ Caption too long (max 1024 chars)")
                return
            state["custom_caption"] = caption
            await _ask_date(runtime, message, state)
        elif stage == "awaiting_date_range":
            date_min, date_max, error = _parse_date_range(message.text)
            if error:
                await message.reply(f"⚠️ {error}")
                return
            state["date_min"] = date_min
            state["date_max"] = date_max
            state["stage"] = "awaiting_url" if state["mode"] == "single" else "awaiting_urls"
            await message.reply("🔗 Send the URL" if state["mode"] == "single" else "📝 Send URLs or upload a .txt file")
        elif stage == "awaiting_url":
            url = message.text.strip()
            if not _is_url(url):
                await message.reply("⚠️ Invalid URL. Must start with http://, https://, or magnet:?")
                return
            status = await message.reply("🚀 Processing 1 URL...")
            await _process_urls(runtime, client, message, chat_id, [url], status)
        elif stage == "awaiting_urls":
            urls = [line.strip() for line in message.text.splitlines() if _is_url(line.strip())]
            if not urls:
                await message.reply("⚠️ No valid URLs found.")
                return
            status = await message.reply(f"✅ Found {len(urls)} URL(s). Starting...")
            await _process_urls(runtime, client, message, chat_id, urls, status)


async def _begin_flow(runtime: BotRuntime, message: Message, mode: str) -> None:
    chat_id = message.chat.id
    runtime.user_states[chat_id] = {"mode": mode, "stage": None}
    if runtime.config.enable_custom_captions:
        await message.reply(
            "📝 **Caption Settings**\n📱 Mode: Telegram only\n\nChoose caption option:",
            reply_markup=InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("Use Default Caption", callback_data="caption:default")],
                    [InlineKeyboardButton("Set Custom Caption", callback_data="caption:custom")],
                ]
            ),
        )
    else:
        runtime.user_states[chat_id]["custom_caption"] = None
        await _ask_date(runtime, message, runtime.user_states[chat_id])


async def _ask_date(runtime: BotRuntime, message: Message, state: dict[str, object]) -> None:
    if runtime.config.enable_date_filtering:
        state["stage"] = None
        await message.reply(
            "📅 **Date Filtering**\n\nFilter downloads by post date?",
            reply_markup=InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("No Date Filter", callback_data="date:none")],
                    [InlineKeyboardButton("Set Date Range", callback_data="date:set")],
                ]
            ),
        )
    else:
        state["date_min"] = None
        state["date_max"] = None
        state["stage"] = "awaiting_url" if state["mode"] == "single" else "awaiting_urls"
        await message.reply("🔗 Send the URL" if state["mode"] == "single" else "📝 Send URLs or upload a .txt file")


async def _flow_callback(runtime: BotRuntime, query: CallbackQuery) -> None:
    chat_id = query.message.chat.id
    state = runtime.user_states.get(chat_id)
    if not state:
        await query.answer("This operation expired or was cancelled.", show_alert=True)
        return
    data = query.data
    try:
        if data == "caption:default":
            state["custom_caption"] = None
            await query.answer("Default caption selected")
            await _ask_date(runtime, query.message, state)
        elif data == "caption:custom":
            state["stage"] = "awaiting_custom_caption"
            await query.message.edit_text("✏️ **Enter custom caption**\n\nPlaceholders: `{filename}` `{size}` `{index}` `{total}`")
        elif data == "date:none":
            state["date_min"] = None
            state["date_max"] = None
            state["stage"] = "awaiting_url" if state["mode"] == "single" else "awaiting_urls"
            await query.message.edit_text("🔗 Send the URL" if state["mode"] == "single" else "📝 Send URLs or upload a .txt file")
        elif data == "date:set":
            state["stage"] = "awaiting_date_range"
            await query.message.edit_text("📅 **Set Date Range**\n\nExamples:\n`2024-01-15 to 2024-12-31`\n`from 2024-11-01`\n`to 2024-10-31`\n`2024-06-15`")
    except MessageNotModified:
        pass


async def _task_callback(runtime: BotRuntime, query: CallbackQuery) -> None:
    _, action, task_id = query.data.split(":", 2)
    if action == "cancel":
        ok = runtime.task_manager.cancel(task_id)
        await query.answer("Cancelled" if ok else "Task not found")
    elif action == "logs":
        await query.message.reply(f"```text\n{runtime.task_manager.logs_for(task_id)[-3500:]}\n```")
    elif action == "files":
        await query.message.reply(f"```text\n{runtime.task_manager.files_for(task_id)[-3500:]}\n```")
    elif action == "details":
        await query.message.reply(f"```text\n{runtime.task_manager.details_for(task_id)}\n```")
    else:
        await query.answer("Pause/resume is available for cancellable task wrappers only.", show_alert=True)


async def _process_urls(runtime: BotRuntime, client: Client, message: Message, chat_id: int, urls: list[str], status: Message) -> None:
    if not urls:
        await status.edit_text("⚠️ No valid URLs found.")
        return
    state = runtime.user_states[chat_id]
    dest = runtime.config.download_path / f"dl_{chat_id}_{int(datetime.now().timestamp())}"
    dest.mkdir(parents=True, exist_ok=True)
    failed = []

    for index, url in enumerate(urls, 1):
        result = await runtime.task_manager.run_download(
            client=client,
            message=message,
            url=url,
            mode=str(state["mode"]),
            dest=dest,
            file_index=index,
            total_files=len(urls),
            date_min=state.get("date_min"),
            date_max=state.get("date_max"),
            status_msg=status,
        )
        if not result.success:
            failed.append((url, result.stderr))

    all_files = [path for path in dest.rglob("*") if path.is_file() and path.stat().st_size <= runtime.config.max_file_size_mb * 1024 * 1024]
    if not all_files:
        await status.edit_text(f"⚠️ No files downloaded.\nFailed URLs: {len(failed)}")
        _cleanup(runtime, dest)
        runtime.user_states.pop(chat_id, None)
        return

    upload_destination = runtime.config.dump_channel_id or chat_id
    await status.edit_text(f"📊 Found {len(all_files)} file(s)\n📤 Uploading files to Telegram...")
    uploaded = await upload_files(client, upload_destination, all_files, runtime.config, state.get("custom_caption"), progress_chat_id=chat_id)

    runtime.stats["downloads"] += len(urls) - len(failed)
    runtime.stats["uploads"] += uploaded
    runtime.stats["failed"] += len(failed)
    runtime.stats["total_files"] += len(all_files)
    await status.edit_text(f"✅ **Complete**\n\n📥 URLs: {len(urls)}\n📁 Files: {len(all_files)}\n📤 Uploaded: {uploaded}\n❌ Failed: {len(failed)}")
    _cleanup(runtime, dest)
    runtime.user_states.pop(chat_id, None)


def _cleanup(runtime: BotRuntime, dest: Path) -> None:
    if runtime.config.auto_cleanup:
        shutil.rmtree(dest, ignore_errors=True)


def _is_url(text: str) -> bool:
    return text.startswith(("http://", "https://", "magnet:?"))


def _parse_date_range(text: str) -> tuple[str | None, str | None, str | None]:
    raw = text.strip().lower()
    if " to " in raw:
        start, end = raw.split(" to ", 1)
        return _parse_date(start), _parse_date(end), None
    if raw.startswith("from "):
        return _parse_date(raw[5:]), None, None
    if raw.startswith("to "):
        return None, _parse_date(raw[3:]), None
    parsed = _parse_date(raw)
    if parsed:
        return parsed, parsed, None
    return None, None, "Invalid date format."


def _parse_date(value: str) -> str | None:
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%m-%d-%Y", "%m/%d/%Y", "%Y%m%d", "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y"]
    for fmt in formats:
        try:
            return datetime.strptime(value.strip(), fmt).strftime("%Y%m%d")
        except ValueError:
            continue
    return None
