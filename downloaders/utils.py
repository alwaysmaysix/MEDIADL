from __future__ import annotations

import re
from datetime import timedelta


def parse_size_to_bytes(size_str: str | None) -> int:
    if not size_str:
        return 0
    match = re.match(r"([\d.]+)\s*([A-Za-z/]+)", size_str.strip())
    if not match:
        try:
            return int(float(size_str))
        except ValueError:
            return 0

    value = float(match.group(1))
    unit = match.group(2).lower().replace("/s", "")
    if unit.endswith("s"):
        unit = unit[:-1]
    units = {
        "b": 1,
        "kb": 1000,
        "mb": 1000**2,
        "gb": 1000**3,
        "tb": 1000**4,
        "kib": 1024,
        "mib": 1024**2,
        "gib": 1024**3,
        "tib": 1024**4,
    }
    return int(value * units.get(unit, 1))


def parse_eta(value: str | None) -> int | None:
    if not value:
        return None
    parts = [int(p) for p in value.split(":") if p.isdigit()]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return None


def format_time_hms(seconds: float | int | None) -> str:
    if seconds is None:
        return "N/A"
    try:
        seconds = int(seconds)
        td = timedelta(seconds=seconds)
        hours, remainder = divmod(td.total_seconds(), 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{int(hours)}h{int(minutes)}m{int(secs)}s"
    except Exception:
        return "N/A"
