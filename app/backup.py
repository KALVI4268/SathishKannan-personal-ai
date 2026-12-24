import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path

MAX_BACKUP_FILES = 200
MAX_MEMBER_BYTES = 50 * 1024 * 1024


class BackupService:
    def __init__(self, data_dir: str | Path, backup_dir: str | Path):
        self.data_dir = Path(data_dir).resolve()
        self.backup_dir = Path(backup_dir).resolve()

    def list_backups(self) -> list[dict]:
        if not self.backup_dir.exists():
            return []
        backups = []
        for path in sorted(self.backup_dir.glob("backup_*.zip"), reverse=True):
            backups.append(
                {
                    "name": path.name,
                    "size": path.stat().st_size,
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                }
            )
        return backups

    def create_backup(self) -> dict:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        output_path = self.backup_dir / f"backup_{timestamp}.zip"
        files = []
        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(self.data_dir.rglob("*")):
                if not path.is_file() or self.backup_dir in path.parents:
                    continue
                if path.stat().st_size > MAX_MEMBER_BYTES:
                    continue
                relative = path.relative_to(self.data_dir)
                archive.write(path, relative)
                files.append(str(relative))
                if len(files) >= MAX_BACKUP_FILES:
                    break
        return {"path": str(output_path), "files": len(files), "size": output_path.stat().st_size}

    def restore_backup(self, filename: str, confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Explicit confirmation is required before restoring a backup.")
        if Path(filename).name != filename:
            raise ValueError("Invalid backup filename.")
        backup_path = self.backup_dir / filename
        if not backup_path.is_file():
            raise FileNotFoundError("Backup not found.")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        data_root = self.data_dir.resolve()
        with zipfile.ZipFile(backup_path) as archive:
            members = archive.infolist()
            if len(members) > 500:
                raise ValueError("Backup contains too many files.")
            for info in members:
                target = (data_root / info.filename).resolve()
                if target != data_root and data_root not in target.parents:
                    raise ValueError("Backup contains an unsafe path.")
                if info.file_size > MAX_MEMBER_BYTES:
                    raise ValueError("Backup member exceeds the size limit.")
            archive.extractall(data_root)
        return {"restored": len(members), "backup": filename}


class BackupScheduler:
    def __init__(self, service: BackupService, interval_seconds: int = 86400):
        self.service = service
        self.interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_seconds):
            self.service.create_backup()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
