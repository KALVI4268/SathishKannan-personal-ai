import pytest

from app.dashboard import DashboardService, render_markdown


def collector():
    return {
        "hardware": {
            "ram_total_gb": 8.0,
            "ram_available_gb": 4.0,
            "recommended_model": "qwen2.5:0.5b",
            "recommended_context_length": 2048,
        },
        "tasks": {"active": 2, "schedules": 1},
        "research": {"schedules": 3, "reports": 5},
        "backups": {"count": 4},
        "activity": {"entries": 42},
        "improvement": {"pending_proposals": 1, "accuracy_trend": "improved"},
    }


@pytest.fixture
def service(tmp_path):
    return DashboardService(tmp_path / "dashboard", collector)


def test_live_adds_system_and_timestamp(service):
    data = service.live(ollama_connected=True)
    assert data["system"] == {"status": "ok", "ollama_connected": True}
    assert data["generated_at"]
    assert data["tasks"]["active"] == 2


def test_snapshot_save_list_and_read(service):
    result = service.save_snapshot(ollama_connected=False)
    assert result["name"].startswith("snapshot_")
    snapshots = service.list_snapshots()
    assert len(snapshots) == 1
    content = service.read_snapshot(result["name"])
    assert "Autonomous dashboard snapshot" in content
    assert "Active tasks: 2" in content
    assert "Accuracy trend: improved" in content
    assert "Ollama connected: False" in content


def test_snapshot_rejects_unsafe_names(service):
    with pytest.raises(ValueError):
        service.read_snapshot("../secret.md")
    with pytest.raises(FileNotFoundError):
        service.read_snapshot("snapshot_missing_1.md")


def test_render_markdown_shape():
    data = collector()
    data["system"] = {"status": "ok", "ollama_connected": True}
    data["generated_at"] = "2026-01-01T00:00:00+00:00"
    markdown = render_markdown(data)
    for section in ["## System", "## Tasks and research", "## Backups and security", "## Improvement"]:
        assert section in markdown
