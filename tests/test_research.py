import asyncio
import socket

import pytest

from app.research import ResearchService, parse_html, validate_url


def test_public_url_and_private_block(monkeypatch):
    def public_dns(host, port, type=socket.SOCK_STREAM):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(socket, "getaddrinfo", public_dns)
    validate_url("https://example.com/page")

    def private_dns(host, port, type=socket.SOCK_STREAM):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

    monkeypatch.setattr(socket, "getaddrinfo", private_dns)
    with pytest.raises(ValueError):
        validate_url("http://localhost/admin")
    with pytest.raises(ValueError):
        validate_url("file:///etc/passwd")


def test_parse_html_extracts_content_and_date():
    parsed = parse_html(
        "<html><head><title>Example</title><meta property='article:published_time' content='2026-01-01'><style>hidden</style></head><body><p>Public text</p><script>bad()</script></body></html>"
    )
    assert parsed["title"] == "Example"
    assert "Public text" in parsed["text"]
    assert "hidden" not in parsed["text"]
    assert "bad()" not in parsed["text"]
    assert parsed["publication_date"] == "2026-01-01"


def test_research_citations_and_disclaimer(monkeypatch):
    service = ResearchService()

    async def fake_search(query):
        return [{"title": "Result", "url": "https://example.com"}]

    async def fake_fetch(url):
        return {
            "url": url,
            "title": "Example",
            "text": "Verified public text. Another sentence.",
            "publication_date": None,
            "retrieved_at": "2026-01-01T00:00:00+00:00",
            "verified": True,
            "verification": "HTTP 200; publication date unknown",
        }

    monkeypatch.setattr(service, "search", fake_search)
    monkeypatch.setattr(service, "fetch_page", fake_fetch)
    result = asyncio.run(service.run_research("example"))
    assert result["sources"][0]["verified"] is True
    assert result["sources"][0]["url"] == "https://example.com"
    assert "AI-generated" in result["disclaimer"]
    assert result["summary"]
