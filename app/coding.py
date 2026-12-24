import difflib
import os
import shlex
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

FORBIDDEN_PARTS = {
    ".git",
    ".venv",
    "data",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
}
MAX_FILE_BYTES = 1024 * 1024
MAX_OUTPUT_CHARS = 20000


class CodingService:
    def __init__(self, root: str | Path, backup_root: str | Path):
        self.root = Path(root).resolve()
        self.backup_root = Path(backup_root).resolve()

    def _resolve(self, path: str, must_be_file: bool = True) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        candidate = candidate.resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError("Path must stay inside the coding workspace.")
        relative = candidate.relative_to(self.root)
        if any(part in FORBIDDEN_PARTS for part in relative.parts):
            raise ValueError("This path is restricted.")
        if must_be_file and not candidate.is_file():
            raise FileNotFoundError("File not found.")
        return candidate

    def list_files(self, directory: str = ".") -> list[str]:
        folder = self._resolve(directory, must_be_file=False)
        if not folder.is_dir():
            raise ValueError("Path is not a directory.")
        results = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(self.root)
            if any(part in FORBIDDEN_PARTS for part in relative.parts):
                continue
            results.append(relative.as_posix())
            if len(results) >= 200:
                break
        return results

    def read_file(self, path: str) -> dict:
        file_path = self._resolve(path)
        if file_path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("File exceeds the 1 MB workspace read limit.")
        return {
            "path": file_path.relative_to(self.root).as_posix(),
            "content": file_path.read_text(encoding="utf-8", errors="replace"),
        }

    def preview_write(self, path: str, content: str) -> dict:
        file_path = self._resolve(path, must_be_file=False)
        if file_path.exists() and file_path.is_dir():
            raise ValueError("Path is a directory.")
        relative = file_path.relative_to(self.root).as_posix()
        old_content = file_path.read_text(encoding="utf-8", errors="replace") if file_path.exists() else ""
        diff = "\n".join(
            difflib.unified_diff(
                old_content.splitlines(),
                content.splitlines(),
                fromfile=f"a/{relative}",
                tofile=f"b/{relative}",
                lineterm="",
            )
        )
        return {"path": relative, "exists": file_path.exists(), "diff": diff}

    def write_file(self, path: str, content: str, confirm: bool, backup: bool = True) -> dict:
        if not confirm:
            raise ValueError("Explicit confirmation is required before writing a file.")
        file_path = self._resolve(path, must_be_file=False)
        if file_path.exists() and file_path.is_dir():
            raise ValueError("Path is a directory.")
        relative = file_path.relative_to(self.root)
        backup_path = None
        if file_path.exists():
            if not backup:
                raise ValueError("A backup is required before overwriting a file.")
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
            backup_path = self.backup_root / relative.parent / f"{relative.name}.{timestamp}.bak"
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file_path, backup_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {
            "path": relative.as_posix(),
            "backup": backup_path.relative_to(self.backup_root).as_posix() if backup_path else None,
        }

    def delete_file(self, path: str, confirm: bool, backup: bool = True) -> dict:
        if not confirm:
            raise ValueError("Explicit confirmation is required before deleting a file.")
        file_path = self._resolve(path)
        relative = file_path.relative_to(self.root)
        backup_path = None
        if backup:
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
            backup_path = self.backup_root / relative.parent / f"{relative.name}.{timestamp}.bak"
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file_path, backup_path)
        elif backup is False:
            raise ValueError("A backup is required before deleting a file.")
        file_path.unlink()
        return {
            "path": relative.as_posix(),
            "backup": backup_path.relative_to(self.backup_root).as_posix() if backup_path else None,
        }

    def run_command(self, command: str, confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Explicit confirmation is required before running a command.")
        if any(operator in command for operator in [";", "|", "&", ">", "<", "`", "$"]):
            raise ValueError("Shell operators are not allowed.")
        try:
            arguments = shlex.split(command)
        except ValueError as error:
            raise ValueError("Invalid command.") from error
        if not arguments:
            raise ValueError("Command is empty.")
        python_prefixes = {("python", "-m", "pytest"), ("py", "-m", "pytest"), ("python", "-m", "compileall"), ("py", "-m", "compileall")}
        git_prefixes = {
            ("git", "status"),
            ("git", "diff"),
            ("git", "log"),
            ("git", "branch", "--show-current"),
            ("git", "rev-parse", "--show-toplevel"),
        }
        prefix = tuple(arguments[:3]) if tuple(arguments[:2]) in {("python", "-m"), ("py", "-m")} else tuple(arguments[:2])
        if prefix not in python_prefixes and prefix not in git_prefixes and tuple(arguments[:3]) not in git_prefixes:
            raise ValueError("Only approved test, compile, and read-only Git commands are allowed.")
        if any(flag in arguments for flag in ["--output", "-o", "--exec", "--ext-diff", "--textconv"]):
            raise ValueError("Command output redirection is not allowed.")
        try:
            result = subprocess.run(
                arguments,
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise RuntimeError(f"Command could not run: {error}") from error
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout[:MAX_OUTPUT_CHARS],
            "stderr": result.stderr[:MAX_OUTPUT_CHARS],
        }
