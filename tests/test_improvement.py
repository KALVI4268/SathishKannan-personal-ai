import json

import pytest

from app.evaluation import EvaluationService
from app.improvement import ImprovementLoopRunner, ImprovementLoopService


@pytest.fixture
def services(tmp_path):
    db_path = tmp_path / "evaluation.db"
    evaluation = EvaluationService(db_path)
    loop = ImprovementLoopService(db_path, evaluation)
    return evaluation, loop


def test_actionable_feedback_filters_low_ratings_and_corrections(services):
    evaluation, _ = services
    evaluation.add_feedback("good answer", None, 5)
    evaluation.add_feedback("bad answer", None, 1)
    evaluation.add_feedback("needs fix", "corrected text", 4)
    actionable = evaluation.list_actionable_feedback()
    messages = {item["message"] for item in actionable}
    assert messages == {"bad answer", "needs fix"}


def test_run_loop_drafts_proposal_and_insight_without_applying(services):
    evaluation, loop = services
    evaluation.add_feedback("bad answer", None, 1)
    evaluation.add_feedback("needs fix", "corrected text", 4)
    result = loop.run_loop()
    assert result["feedback_analyzed"] == 2
    assert result["proposals_created"] == 1
    assert result["insights_logged"] == 1
    proposals = evaluation.list_proposals()
    assert len(proposals) == 1
    assert proposals[0]["kind"] == "knowledge"
    assert proposals[0]["content"] == "corrected text"
    assert proposals[0]["status"] == "pending"
    assert "Owner review required" in proposals[0]["rationale"]
    logs = evaluation.list_research_logs()
    assert len(logs) == 1
    assert "Low-rated feedback" in logs[0]["topic"]
    items = loop.list_items()
    assert {item["action"] for item in items} == {"proposal", "insight"}


def test_run_loop_deduplicates_feedback(services):
    evaluation, loop = services
    evaluation.add_feedback("needs fix", "corrected text", 2)
    first = loop.run_loop()
    second = loop.run_loop()
    assert first["proposals_created"] == 1
    assert second["feedback_analyzed"] == 0
    assert second["proposals_created"] == 0
    assert len(evaluation.list_proposals()) == 1
    assert len(loop.list_runs()) == 2


def test_accuracy_trend(services):
    evaluation, loop = services
    assert loop._accuracy_trend() == "insufficient_data"
    evaluation.evaluate("m", [{"expected": "a"}], ["a"])
    evaluation.evaluate("m", [{"expected": "a"}], ["x"])
    assert loop._accuracy_trend() == "declined"
    evaluation.evaluate("m", [{"expected": "a"}], ["a"])
    assert loop._accuracy_trend() == "improved"
    evaluation.evaluate("m", [{"expected": "a"}], ["a"])
    assert loop._accuracy_trend() == "stable"


def test_runner_start_stop_and_status(services):
    _, loop = services
    runner = ImprovementLoopRunner(loop, interval_seconds=3600)
    runner.start()
    runner.start()
    assert runner.status()["running"] is True
    runner.stop()
    assert runner.status()["running"] is False
    assert runner.status()["recent_runs"] == []


def test_loop_run_record_shape(services):
    _, loop = services
    result = loop.run_loop()
    assert result["accuracy_trend"] == "insufficient_data"
    assert "Owner approval" in result["note"]
    runs = loop.list_runs()
    assert runs[0]["feedback_analyzed"] == 0
    assert json.loads(json.dumps(runs[0]))["proposals_created"] == 0
