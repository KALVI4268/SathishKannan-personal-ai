import pytest

from app.database import Database
from app.evaluation import EvaluationService


def test_evaluation_metrics_and_feedback(tmp_path):
    service = EvaluationService(tmp_path / "evaluation.db")
    result = service.evaluate(
        "test-model",
        [{"expected": "ஆம்"}, {"expected": "இல்லை"}],
        ["ஆம்", "தெரியாது"],
    )
    assert result["metrics"]["exact_match_accuracy"] == 0.5
    assert result["metrics"]["total"] == 2
    feedback = service.add_feedback("Wrong answer", "Correct answer", 2)
    assert feedback["rating"] == 2


def test_proposal_requires_owner_approval(tmp_path):
    service = EvaluationService(tmp_path / "evaluation.db")
    database = Database(tmp_path / "memory.db")
    proposal = service.create_proposal("memory", "Respond in Tamil", "Owner request")
    with pytest.raises(ValueError):
        service.approve_proposal(proposal["id"], confirm=False, database=database)
    result = service.approve_proposal(proposal["id"], confirm=True, database=database)
    assert result["status"] == "approved"
    assert database.list_memories()[0]["content"] == "Respond in Tamil"


def test_code_and_model_proposals_do_not_auto_apply(tmp_path):
    service = EvaluationService(tmp_path / "evaluation.db")
    database = Database(tmp_path / "memory.db")
    for kind in ["code", "model"]:
        proposal = service.create_proposal(kind, "Change", "Research")
        result = service.approve_proposal(proposal["id"], confirm=True, database=database)
        assert result["status"] == "manual_review_required"
    assert database.list_memories() == []


def test_research_log_and_resource_check(tmp_path):
    service = EvaluationService(tmp_path / "evaluation.db")
    service.add_research_log("LoRA", "Requires sufficient RAM and disk")
    assert service.list_research_logs()[0]["topic"] == "LoRA"
    resources = service.resource_check()
    assert "ram_total_gb" in resources
    assert "lora_recommended" in resources
