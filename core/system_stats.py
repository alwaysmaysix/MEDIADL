from __future__ import annotations

import shutil
from pathlib import Path


def read_system_stats(path: Path) -> dict[str, float | None]:
    cpu = ram = None
    try:
        import psutil

        cpu = float(psutil.cpu_percent(interval=None))
        ram = float(psutil.virtual_memory().used)
    except Exception:
        pass

    try:
        disk = float(shutil.disk_usage(path).free)
    except Exception:
        disk = None

    return {"cpu": cpu, "ram": ram, "disk": disk}
