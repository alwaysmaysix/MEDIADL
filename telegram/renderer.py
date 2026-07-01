from __future__ import annotations

from datetime import datetime, timezone

from core.task_state import TaskState

from .themes import engine_label


def format_bytes(value: float | int | None) -> str:
    if value is None:
        return "N/A"
    value = float(value)
    units = ["B", "KiB", "MiB", "GiB", "TiB"]
    for unit in units:
        if abs(value) < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TiB"


def format_duration(seconds: float | int | None) -> str:
    if seconds is None:
        return "N/A"
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def progress_bar(progress: float, width: int = 18) -> str:
    progress = max(0.0, min(100.0, progress))
    filled = int(width * progress / 100)
    return "█" * filled + "░" * (width - filled)


class TelegramTaskRenderer:
    divider = "━━━━━━━━━━━━━━━━━━━━━━"

    def render(self, state: TaskState) -> str:
        remaining = max(state.total_files - state.completed, 0) if state.total_files else 0
        updated_delta = datetime.now(timezone.utc) - state.updated_at

        lines = [
            self.divider,
            f"🚀 TASK #{state.task_id}",
            state.title,
            self.divider,
            "🔗 Source",
            _trim(state.source, 70),
            self.divider,
            "⚙ Engine",
            engine_label(state.engine),
            self.divider,
            "📄 Current File",
            f"{state.current_file_index or 0} / {state.total_files or '?'}",
            _trim(state.current_file or "Waiting for file...", 70),
            self.divider,
            progress_bar(state.progress),
            f"{state.progress:.2f}%",
            f"{format_bytes(state.downloaded_bytes)} / {format_bytes(state.total_bytes) if state.total_bytes else 'Unknown'}",
            self.divider,
            "⚡ Speed",
            f"{format_bytes(state.speed)}/s",
            "📈 Average",
            f"{format_bytes(state.average_speed)}/s",
            "🔥 Peak",
            f"{format_bytes(state.peak_speed)}/s",
            self.divider,
            "⏳ ETA",
            format_duration(state.eta),
            "⌛ Elapsed",
            format_duration(state.elapsed),
            self.divider,
            "📊 Statistics",
            f"Completed: {state.completed}",
            f"Remaining: {remaining}",
            f"Retries: {state.retries}",
            f"Skipped: {state.skipped}",
        ]

        detail_lines = self._details(state)
        if detail_lines:
            lines.extend([self.divider, "Details", *detail_lines])

        lines.extend(
            [
                self.divider,
                "💻 System",
                f"CPU: {state.cpu:.0f}%" if state.cpu is not None else "CPU: N/A",
                f"RAM: {format_bytes(state.ram)}",
                f"Disk: {format_bytes(state.disk)} Free",
                self.divider,
                f"Updated: {format_duration(updated_delta.total_seconds())} ago",
            ]
        )

        if state.warnings:
            lines.extend([self.divider, "Warnings", _trim(state.warnings[-1], 120)])
        if state.errors:
            lines.extend([self.divider, "Errors", _trim(state.errors[-1], 120)])
        return "\n".join(lines)

    @staticmethod
    def _details(state: TaskState) -> list[str]:
        rendered = []
        for key, value in state.details.items():
            if value is None or value == "":
                continue
            label = str(key).replace("_", " ").title()
            rendered.append(f"{label}: {value}")
        return rendered


def _trim(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: limit - 1] + "…"
