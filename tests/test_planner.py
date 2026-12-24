from app.planner import TaskPlanner


def test_planner_generates_safe_steps():
    planner = TaskPlanner()
    test_steps = planner.plan("Run tests", "pytest")
    assert test_steps[0]["action"] == "command"
    assert "pytest" in test_steps[-1]["command"]
    research_steps = planner.plan("Web research", "search sources")
    assert all(step["action"] == "manual" for step in research_steps)
    default_steps = planner.plan("Personal task", "Review")
    assert default_steps[0]["action"] == "manual"
