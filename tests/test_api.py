import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import SettingsStore
from app.database import Database
from app.documents import DocumentService
from app.coding import CodingService
from app.tasks import AutomationService, TaskService
from app.media import MediaService
from app.evaluation import EvaluationService
from app.backup import BackupService
from app.activity import ActivityLog


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "settings_store", SettingsStore(tmp_path / "settings.json"))
    monkeypatch.setattr(main, "database", Database(tmp_path / "personal_ai.db"))
    monkeypatch.setattr(main, "document_service", DocumentService(tmp_path / "documents"))
    workspace = tmp_path / "workspace"
    (workspace / "app").mkdir(parents=True)
    (workspace / "app" / "file.py").write_text("print('old')\n", encoding="utf-8")
    coding_service = CodingService(workspace, tmp_path / "backups")
    monkeypatch.setattr(main, "coding_service", coding_service)
    task_service = TaskService(tmp_path / "tasks.db", coding_service)
    monkeypatch.setattr(main, "task_service", task_service)
    monkeypatch.setattr(main, "automation_service", AutomationService(task_service))
    monkeypatch.setattr(main, "media_service", MediaService(tmp_path / "media"))
    monkeypatch.setattr(main, "evaluation_service", EvaluationService(tmp_path / "evaluation.db"))
    monkeypatch.setattr(main, "backup_service", BackupService(tmp_path / "data", tmp_path / "backups"))
    monkeypatch.setattr(main, "activity_log", ActivityLog(tmp_path / "activity.log"))
    monkeypatch.setattr(main, "DATA_DIR", tmp_path / "data")
    with TestClient(main.app) as test_client:
        yield test_client


def test_index(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Sathish AI" in response.text


def test_health_is_local_only(client, monkeypatch):
    async def fake_ping(base_url):
        return True

    monkeypatch.setattr(main.ollama, "ping", fake_ping)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["local_only"] is True
    assert response.json()["ollama_connected"] is True


def test_settings_round_trip(client):
    payload = main.AppSettings(ai_name="Test AI", language="tamil").model_dump()
    response = client.put("/api/settings", json=payload)
    assert response.status_code == 200
    assert client.get("/api/settings").json()["ai_name"] == "Test AI"
    assert client.get("/api/settings").json()["language"] == "tamil"


def test_pull_requires_confirmation(client):
    response = client.post("/api/models/pull", json={"model": "qwen2.5:0.5b", "confirm": False})
    assert response.status_code == 400


def test_pull_rejects_models_outside_catalog(client):
    response = client.post("/api/models/pull", json={"model": "large-model", "confirm": True})
    assert response.status_code == 400


def test_pull_enforces_ram_guard(client, monkeypatch):
    monkeypatch.setattr(main, "detect_hardware", lambda path: {"ram_total_gb": 8})
    response = client.post("/api/models/pull", json={"model": "qwen2.5:3b", "confirm": True})
    assert response.status_code == 400
    assert "16 GB" in response.json()["detail"]


def test_chat_requires_latest_user_message(client):
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "assistant", "content": "Hello"}]},
    )
    assert response.status_code == 400


def test_chat_rejects_empty_messages(client):
    response = client.post("/api/chat", json={"messages": []})
    assert response.status_code == 422


def test_chat_streams_installed_model(client, monkeypatch):
    async def fake_list_models(base_url):
        return [{"name": "qwen2.5:0.5b"}]

    async def fake_stream_chat(base_url, payload):
        assert payload["model"] == "qwen2.5:0.5b"
        assert payload["messages"][0]["role"] == "system"
        yield {"message": {"role": "assistant", "content": "Hello"}}
        yield {"done": True}

    monkeypatch.setattr(main.ollama, "list_models", fake_list_models)
    monkeypatch.setattr(main.ollama, "stream_chat", fake_stream_chat)
    response = client.post(
        "/api/chat",
        json={
            "messages": [{"role": "user", "content": "Hi"}],
            "model": "qwen2.5:0.5b",
        },
    )
    assert response.status_code == 200
    items = [json.loads(line) for line in response.text.splitlines() if line]
    assert items[0]["message"]["content"] == "Hello"
    assert items[-1]["done"] is True


def test_conversation_api(client):
    created = client.post("/api/conversations", json={"title": "Tamil chat"})
    assert created.status_code == 201
    conversation_id = created.json()["id"]
    assert client.get("/api/conversations").json()[0]["title"] == "Tamil chat"
    assert client.get(f"/api/conversations/{conversation_id}/messages").json() == []
    assert client.delete(f"/api/conversations/{conversation_id}").status_code == 200
    assert client.get(f"/api/conversations/{conversation_id}/messages").status_code == 404


def test_memory_and_knowledge_api(client):
    memory = client.post(
        "/api/memories",
        json={"kind": "personal", "content": "என் பெயர் Sathish", "metadata": {"source": "owner"}},
    )
    assert memory.status_code == 201
    memory_id = memory.json()["id"]
    assert client.get("/api/memories?q=Sathish").json()[0]["id"] == memory_id
    updated = client.put(f"/api/memories/{memory_id}", json={"content": "Updated memory"})
    assert updated.status_code == 200
    assert len(client.get("/api/memories/export").json()) == 1
    assert client.delete(f"/api/memories/{memory_id}").status_code == 200

    knowledge = client.post(
        "/api/knowledge",
        json={"title": "TNPSC", "content": "Tamil Nadu public service examination", "source": "owner"},
    )
    assert knowledge.status_code == 201
    knowledge_id = knowledge.json()["id"]
    assert client.get("/api/knowledge?q=TNPSC").json()[0]["id"] == knowledge_id
    assert client.put(f"/api/knowledge/{knowledge_id}", json={"source": "updated"}).status_code == 200
    assert client.delete(f"/api/knowledge/{knowledge_id}").status_code == 200


def test_chat_persists_conversation_and_uses_rag(client, monkeypatch):
    conversation_id = client.post("/api/conversations", json={"title": "RAG chat"}).json()["id"]
    client.post(
        "/api/knowledge",
        json={"title": "TNPSC", "content": "Tamil Nadu public service examination"},
    )

    async def fake_list_models(base_url):
        return [{"name": "qwen2.5:0.5b"}]

    async def fake_stream_chat(base_url, payload):
        system_content = payload["messages"][0]["content"]
        assert "Relevant local context" in system_content
        assert "TNPSC" in system_content
        yield {"message": {"role": "assistant", "content": "Vanakkam"}}
        yield {"done": True}

    monkeypatch.setattr(main.ollama, "list_models", fake_list_models)
    monkeypatch.setattr(main.ollama, "stream_chat", fake_stream_chat)
    response = client.post(
        "/api/chat",
        json={"conversation_id": conversation_id, "message": "TNPSC என்றால் என்ன?", "use_rag": True},
    )
    assert response.status_code == 200
    messages = client.get(f"/api/conversations/{conversation_id}/messages").json()
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[1]["content"] == "Vanakkam"


def test_document_api(client):
    root = main.document_service.root
    root.mkdir(parents=True, exist_ok=True)
    (root / "note.txt").write_text("First sentence. Second sentence.", encoding="utf-8")
    processed = client.post("/api/documents/process", json={"path": "note.txt"})
    assert processed.status_code == 200
    assert processed.json()["text"] == "First sentence. Second sentence."
    assert client.get("/api/documents/search?q=note").json() == ["note.txt"]
    summary = client.post("/api/documents/summarize", json={"text": "One sentence. Two sentences."})
    assert summary.status_code == 200
    assert summary.json()["summary"]
    questions = client.post(
        "/api/documents/parse-questions",
        json={"text": "1. Question?\nA) One\nB) Two\nC) Three\nD) Four\nAnswer: B"},
    )
    assert questions.json()["rows"][0][-1] == "2"
    excel = client.post(
        "/api/documents/excel",
        json={"rows": questions.json()["rows"], "output_name": "questions.xlsx", "question_format": True},
    )
    assert excel.status_code == 200
    assert (root / "questions.xlsx").exists()


def test_workspace_api(client):
    assert client.get("/api/workspace/files?directory=app").json() == ["app/file.py"]
    assert client.post("/api/workspace/read", json={"path": "app/file.py"}).json()["content"] == "print('old')\n"
    preview = client.post("/api/workspace/preview", json={"path": "app/file.py", "content": "print('new')\n"})
    assert "-print('old')" in preview.json()["diff"]
    assert client.post("/api/workspace/write", json={"path": "app/file.py", "content": "print('new')\n"}).status_code == 400
    written = client.post(
        "/api/workspace/write",
        json={"path": "app/file.py", "content": "print('new')\n", "confirm": True},
    )
    assert written.status_code == 200
    assert written.json()["backup"]
    command = client.post("/api/workspace/command", json={"command": "python -m compileall -q app", "confirm": True})
    assert command.status_code == 200
    assert command.json()["exit_code"] == 0


def test_task_and_schedule_api(client):
    created = client.post(
        "/api/tasks",
        json={"title": "Manual task", "steps": [{"action": "manual", "description": "Review"}]},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]
    assert client.post(f"/api/tasks/{task_id}/run", json={"confirm": False}).status_code == 400
    completed = client.post(f"/api/tasks/{task_id}/run", json={"confirm": True})
    assert completed.json()["status"] == "completed"
    assert len(client.get(f"/api/tasks/{task_id}/checkpoints").json()) == 1
    assert client.post(f"/api/tasks/{task_id}/pause").json()["status"] == "paused"
    assert client.post(f"/api/tasks/{task_id}/resume").json()["status"] == "pending"
    assert client.post(f"/api/tasks/{task_id}/cancel").json()["status"] == "cancelled"
    schedule = client.post(
        "/api/schedules",
        json={"name": "Compile", "command": "python -m compileall -q app", "interval_seconds": 30},
    )
    assert schedule.status_code == 201
    assert client.get("/api/schedules").json()[0]["name"] == "Compile"
    assert client.delete(f"/api/schedules/{schedule.json()['id']}").status_code == 200


def test_media_and_evaluation_api(client):
    assert client.get("/api/media/status").status_code == 200
    assert client.post("/api/media/tts", json={"text": "Hello"}).status_code == 400
    evaluated = client.post(
        "/api/evaluation/evaluate",
        json={"model": "test", "examples": [{"expected": "a"}], "responses": ["a"]},
    )
    assert evaluated.status_code == 200
    assert evaluated.json()["metrics"]["exact_match_accuracy"] == 1.0
    proposal = client.post(
        "/api/evaluation/proposals",
        json={"kind": "memory", "content": "Test memory", "rationale": "Test"},
    )
    assert proposal.status_code == 201
    approved = client.post(f"/api/evaluation/proposals/{proposal.json()['id']}/approve", json={"confirm": True})
    assert approved.status_code == 200
    assert client.get("/api/evaluation/resources").status_code == 200


def test_document_upload_api(client):
    response = client.post(
        "/api/documents/upload",
        files={"file": ("photo.png", b"fake-image", "image/png")},
        data={"ocr": "false"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["upload"]["extension"] == ".png"
    assert (main.document_service.root / data["path"]).exists()
    invalid = client.post(
        "/api/documents/upload",
        files={"file": ("bad.exe", b"bad", "application/octet-stream")},
    )
    assert invalid.status_code == 400


def test_backup_security_and_activity_api(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" in response.headers
    created = client.post("/api/backups/create")
    assert created.status_code == 201
    backups = client.get("/api/backups").json()
    assert len(backups) == 1
    filename = backups[0]["name"]
    assert client.post(f"/api/backups/{filename}/restore", json={"filename": filename, "confirm": False}).status_code == 400
    assert client.post(f"/api/backups/{filename}/restore", json={"filename": filename, "confirm": True}).status_code == 200
    activities = client.get("/api/activity").json()
    assert any(item["action"].startswith("GET /api/") for item in activities)


def test_task_plan_api(client):
    response = client.post("/api/tasks/plan", json={"title": "Run tests", "objective": "pytest"})
    assert response.status_code == 201
    assert response.json()["steps"][0]["action"] == "command"
    research = client.post("/api/tasks/plan", json={"title": "Web research", "objective": "search"})
    assert research.status_code == 201
    assert all(step["action"] == "manual" for step in research.json()["steps"])


def test_extracted_image_serving(client, monkeypatch, tmp_path):
    documents = tmp_path / "documents"
    extracted = documents / "extracted" / "book"
    extracted.mkdir(parents=True)
    (extracted / "1_pic.png").write_bytes(b"\x89PNG fake")
    monkeypatch.setattr(main, "DOCUMENT_DIR", documents)
    response = client.get("/api/documents/extracted-image", params={"path": "extracted/book/1_pic.png"})
    assert response.status_code == 200
    assert response.content == b"\x89PNG fake"
    blocked = client.get("/api/documents/extracted-image", params={"path": "../secret.png"})
    assert blocked.status_code == 400
    wrong_type = client.get("/api/documents/extracted-image", params={"path": "extracted/book/1_pic.txt"})
    assert wrong_type.status_code == 400


def test_append_conversation_message(client):
    created = client.post("/api/conversations", json={"title": "commands"}).json()
    conversation_id = created["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/messages",
        json={"role": "user", "content": "/image a beach"},
    )
    assert response.status_code == 201
    assistant = client.post(
        f"/api/conversations/{conversation_id}/messages",
        json={"role": "assistant", "content": "![beach](/api/media/images/image_1.png)"},
    )
    assert assistant.status_code == 201
    messages = client.get(f"/api/conversations/{conversation_id}/messages").json()
    assert [message["content"] for message in messages] == [
        "/image a beach",
        "![beach](/api/media/images/image_1.png)",
    ]
    invalid = client.post(
        f"/api/conversations/{conversation_id}/messages", json={"role": "system", "content": "x"}
    )
    assert invalid.status_code == 422
    missing = client.post("/api/conversations/999/messages", json={"role": "user", "content": "hi"})
    assert missing.status_code == 404
