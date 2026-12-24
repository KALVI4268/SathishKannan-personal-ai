import subprocess

import pytest

from app.git_service import GitService


def run(args, cwd):
    result = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result


@pytest.fixture
def repo(tmp_path):
    run(["init", "-b", "main"], tmp_path)
    run(["config", "user.email", "test@example.com"], tmp_path)
    run(["config", "user.name", "Test"], tmp_path)
    (tmp_path / "app.py").write_text("print('hello')\n", encoding="utf-8")
    run(["add", "app.py"], tmp_path)
    run(["commit", "-m", "initial"], tmp_path)
    return GitService(tmp_path)


def test_status_and_log(repo):
    status = repo.status()
    assert status["branch"] == "main"
    assert status["changes"] == []
    (repo.root / "app.py").write_text("print('changed')\n", encoding="utf-8")
    assert len(repo.status()["changes"]) == 1
    assert repo.log()[0].endswith("initial")
    assert "app.py" in repo.diff_stat()


def test_commit_blocked_on_main(repo):
    with pytest.raises(ValueError):
        repo.commit("change", ["app.py"], confirm=True)


def test_create_branch_requires_confirmation_and_valid_name(repo):
    with pytest.raises(ValueError):
        repo.create_branch("feature-x", confirm=False)
    with pytest.raises(ValueError):
        repo.create_branch("bad..name", confirm=True)
    with pytest.raises(ValueError):
        repo.create_branch("-force", confirm=True)
    result = repo.create_branch("feature-x", confirm=True)
    assert result["branch"] == "feature-x"
    assert repo.current_branch() == "feature-x"


def test_commit_on_feature_branch(repo):
    repo.create_branch("feature-x", confirm=True)
    (repo.root / "app.py").write_text("print('updated')\n", encoding="utf-8")
    with pytest.raises(ValueError):
        repo.commit("update", ["app.py"], confirm=False)
    result = repo.commit("update", ["app.py"], confirm=True)
    assert result["status"] == "committed"
    assert repo.log()[0].endswith("update")
    assert repo.status()["changes"] == []


def test_commit_validates_paths(repo):
    repo.create_branch("feature-x", confirm=True)
    with pytest.raises(ValueError):
        repo.commit("update", ["../outside.txt"], confirm=True)
    with pytest.raises(ValueError):
        repo.commit("update", [".venv/lib.py"], confirm=True)
    with pytest.raises(ValueError):
        repo.commit("update", [], confirm=True)
    with pytest.raises(FileNotFoundError):
        repo.commit("update", ["missing.py"], confirm=True)
