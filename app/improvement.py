import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.evaluation import EvaluationService

LOOP_SCHEMA = """
CREATE TABLE IF NOT EXISTS improvement_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_id INTEGER NOT NULL UNIQUE,
    action TEXT NOT NULL,
    reference_id INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS improvement_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_analyzed INTEGER NOT NULL,
    proposals_created INTEGER NOT NULL,
    insights_logged INTEGER NOT NULL,
    accuracy_trend TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""

MAX_FEEDBACK_PER_RUN = 20
DEFAULT_INTERVAL_SECONDS = 300


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ImprovementLoopService:
    def __init__(self, path: str | Path, evaluation_service: EvaluationService):
        self.path = Path(path)
        self.evaluation_service = evaluation_service

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.executescript(LOOP_SCHEMA)
        return connection

    def _accuracy_trend(self) -> str:
        recent = self.evaluation_service.recent_evaluations(2)
        if len(recent) < 2:
            return "insufficient_data"
        try:
            latest = json.loads(recent[0]["metrics"])["exact_match_accuracy"]
            previous = json.loads(recent[1]["metrics"])["exact_match_accuracy"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return "unknown"
        if latest > previous:
            return "improved"
        if latest < previous:
            return "declined"
        return "stable"

    def run_loop(self) -> dict:
        actionable = self.evaluation_service.list_actionable_feedback(MAX_FEEDBACK_PER_RUN)
        analyzed = 0
        proposals_created = 0
        insights_logged = 0
        for item in actionable:
            with self._connect() as connection:
                existing = connection.execute(
                    "SELECT 1 FROM improvement_items WHERE feedback_id = ?", (item["id"],)
                ).fetchone()
                if existing:
                    continue
                connection.execute(
                    "INSERT INTO improvement_items (feedback_id, action, created_at) VALUES (?, 'pending', ?)",
                    (item["id"], now()),
                )
            analyzed += 1
            if item["corrected_response"]:
                proposal = self.evaluation_service.create_proposal(
                    "knowledge",
                    item["corrected_response"],
                    f"Auto-drafted from feedback #{item['id']} (rating {item['rating']}). Owner review required before applying.",
                )
                action, reference_id = "proposal", proposal["id"]
                proposals_created += 1
            else:
                log = self.evaluation_service.add_research_log(
                    f"Low-rated feedback #{item['id']}", item["message"][:2000]
                )
                action, reference_id = "insight", log["id"]
                insights_logged += 1
            with self._connect() as connection:
                connection.execute(
                    "UPDATE improvement_items SET action = ?, reference_id = ? WHERE feedback_id = ?",
                    (action, reference_id, item["id"]),
                )
        trend = self._accuracy_trend()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO improvement_runs (feedback_analyzed, proposals_created, insights_logged, accuracy_trend, created_at) VALUES (?, ?, ?, ?, ?)",
                (analyzed, proposals_created, insights_logged, trend, now()),
            )
            run_id = cursor.lastrowid
        return {
            "id": run_id,
            "feedback_analyzed": analyzed,
            "proposals_created": proposals_created,
            "insights_logged": insights_logged,
            "accuracy_trend": trend,
            "note": "Proposals are drafts only. Owner approval is required before any change is applied.",
        }

    def list_runs(self, limit: int = 10) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM improvement_runs ORDER BY id DESC LIMIT ?", (max(1, min(limit, 50)),)
            ).fetchall()
            return [dict(row) for row in rows]

    def list_items(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM improvement_items ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]


class ImprovementLoopRunner:
    def __init__(self, service: ImprovementLoopService, interval_seconds: int = DEFAULT_INTERVAL_SECONDS):
        self.service = service
        self.interval_seconds = interval_seconds
        self.last_result = None
        self.last_error = ""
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
                self.last_result = self.service.run_loop()
                self.last_error = ""
            except Exception as error:
                self.last_error = str(error)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def status(self) -> dict:
        running = bool(self._thread and self._thread.is_alive())
        return {
            "running": running,
            "interval_seconds": self.interval_seconds,
            "last_result": self.last_result,
            "last_error": self.last_error,
            "recent_runs": self.service.list_runs(5),
        }
