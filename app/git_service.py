import re
import subprocess
from pathlib import Path

BLOCKED_BRANCHES = {"main", "master"}
GENERATED_DIRS = {".git", ".venv", "__pycache__", "node_modules"}
BRANCH_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")


class GitService:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def _run(self, args: list[str]) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "Git command failed.")
        return result.stdout

    def current_branch(self) -> str:
        return self._run(["branch", "--show-current"]).strip()

    def status(self) -> dict:
        porcelain = self._run(["status", "--porcelain"]).strip()
        return {
            "branch": self.current_branch(),
            "changes": porcelain.splitlines() if porcelain else [],
        }

    def diff_stat(self) -> str:
        return self._run(["diff", "--stat"]) + self._run(["diff", "--cached", "--stat"])

    def log(self, limit: int = 10) -> list[str]:
        return self._run(["log", f"-{max(1, min(limit, 50))}", "--oneline"]).splitlines()

    def _validate_paths(self, paths: list[str]) -> None:
        if not paths:
            raise ValueError("At least one file path is required.")
        for raw in paths:
            candidate = (self.root / raw).resolve()
            if candidate != self.root and self.root not in candidate.parents:
                raise ValueError(f"Path escapes the workspace: {raw}")
            if any(part in GENERATED_DIRS for part in candidate.parts):
                raise ValueError(f"Generated paths cannot be committed: {raw}")
            if not candidate.exists():
                raise FileNotFoundError(f"Path not found: {raw}")

    def create_branch(self, name: str, confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Owner confirmation is required before creating a branch.")
        name = name.strip()
        if not BRANCH_NAME_PATTERN.fullmatch(name) or ".." in name or name.endswith(("/", ".")):
            raise ValueError("Invalid branch name.")
        self._run(["checkout", "-b", name])
        return {"status": "created", "branch": name}

    def commit(self, message: str, paths: list[str], confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Owner confirmation is required before committing.")
        message = message.strip()
        if not message:
            raise ValueError("Commit message is required.")
        branch = self.current_branch()
        if branch in BLOCKED_BRANCHES:
            raise ValueError("Direct commits to main/master are blocked. Create a feature branch first.")
        self._validate_paths(paths)
        self._run(["add", "--", *paths])
        self._run(["commit", "-m", message])
        return {"status": "committed", "branch": branch, "message": message}
