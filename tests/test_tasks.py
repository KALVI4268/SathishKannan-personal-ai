import pytest

from app.coding import CodingService
from app.tasks import TaskService


def make_service(tmp_path):
    root = tmp_path / "workspace"
    (root / "app").mkdir(parents=True)
    (root / "app" / "file.py").write_text("print('ok')\n", encoding="utf-8")
    coding = CodingService(root, tmp_path / "backups")
    return TaskService(tmp_path / "tasks.db", coding)


def test_task_steps_checkpoints_and_status(tmp_path):
    service = make_service(tmp_path)
    task = service.create_task("Manual task", [{"action": "manual", "description": "Review"}])
    with pytest.raises(ValueError):
        service.run_next(task["id"], confirm=False)
    completed = service.run_next(task["id"], confirm=True)
    assert completed["status"] == "completed"
    assert completed["current_step"] == 1
    assert len(service.get_checkpoints(task["id"])) == 1
    assert service.pause_task(task["id"])["status"] == "paused"
    assert service.resume_task(task["id"])["status"] == "pending"
    assert service.retry_task(task["id"])["status"] == "pending"
    assert service.cancel_task(task["id"])["status"] == "cancelled"


def test_command_task_and_schedule_approval(tmp_path):
    service = make_service(tmp_path)
    task = service.create_task(
        "Compile task",
        [{"action": "command", "command": "python -m compileall -q app"}],
    )
    result = service.run_next(task["id"], confirm=True)
    assert result["status"] == "completed"
    assert result["result"]["exit_code"] == 0

    manual_schedule = service.create_schedule("Manual schedule", "python -m compileall -q app", 30, False, False)
    assert service.run_due()[0]["status"] == "approval_required"
    automatic = service.create_schedule("Automatic schedule", "python -m compileall -q app", 30, True, True)
    results = service.run_due()
    assert any(item["id"] == automatic["id"] and item["status"] == "completed" for item in results)
    assert service.delete_schedule(manual_schedule["id"]) is True
    assert service.delete_schedule(automatic["id"]) is True


def test_unsafe_task_command_is_rejected(tmp_path):
    service = make_service(tmp_path)
    task = service.create_task("Unsafe", [{"action": "command", "command": "git push"}])
    with pytest.raises(ValueError):
        service.run_next(task["id"], confirm=True)
