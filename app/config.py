import json
from pathlib import Path

from pydantic import ValidationError

from app.schemas import AppSettings

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SETTINGS_PATH = DATA_DIR / "settings.json"
DB_PATH = DATA_DIR / "personal_ai.db"
DOCUMENT_DIR = DATA_DIR / "documents"
WORKSPACE_ROOT = BASE_DIR
BACKUP_DIR = DATA_DIR / "backups"
TASK_DB_PATH = DATA_DIR / "tasks.db"
MEDIA_DIR = DATA_DIR / "media"
IMAGE_DIR = MEDIA_DIR / "images"
MATH_DIR = MEDIA_DIR / "math"
DASHBOARD_DIR = DATA_DIR / "dashboard"
EVALUATION_DB_PATH = DATA_DIR / "evaluation.db"
ACTIVITY_LOG_PATH = DATA_DIR / "activity.log"
RESEARCH_DB_PATH = DATA_DIR / "research.db"
RESEARCH_REPORT_DIR = DATA_DIR / "research_reports"


class SettingsStore:
    def __init__(self, path: str | Path = SETTINGS_PATH):
        self.path = Path(path)

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return AppSettings.model_validate(raw)
        except (OSError, json.JSONDecodeError, ValidationError):
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(settings.model_dump(), indent=2, ensure_ascii=False) + "\n"
        self.path.write_text(content, encoding="utf-8")
