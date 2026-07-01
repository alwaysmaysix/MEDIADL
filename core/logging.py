from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field


@dataclass(slots=True)
class TaskLogBuffer:
    task_id: str
    max_lines: int = 250
    lines: deque[str] = field(init=False)

    def __post_init__(self) -> None:
        self.lines = deque(maxlen=self.max_lines)

    def append(self, level: str, message: str) -> None:
        self.lines.append(f"{level.upper()}: {message}")

    def text(self, limit: int = 80) -> str:
        tail = list(self.lines)[-limit:]
        return "\n".join(tail) if tail else "No logs yet."


class TaskLogHandler(logging.Handler):
    def __init__(self, buffer: TaskLogBuffer) -> None:
        super().__init__()
        self.buffer = buffer

    def emit(self, record: logging.LogRecord) -> None:
        self.buffer.append(record.levelname, self.format(record))


def build_task_logger(task_id: str) -> tuple[logging.Logger, TaskLogBuffer]:
    buffer = TaskLogBuffer(task_id)
    logger = logging.getLogger(f"tasks.{task_id}")
    logger.setLevel(logging.INFO)
    logger.propagate = True
    handler = TaskLogHandler(buffer)
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)
    return logger, buffer
