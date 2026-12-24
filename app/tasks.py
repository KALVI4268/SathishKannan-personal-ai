import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.coding import CodingService

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    steps TEXT NOT NULL,
    status TEXT NOT NULL,
    current_step INTEGER NOT NULL DEFAULT 0,
    result TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checkpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    step INTEGER NOT NULL,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    command TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL,
    auto_approved INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    last_run TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER,
    schedule_id INTEGER,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TaskService:
    def __init__(self, path: str | Path, coding_service: CodingService):
        self.path = Path(path)
        self.coding_service = coding_service

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        return connection

    def create_task(self, title: str, steps: list[dict]) -> dict:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO tasks (title, steps, status, created_at, updated_at) VALUES (?, ?, 'pending', ?, ?)",
                (title, json.dumps(steps, ensure_ascii=False), now(), now()),
            )
            row = connection.execute("SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return self._task(row)

    def _task(self, row: sqlite3.Row) -> dict:
        item = dict(row)
        item["steps"] = json.loads(item["steps"])
        item["result"] = json.loads(item["result"]) if item["result"] else ""
        return item

    def get_task(self, task_id: int) -> dict | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return self._task(row) if row else None

    def list_tasks(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
            return [self._task(row) for row in rows]

    def _set_status(self, task_id: int, status: str, error: str = "") -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE tasks SET status = ?, error = ?, updated_at = ? WHERE id = ?",
                (status, error, now(), task_id),
            )

    def add_checkpoint(self, task_id: int, step: int, data: dict) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO checkpoints (task_id, step, data, created_at) VALUES (?, ?, ?, ?)",
                (task_id, step, json.dumps(data, ensure_ascii=False), now()),
            )

    def get_checkpoints(self, task_id: int) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM checkpoints WHERE task_id = ? ORDER BY id", (task_id,)
            ).fetchall()
            return [{**dict(row), "data": json.loads(row["data"])} for row in rows]

    def add_log(self, message: str, task_id: int | None = None, schedule_id: int | None = None) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO logs (task_id, schedule_id, message, created_at) VALUES (?, ?, ?, ?)",
                (task_id, schedule_id, message, now()),
            )

    def get_logs(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 100").fetchall()
            return [dict(row) for row in rows]

    def run_next(self, task_id: int, confirm: bool) -> dict:
        task = self.get_task(task_id)
        if not task:
            raise FileNotFoundError("Task not found.")
        if task["status"] in {"completed", "cancelled"}:
            raise ValueError("Task cannot run in its current status.")
        if not confirm:
            raise ValueError("Owner approval is required for every task step.")
        steps = task["steps"]
        index = task["current_step"]
        if index >= len(steps):
            self._set_status(task_id, "completed")
            return self.get_task(task_id)
        step = steps[index]
        action = step.get("action", "manual")
        if action == "command":
            result = self.coding_service.run_command(step["command"], confirm=True)
        elif action == "write_file":
            result = self.coding_service.write_file(step["path"], step["content"], confirm=True, backup=True)
        elif action == "read_file":
            result = self.coding_service.read_file(step["path"])
        elif action == "manual":
            result = {"status": "approved"}
        else:
            raise ValueError(f"Unsupported task action: {action}")
        self.add_checkpoint(task_id, index, result)
        self.add_log(f"Step {index + 1} completed", task_id=task_id)
        next_index = index + 1
        with self._connect() as connection:
            connection.execute(
                "UPDATE tasks SET current_step = ?, status = ?, result = ?, updated_at = ? WHERE id = ?",
                (next_index, "completed" if next_index >= len(steps) else "pending", json.dumps(result, ensure_ascii=False), now(), task_id),
            )
        return self.get_task(task_id)

    def pause_task(self, task_id: int) -> dict:
        self._set_status(task_id, "paused")
        return self.get_task(task_id)

    def resume_task(self, task_id: int) -> dict:
        self._set_status(task_id, "pending")
        return self.get_task(task_id)

    def retry_task(self, task_id: int) -> dict:
        self._set_status(task_id, "pending")
        return self.get_task(task_id)

    def cancel_task(self, task_id: int) -> dict:
        self._set_status(task_id, "cancelled")
        return self.get_task(task_id)

    def create_schedule(self, name: str, command: str, interval_seconds: int, auto_approved: bool, confirm: bool) -> dict:
        if auto_approved and not confirm:
            raise ValueError("Confirmation is required before enabling automatic commands.")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO schedules (name, command, interval_seconds, auto_approved, created_at) VALUES (?, ?, ?, ?, ?)",
                (name, command, interval_seconds, int(auto_approved), now()),
            )
            row = connection.execute("SELECT * FROM schedules WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def list_schedules(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM schedules ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def delete_schedule(self, schedule_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
            return cursor.rowcount > 0

    def run_due(self) -> list[dict]:
        current = datetime.now(timezone.utc)
        results = []
        for schedule in self.list_schedules():
            if not schedule["enabled"]:
                continue
            last_run = schedule["last_run"]
            due = True
            if last_run:
                last = datetime.fromisoformat(last_run)
                due = (current - last).total_seconds() >= schedule["interval_seconds"]
            if not due:
                continue
            if not schedule["auto_approved"]:
                self.add_log(f"Schedule {schedule['name']} requires owner approval", schedule_id=schedule["id"])
                results.append({"id": schedule["id"], "status": "approval_required"})
                continue
            try:
                result = self.coding_service.run_command(schedule["command"], confirm=True)
                self.add_log(f"Schedule {schedule['name']} finished with exit {result['exit_code']}", schedule_id=schedule["id"])
                results.append({"id": schedule["id"], "status": "completed", "result": result})
            except Exception as error:
                self.add_log(f"Schedule {schedule['name']} failed: {error}", schedule_id=schedule["id"])
                results.append({"id": schedule["id"], "status": "failed", "error": str(error)})
            with self._connect() as connection:
                connection.execute(
                    "UPDATE schedules SET last_run = ? WHERE id = ?", (current.isoformat(), schedule["id"])
                )
        return results


class AutomationService:
    def __init__(self, task_service: TaskService):
        self.task_service = task_service
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(30):
            self.task_service.run_due()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
