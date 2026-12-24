import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import psutil

SCHEMA = """
CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model TEXT NOT NULL,
    metrics TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL,
    corrected_response TEXT,
    rating INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    rationale TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    findings TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


LOW_RATING_MAX = 2


class EvaluationService:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.executescript(SCHEMA)
        return connection

    def evaluate(self, model: str, examples: list[dict], responses: list[str]) -> dict:
        if len(examples) != len(responses) or not examples:
            raise ValueError("Examples and responses must have the same non-zero length.")
        correct = sum(
            1
            for example, response in zip(examples, responses)
            if str(example.get("expected", "")).strip() == response.strip()
        )
        metrics = {
            "exact_match_accuracy": round(correct / len(examples), 4),
            "correct": correct,
            "total": len(examples),
        }
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO evaluations (model, metrics, created_at) VALUES (?, ?, ?)",
                (model, json.dumps(metrics), now()),
            )
            evaluation_id = cursor.lastrowid
        return {"id": evaluation_id, "model": model, "metrics": metrics}

    def add_feedback(self, message: str, corrected_response: str | None, rating: int | None) -> dict:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO feedback (message, corrected_response, rating, created_at) VALUES (?, ?, ?, ?)",
                (message, corrected_response, rating, now()),
            )
            row = connection.execute("SELECT * FROM feedback WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def create_proposal(self, kind: str, content: str, rationale: str) -> dict:
        if kind not in {"memory", "knowledge", "code", "model"}:
            raise ValueError("Unsupported proposal kind.")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO proposals (kind, content, rationale, created_at) VALUES (?, ?, ?, ?)",
                (kind, content, rationale, now()),
            )
            row = connection.execute("SELECT * FROM proposals WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def list_proposals(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM proposals ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def list_actionable_feedback(self, limit: int = 20) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM feedback WHERE rating <= ? OR corrected_response IS NOT NULL ORDER BY id DESC LIMIT ?",
                (LOW_RATING_MAX, max(1, min(limit, 100))),
            ).fetchall()
            return [dict(row) for row in rows]

    def recent_evaluations(self, limit: int = 2) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM evaluations ORDER BY id DESC LIMIT ?", (max(1, min(limit, 50)),)
            ).fetchall()
            return [dict(row) for row in rows]

    def approve_proposal(self, proposal_id: int, confirm: bool, database) -> dict:
        if not confirm:
            raise ValueError("Owner confirmation is required before applying an improvement.")
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
            if not row:
                raise FileNotFoundError("Proposal not found.")
            proposal = dict(row)
            if proposal["status"] != "pending":
                raise ValueError("Proposal is not pending.")
            if proposal["kind"] == "memory":
                database.add_memory("personal", proposal["content"], {"proposal_id": proposal_id})
            elif proposal["kind"] == "knowledge":
                database.add_knowledge("Improvement", proposal["content"], proposal["rationale"])
            else:
                return {"id": proposal_id, "status": "manual_review_required"}
            connection.execute("UPDATE proposals SET status = 'approved' WHERE id = ?", (proposal_id,))
            return {"id": proposal_id, "status": "approved"}

    def add_research_log(self, topic: str, findings: str) -> dict:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO research_logs (topic, findings, created_at) VALUES (?, ?, ?)",
                (topic, findings, now()),
            )
            row = connection.execute("SELECT * FROM research_logs WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    def list_research_logs(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM research_logs ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def resource_check(self) -> dict:
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(str(self.path.parent))
        ram_gb = round(memory.total / (1024**3), 2)
        disk_free_gb = round(disk.free / (1024**3), 2)
        return {
            "ram_total_gb": ram_gb,
            "disk_free_gb": disk_free_gb,
            "lora_recommended": ram_gb >= 16 and disk_free_gb >= 20,
            "note": "From-scratch pretraining needs substantially more compute; this check is only for LoRA research.",
        }
