import asyncio
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.research import ResearchService

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    query TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_run TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_id INTEGER,
    query TEXT NOT NULL,
    status TEXT NOT NULL,
    report TEXT,
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""

MAX_REPORTS = 100
REPORT_NAME_PATTERN = re.compile(r"^report_[A-Za-z0-9_.-]+\.md$")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _markdown_text(value: str) -> str:
    return value.replace("\n", " ").replace("[", "\\[").replace("]", "\\]")


def render_report(schedule_name: str, query: str, result: dict, created_at: str) -> str:
    lines = [
        f"# Research report: {_markdown_text(schedule_name)}",
        "",
        f"- Query: {_markdown_text(query)}",
        f"- Run at: {created_at}",
        "",
        "## Summary",
        "",
        result["summary"],
        "",
        "## Sources",
        "",
    ]
    for source in result["sources"]:
        title = _markdown_text(source.get("title") or "Untitled")
        url = source.get("url") or ""
        verified = "verified" if source.get("verified") else "not verified"
        publication = source.get("publication_date") or "unknown date"
        if url.startswith(("http://", "https://")):
            lines.append(f"- [{title}]({url}) — {verified}; publication date: {publication}")
        else:
            lines.append(f"- {title} — {verified}; publication date: {publication}")
    lines += ["", f"_{result['disclaimer']}_", ""]
    return "\n".join(lines)


class ResearchScheduleService:
    def __init__(self, db_path: str | Path, report_dir: str | Path, research_service: ResearchService):
        self.db_path = Path(db_path)
        self.report_dir = Path(report_dir)
        self.research_service = research_service

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.executescript(SCHEMA)
        return connection

    def create_schedule(self, name: str, query: str, interval_seconds: int, confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Owner confirmation is required before enabling automatic research.")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO research_schedules (name, query, interval_seconds, created_at) VALUES (?, ?, ?, ?)",
                (name, query, interval_seconds, now()),
            )
            row = connection.execute(
                "SELECT * FROM research_schedules WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_schedule(self, schedule_id: int) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM research_schedules WHERE id = ?", (schedule_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_schedules(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM research_schedules ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def delete_schedule(self, schedule_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM research_schedules WHERE id = ?", (schedule_id,))
            return cursor.rowcount > 0

    def list_runs(self, limit: int = 50) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM research_runs ORDER BY id DESC LIMIT ?", (max(1, min(limit, 200)),)
            ).fetchall()
            return [dict(row) for row in rows]

    def list_reports(self) -> list[dict]:
        if not self.report_dir.exists():
            return []
        reports = []
        for path in sorted(self.report_dir.glob("report_*.md"), reverse=True)[:MAX_REPORTS]:
            reports.append(
                {
                    "name": path.name,
                    "size": path.stat().st_size,
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                }
            )
        return reports

    def read_report(self, filename: str) -> str:
        if not REPORT_NAME_PATTERN.match(filename):
            raise ValueError("Invalid report filename.")
        path = self.report_dir / filename
        if not path.is_file():
            raise FileNotFoundError("Report not found.")
        return path.read_text(encoding="utf-8")

    def _save_report(self, schedule_name: str, query: str, result: dict) -> str:
        self.report_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        safe_name = re.sub(r"[^A-Za-z0-9]+", "_", schedule_name).strip("_")[:40] or "research"
        filename = f"report_{safe_name}_{timestamp}.md"
        path = self.report_dir / filename
        path.write_text(render_report(schedule_name, query, result, now()), encoding="utf-8")
        return filename

    async def run_schedule(self, schedule_id: int) -> dict:
        schedule = self.get_schedule(schedule_id)
        if not schedule:
            raise FileNotFoundError("Research schedule not found.")
        created_at = now()
        try:
            result = await self.research_service.run_research(schedule["query"])
            filename = self._save_report(schedule["name"], schedule["query"], result)
            status = "completed"
            error = ""
        except Exception as caught:
            filename = None
            status = "failed"
            error = str(caught)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO research_runs (schedule_id, query, status, report, error, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (schedule_id, schedule["query"], status, filename, error, created_at),
            )
            connection.execute(
                "UPDATE research_schedules SET last_run = ? WHERE id = ?", (created_at, schedule_id)
            )
        return {"id": schedule_id, "status": status, "report": filename, "error": error}

    async def run_due(self) -> list[dict]:
        current = datetime.now(timezone.utc)
        results = []
        for schedule in self.list_schedules():
            if not schedule["enabled"]:
                continue
            last_run = schedule["last_run"]
            due = True
            if last_run:
                elapsed = (current - datetime.fromisoformat(last_run)).total_seconds()
                due = elapsed >= schedule["interval_seconds"]
            if not due:
                continue
            results.append(await self.run_schedule(schedule["id"]))
        return results


class ResearchScheduleRunner:
    def __init__(self, service: ResearchScheduleService, interval_seconds: int = 30):
        self.service = service
        self.interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_seconds):
            try:
                asyncio.run(self.service.run_due())
            except Exception:
                continue

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
