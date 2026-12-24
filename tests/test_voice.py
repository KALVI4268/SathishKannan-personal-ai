import pytest

from app.media import MediaService
from app.voice import UNKNOWN_MESSAGE, VoiceCommandService


class FakeBackupService:
    def __init__(self):
        self.calls = 0

    def create_backup(self):
        self.calls += 1
        return {"files": 3, "size": 100}


class FakeCodingService:
    def __init__(self):
        self.commands = []

    def run_command(self, command, confirm):
        self.commands.append((command, confirm))
        return {"exit_code": 0}


@pytest.fixture
def service():
    return VoiceCommandService(FakeBackupService(), FakeCodingService(), lambda: "1 active task(s).")


def test_parse_navigation_english_and_tamil(service):
    assert service.parse("open chat") == {"action": "navigate", "view": "chat"}
    assert service.parse("show tasks") == {"action": "navigate", "view": "tasks"}
    assert service.parse("காட்டு ஆராய்ச்சி") == {"action": "navigate", "view": "research"}
    assert service.parse("அமைப்புகள்") == {"action": "navigate", "view": "settings"}


def test_parse_theme_new_chat_and_summary(service):
    assert service.parse("dark mode") == {"action": "theme", "theme": "dark"}
    assert service.parse("வெளிச்சம்") == {"action": "theme", "theme": "light"}
    assert service.parse("new chat") == {"action": "new_chat"}
    assert service.parse("summary") == {"action": "summary"}
    assert service.parse("சுருக்கம்") == {"action": "summary"}


def test_parse_backup_and_tests(service):
    assert service.parse("create backup") == {"action": "backup"}
    assert service.parse("run tests") == {"action": "run_tests"}


def test_parse_unknown(service):
    assert service.parse("delete everything") is None
    assert service.parse("") is None
    result = service.execute("delete everything")
    assert result["status"] == "unknown"
    assert result["message"] == UNKNOWN_MESSAGE


def test_ui_actions_do_not_require_confirmation(service):
    result = service.execute("open chat")
    assert result["status"] == "ui"
    assert result["ui"] == {"type": "navigate", "view": "chat"}
    result = service.execute("dark mode")
    assert result["ui"] == {"type": "theme", "theme": "dark"}
    result = service.execute("new chat")
    assert result["ui"] == {"type": "new_chat"}


def test_backup_requires_confirmation(service):
    with pytest.raises(ValueError):
        service.execute("create backup", confirm=False)
    assert service.backup_service.calls == 0
    result = service.execute("create backup", confirm=True)
    assert result["status"] == "done"
    assert service.backup_service.calls == 1


def test_run_tests_requires_confirmation_and_allowlist(service):
    with pytest.raises(ValueError):
        service.execute("run tests", confirm=False)
    result = service.execute("run tests", confirm=True)
    assert result["status"] == "done"
    assert service.coding_service.commands == [("python -m pytest -q", True)]


def test_summary_uses_provider(service):
    result = service.execute("summary")
    assert result["status"] == "done"
    assert result["message"] == "1 active task(s)."


def test_media_voice_upload_lifecycle(tmp_path):
    media = MediaService(tmp_path)
    name = media.save_voice_upload(b"RIFF fake wav data")
    assert name.startswith("voice_") and name.endswith(".wav")
    assert (tmp_path / name).is_file()
    with pytest.raises(ValueError):
        media.delete_voice_upload("../secret.wav")
    with pytest.raises(ValueError):
        media.delete_voice_upload("other.wav")
    media.delete_voice_upload(name)
    assert not (tmp_path / name).exists()
