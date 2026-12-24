class TaskPlanner:
    def plan(self, title: str, objective: str = "") -> list[dict]:
        text = f"{title} {objective}".lower()
        if any(word in text for word in {"test", "pytest", "compile", "code"}):
            return [
                {"action": "command", "command": "python -m compileall -q app", "description": "Compile Python files"},
                {"action": "command", "command": "python -m pytest -q", "description": "Run automated tests"},
            ]
        if any(word in text for word in {"research", "search", "web"}):
            return [
                {"action": "manual", "description": "Search public sources and verify publication dates"},
                {"action": "manual", "description": "Write a cited summary and save it to Knowledge"},
            ]
        if "backup" in text:
            return [{"action": "manual", "description": "Create a backup from the Backups panel"}]
        return [{"action": "manual", "description": objective.strip() or "Review and approve the next step"}]
