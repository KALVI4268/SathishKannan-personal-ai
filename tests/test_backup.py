import pytest

from app.activity import ActivityLog
from app.backup import BackupService
from app.search import rank_documents_bm25


def test_backup_create_list_and_restore(tmp_path):
    data_dir = tmp_path / "data"
    backup_dir = tmp_path / "backups"
    data_dir.mkdir()
    (data_dir / "settings.json").write_text("{}", encoding="utf-8")
    service = BackupService(data_dir, backup_dir)
    created = service.create_backup()
    assert created["files"] >= 1
    backups = service.list_backups()
    assert len(backups) == 1
    (data_dir / "settings.json").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError):
        service.restore_backup(backups[0]["name"], confirm=False)
    service.restore_backup(backups[0]["name"], confirm=True)
    assert (data_dir / "settings.json").read_text(encoding="utf-8") == "{}"


def test_activity_log(tmp_path):
    log = ActivityLog(tmp_path / "activity.log")
    log.record("GET /api/health")
    entries = log.list_entries()
    assert entries[0]["action"] == "GET /api/health"


def test_bm25_ranking():
    ranked = rank_documents_bm25(
        "Tamil",
        [{"id": 1, "text": "Tamil language"}, {"id": 2, "text": "Cooking rice"}],
    )
    assert ranked[0]["id"] == 1
