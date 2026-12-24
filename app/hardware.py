import platform
import subprocess
from pathlib import Path

import psutil

from app.catalog import recommend_context_length, recommend_model


def detect_gpus() -> list[str]:
    if platform.system() != "Windows":
        return []
    command = [
        "powershell",
        "-NoProfile",
        "-Command",
        "Get-CimInstance Win32_Videocontroller | ForEach-Object { $_.Name }",
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def detect_hardware(data_dir: str | Path) -> dict:
    data_path = Path(data_dir)
    data_path.mkdir(parents=True, exist_ok=True)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(str(data_path))
    ram_total_gb = round(memory.total / (1024**3), 2)
    ram_available_gb = round(memory.available / (1024**3), 2)
    return {
        "platform": platform.system(),
        "processor": platform.processor() or platform.uname().processor or "Unknown",
        "cpu_count": psutil.cpu_count(logical=True) or 1,
        "ram_total_gb": ram_total_gb,
        "ram_available_gb": ram_available_gb,
        "gpus": detect_gpus(),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "recommended_model": recommend_model(ram_total_gb),
        "recommended_context_length": recommend_context_length(ram_total_gb),
    }
