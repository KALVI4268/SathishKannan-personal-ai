import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

SNAPSHOT_NAME_PATTERN = re.compile(r"^snapshot_[A-Za-z0-9_.-]+\.md$")
MAX_SNAPSHOTS = 100


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def render_markdown(data: dict) -> str:
    system = data["system"]
    hardware = data["hardware"]
    tasks = data["tasks"]
    research = data["research"]
    backups = data["backups"]
    activity = data["activity"]
    improvement = data["improvement"]
    return "\n".join(
        [
            "# Sathish AI — Autonomous dashboard snapshot",
            "",
            f"- Generated at: {data['generated_at']}",
            "",
            "## System",
            "",
            f"- Status: {system['status']}",
            f"- Ollama connected: {system['ollama_connected']}",
            f"- RAM: {hardware['ram_total_gb']} GB total, {hardware['ram_available_gb']} GB available",
            f"- Recommended model: {hardware['recommended_model']}",
            "",
            "## Tasks and research",
            "",
            f"- Active tasks: {tasks['active']}",
            f"- Command schedules: {tasks['schedules']}",
            f"- Scheduled research: {research['schedules']}",
            f"- Saved research reports: {research['reports']}",
            "",
            "## Backups and security",
            "",
            f"- Available backups: {backups['count']}",
            f"- Recent activity entries: {activity['entries']}",
            "",
            "## Improvement",
            "",
            f"- Pending proposals: {improvement['pending_proposals']}",
            f"- Accuracy trend: {improvement['accuracy_trend']}",
            "",
        ]
    )


class DashboardService:
    def __init__(self, root: str | Path, collector: Callable[[], dict]):
        self.root = Path(root)
        self.collector = collector

    def live(self, ollama_connected: bool) -> dict:
        data = self.collector()
        data["system"] = {"status": "ok", "ollama_connected": ollama_connected}
        data["generated_at"] = now()
        return data

    def save_snapshot(self, ollama_connected: bool) -> dict:
        data = self.live(ollama_connected)
        self.root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        name = f"snapshot_{timestamp}.md"
        (self.root / name).write_text(render_markdown(data), encoding="utf-8")
        return {"name": name, "data": data}

    def list_snapshots(self) -> list[dict]:
        if not self.root.exists():
            return []
        snapshots = []
        for path in sorted(self.root.glob("snapshot_*.md"), reverse=True)[:MAX_SNAPSHOTS]:
            snapshots.append(
                {
                    "name": path.name,
                    "size": path.stat().st_size,
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                }
            )
        return snapshots

    def read_snapshot(self, name: str) -> str:
        if not SNAPSHOT_NAME_PATTERN.match(name):
            raise ValueError("Invalid snapshot filename.")
        path = self.root / name
        if not path.is_file():
            raise FileNotFoundError("Snapshot not found.")
        return path.read_text(encoding="utf-8")
