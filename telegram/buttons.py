from __future__ import annotations

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from core.task_state import TaskState


def task_buttons(state: TaskState) -> InlineKeyboardMarkup:
    first_row = []
    if state.status == "paused":
        first_row.append(InlineKeyboardButton("Resume", callback_data=f"task:resume:{state.task_id}"))
    elif state.status in {"queued", "downloading"}:
        first_row.append(InlineKeyboardButton("Pause", callback_data=f"task:pause:{state.task_id}"))
    if state.status not in {"finished", "failed", "cancelled"}:
        first_row.append(InlineKeyboardButton("Cancel", callback_data=f"task:cancel:{state.task_id}"))

    rows = []
    if first_row:
        rows.append(first_row)
    rows.append(
        [
            InlineKeyboardButton("Logs", callback_data=f"task:logs:{state.task_id}"),
            InlineKeyboardButton("Files", callback_data=f"task:files:{state.task_id}"),
            InlineKeyboardButton("Details", callback_data=f"task:details:{state.task_id}"),
        ]
    )
    return InlineKeyboardMarkup(rows)
