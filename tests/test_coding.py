import pytest

from app.coding import CodingService


def make_service(tmp_path):
    root = tmp_path / "workspace"
    (root / "app").mkdir(parents=True)
    (root / "app" / "file.py").write_text("print('old')\n", encoding="utf-8")
    return CodingService(root, tmp_path / "backups")


def test_workspace_read_preview_write_and_backup(tmp_path):
    service = make_service(tmp_path)
    assert service.list_files("app") == ["app/file.py"]
    assert service.read_file("app/file.py")["content"] == "print('old')\n"
    preview = service.preview_write("app/file.py", "print('new')\n")
    assert "-print('old')" in preview["diff"]
    with pytest.raises(ValueError):
        service.write_file("app/file.py", "print('new')\n", confirm=False)
    result = service.write_file("app/file.py", "print('new')\n", confirm=True)
    assert result["backup"]
    assert service.read_file("app/file.py")["content"] == "print('new')\n"
    assert (tmp_path / "backups" / result["backup"]).exists()
    deleted = service.delete_file("app/file.py", confirm=True)
    assert deleted["backup"]
    with pytest.raises(FileNotFoundError):
        service.read_file("app/file.py")


def test_workspace_path_restrictions(tmp_path):
    service = make_service(tmp_path)
    with pytest.raises(ValueError):
        service.read_file("../outside.txt")
    with pytest.raises(ValueError):
        service.read_file(".git/config")


def test_command_confirmation_and_allowlist(tmp_path):
    service = make_service(tmp_path)
    with pytest.raises(ValueError):
        service.run_command("python -m compileall -q app", confirm=False)
    with pytest.raises(ValueError):
        service.run_command("git push", confirm=True)
    with pytest.raises(ValueError):
        service.run_command("python -m compileall -q app; echo bad", confirm=True)
    result = service.run_command("python -m compileall -q app", confirm=True)
    assert result["exit_code"] == 0
