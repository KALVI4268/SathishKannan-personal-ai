"""Safe voice command parsing and execution.

Only an allowlist of local actions can be triggered by transcribed voice
text. Navigation, theme, and new-chat actions run in the browser. Backup and
test actions require explicit owner confirmation. Arbitrary shell commands,
folder opening, and file changes are never supported.
"""

NEW_CHAT_KEYWORDS = {"new chat", "புதிய சாட்", "புதிய chat", "start a new chat", "புதிய உரையாடல்"}
DARK_KEYWORDS = {"dark mode", "dark", "கருப்பு", "டார்க் மோட்"}
LIGHT_KEYWORDS = {"light mode", "light", "வெளிச்சம்", "லைட் மோட்"}
BACKUP_KEYWORDS = {"create backup", "backup now", "backup create", "புதிய காப்பு", "காப்பு எடு"}
RUN_TESTS_KEYWORDS = {"run tests", "run pytest", "சோதனை நடத்து", "நடத்து சோதனை"}
SUMMARY_KEYWORDS = {"summary", "சுருக்கம்", "status report", "ஸ்டேட்டஸ்"}

VIEWS = {
    "chat": {"chat", "சாட்"},
    "history": {"history", "வரலாறு"},
    "memory": {"memory", "நினைவு"},
    "knowledge": {"knowledge", "அறிவு"},
    "files": {"files", "file", "கோப்பு", "பைல்"},
    "coding": {"coding", "கோடிங்"},
    "tasks": {"tasks", "task", "பணி"},
    "research": {"research", "ஆராய்ச்சி"},
    "media": {"media", "மீடியா"},
    "evaluation": {"evaluation", "மதிப்பீடு"},
    "backups": {"backups", "காப்புகள்"},
    "models": {"models", "model", "மாதிரி"},
    "settings": {"settings", "அமைப்புகள்"},
    "hardware": {"hardware", "ஹார்ட்வேர்"},
}

UNKNOWN_MESSAGE = (
    "Voice command not recognized. Try 'open chat', 'show tasks', 'dark mode', "
    "'create backup', 'run tests', or 'summary'."
)


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _matches(normalized: str, keywords: set[str]) -> bool:
    return any(keyword in normalized for keyword in keywords)


class VoiceCommandService:
    def __init__(self, backup_service=None, coding_service=None, summary_provider=None):
        self.backup_service = backup_service
        self.coding_service = coding_service
        self.summary_provider = summary_provider

    def parse(self, text: str) -> dict | None:
        normalized = _normalize(text)
        if not normalized:
            return None
        if _matches(normalized, NEW_CHAT_KEYWORDS):
            return {"action": "new_chat"}
        if _matches(normalized, DARK_KEYWORDS):
            return {"action": "theme", "theme": "dark"}
        if _matches(normalized, LIGHT_KEYWORDS):
            return {"action": "theme", "theme": "light"}
        if _matches(normalized, BACKUP_KEYWORDS):
            return {"action": "backup"}
        if _matches(normalized, RUN_TESTS_KEYWORDS):
            return {"action": "run_tests"}
        if _matches(normalized, SUMMARY_KEYWORDS):
            return {"action": "summary"}
        for view, keywords in VIEWS.items():
            if _matches(normalized, keywords):
                return {"action": "navigate", "view": view}
        return None

    def execute(self, text: str, confirm: bool = False) -> dict:
        command = self.parse(text)
        if command is None:
            return {"status": "unknown", "message": UNKNOWN_MESSAGE}
        action = command["action"]
        if action == "navigate":
            return {
                "status": "ui",
                "ui": {"type": "navigate", "view": command["view"]},
                "message": f"Opening {command['view']}.",
            }
        if action == "theme":
            return {
                "status": "ui",
                "ui": {"type": "theme", "theme": command["theme"]},
                "message": f"Switching to {command['theme']} mode.",
            }
        if action == "new_chat":
            return {"status": "ui", "ui": {"type": "new_chat"}, "message": "Starting a new chat."}
        if action == "summary":
            if self.summary_provider is None:
                raise RuntimeError("Summary is not configured.")
            return {"status": "done", "message": self.summary_provider()}
        if action == "backup":
            if not confirm:
                raise ValueError("Owner confirmation is required before creating a backup.")
            if self.backup_service is None:
                raise RuntimeError("Backup service is not configured.")
            result = self.backup_service.create_backup()
            return {
                "status": "done",
                "message": f"Backup created with {result['files']} files.",
                "result": result,
            }
        if action == "run_tests":
            if not confirm:
                raise ValueError("Owner confirmation is required before running tests.")
            if self.coding_service is None:
                raise RuntimeError("Coding service is not configured.")
            result = self.coding_service.run_command("python -m pytest -q", confirm=True)
            return {
                "status": "done",
                "message": f"Tests finished with exit code {result.get('exit_code')}.",
                "result": result,
            }
        return {"status": "unknown", "message": UNKNOWN_MESSAGE}
