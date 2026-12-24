import asyncio

import pytest

from app.research_schedule import ResearchScheduleService


class FakeResearchService:
    async def run_research(self, query):
        return {
            "query": query,
            "sources": [
                {
                    "title": "Example [source]",
                    "url": "https://example.com",
                    "publication_date": None,
                    "verified": True,
                    "verification": "HTTP 200",
                }
            ],
            "summary": "Summary text.",
            "disclaimer": "AI-generated extractive summary.",
        }


class FailingResearchService:
    async def run_research(self, query):
        raise RuntimeError("network down")


@pytest.fixture
def service(tmp_path):
    return ResearchScheduleService(tmp_path / "research.db", tmp_path / "reports", FakeResearchService())


def test_create_schedule_requires_confirmation(service):
    with pytest.raises(ValueError):
        service.create_schedule("Daily news", "Tamil news", 3600, False)


def test_schedule_crud(service):
    created = service.create_schedule("Daily news", "Tamil news", 3600, True)
    assert created["name"] == "Daily news"
    assert len(service.list_schedules()) == 1
    assert service.get_schedule(created["id"])["query"] == "Tamil news"
    assert service.delete_schedule(created["id"]) is True
    assert service.delete_schedule(created["id"]) is False
    assert service.list_schedules() == []


def test_run_schedule_saves_report_and_run_record(service):
    created = service.create_schedule("Daily news", "Tamil news", 3600, True)
    result = asyncio.run(service.run_schedule(created["id"]))
    assert result["status"] == "completed"
    assert result["report"].startswith("report_")
    reports = service.list_reports()
    assert len(reports) == 1
    content = service.read_report(reports[0]["name"])
    assert "Research report: Daily news" in content
    assert "Summary text." in content
    assert "https://example.com" in content
    assert "AI-generated" in content
    runs = service.list_runs()
    assert runs[0]["status"] == "completed"
    assert runs[0]["report"] == result["report"]


def test_run_due_respects_interval(service):
    service.create_schedule("Daily news", "Tamil news", 3600, True)
    first = asyncio.run(service.run_due())
    assert len(first) == 1
    assert first[0]["status"] == "completed"
    second = asyncio.run(service.run_due())
    assert second == []


def test_run_schedule_unknown_id(service):
    with pytest.raises(FileNotFoundError):
        asyncio.run(service.run_schedule(999))


def test_run_schedule_failure_is_recorded(tmp_path):
    service = ResearchScheduleService(tmp_path / "research.db", tmp_path / "reports", FailingResearchService())
    created = service.create_schedule("Daily news", "Tamil news", 3600, True)
    result = asyncio.run(service.run_schedule(created["id"]))
    assert result["status"] == "failed"
    assert "network down" in result["error"]
    assert service.list_reports() == []
    assert service.list_runs()[0]["status"] == "failed"


def test_read_report_rejects_unsafe_names(service):
    with pytest.raises(ValueError):
        service.read_report("../secret.md")
    with pytest.raises(ValueError):
        service.read_report("report_x.md/extra")
    with pytest.raises(FileNotFoundError):
        service.read_report("report_missing_1.md")
