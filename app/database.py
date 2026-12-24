import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.search import rank_documents_bm25

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS knowledge (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        return connection

    def create_conversation(self, title: str) -> dict:
        now = utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO conversations (title, created_at, updated_at) VALUES (?, ?, ?)",
                (title, now, now),
            )
            row = connection.execute(
                "SELECT * FROM conversations WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_conversation(self, conversation_id: int) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_conversations(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM conversations ORDER BY updated_at DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def delete_conversation(self, conversation_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM conversations WHERE id = ?", (conversation_id,)
            )
            return cursor.rowcount > 0

    def add_message(self, conversation_id: int, role: str, content: str) -> dict:
        if role not in {"user", "assistant"}:
            raise ValueError("Invalid message role")
        now = utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (conversation_id, role, content, now),
            )
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
            row = connection.execute(
                "SELECT * FROM messages WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_messages(self, conversation_id: int) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def add_memory(self, kind: str, content: str, metadata: dict | None = None) -> dict:
        now = utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO memories (kind, content, metadata, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (kind, content, json.dumps(metadata or {}, ensure_ascii=False), now, now),
            )
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._memory_from_row(row)

    def _memory_from_row(self, row: sqlite3.Row) -> dict:
        item = dict(row)
        item["metadata"] = json.loads(item["metadata"])
        return item

    def list_memories(self, query: str = "", kind: str | None = None) -> list[dict]:
        with self._connect() as connection:
            if kind:
                rows = connection.execute(
                    "SELECT * FROM memories WHERE kind = ? ORDER BY updated_at DESC", (kind,)
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM memories ORDER BY updated_at DESC"
                ).fetchall()
        items = [self._memory_from_row(row) for row in rows]
        if not query.strip():
            return items
        ranked = rank_documents_bm25(
            query, [{"id": item["id"], "text": item["content"]} for item in items]
        )
        scores = {item["id"]: item["score"] for item in ranked}
        result = []
        for item in items:
            if item["id"] in scores:
                item["score"] = scores[item["id"]]
                result.append(item)
        return sorted(result, key=lambda item: item["score"], reverse=True)

    def update_memory(self, memory_id: int, content: str | None = None, metadata: dict | None = None) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            if not row:
                return None
            current = self._memory_from_row(row)
            new_content = content if content is not None else current["content"]
            new_metadata = metadata if metadata is not None else current["metadata"]
            connection.execute(
                "UPDATE memories SET content = ?, metadata = ?, updated_at = ? WHERE id = ?",
                (new_content, json.dumps(new_metadata, ensure_ascii=False), utc_now(), memory_id),
            )
            updated = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            return self._memory_from_row(updated)

    def delete_memory(self, memory_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cursor.rowcount > 0

    def export_memories(self) -> list[dict]:
        return self.list_memories()

    def add_knowledge(self, title: str, content: str, source: str = "") -> dict:
        now = utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO knowledge (title, content, source, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (title, content, source, now, now),
            )
            row = connection.execute(
                "SELECT * FROM knowledge WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def list_knowledge(self, query: str = "") -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM knowledge ORDER BY updated_at DESC"
            ).fetchall()
        items = [dict(row) for row in rows]
        if not query.strip():
            return items
        ranked = rank_documents_bm25(
            query,
            [{"id": item["id"], "text": f"{item['title']} {item['content']}"} for item in items],
        )
        scores = {item["id"]: item["score"] for item in ranked}
        result = []
        for item in items:
            if item["id"] in scores:
                item["score"] = scores[item["id"]]
                result.append(item)
        return sorted(result, key=lambda item: item["score"], reverse=True)

    def update_knowledge(
        self, knowledge_id: int, title: str | None = None, content: str | None = None, source: str | None = None
    ) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM knowledge WHERE id = ?", (knowledge_id,)
            ).fetchone()
            if not row:
                return None
            current = dict(row)
            connection.execute(
                "UPDATE knowledge SET title = ?, content = ?, source = ?, updated_at = ? WHERE id = ?",
                (
                    title if title is not None else current["title"],
                    content if content is not None else current["content"],
                    source if source is not None else current["source"],
                    utc_now(),
                    knowledge_id,
                ),
            )
            updated = connection.execute(
                "SELECT * FROM knowledge WHERE id = ?", (knowledge_id,)
            ).fetchone()
            return dict(updated)

    def delete_knowledge(self, knowledge_id: int) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM knowledge WHERE id = ?", (knowledge_id,))
            return cursor.rowcount > 0

    def retrieve_context(self, query: str, limit: int = 3) -> list[dict]:
        context = []
        for item in self.list_memories(query)[:limit]:
            context.append(
                {
                    "kind": "memory",
                    "title": item["kind"],
                    "content": item["content"],
                    "score": item.get("score", 0),
                }
            )
        for item in self.list_knowledge(query)[:limit]:
            context.append(
                {
                    "kind": "knowledge",
                    "title": item["title"],
                    "content": item["content"],
                    "score": item.get("score", 0),
                }
            )
        return context[:limit]
