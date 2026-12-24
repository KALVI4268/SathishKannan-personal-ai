import asyncio

import pytest

from app import ollama
from app.media import MediaService


def test_media_status_and_path_restrictions(tmp_path):
    service = MediaService(tmp_path)
    status = service.status()
    assert "tts_available" in status
    assert "vision_note" in status
    with pytest.raises(ValueError):
        service._resolve("../outside.png")


def test_tts_requires_confirmation(tmp_path):
    service = MediaService(tmp_path)
    with pytest.raises(ValueError):
        service.speak("Hello", confirm=False)


def test_vision_analysis_with_mocked_ollama(tmp_path, monkeypatch):
    service = MediaService(tmp_path)
    (tmp_path / "image.png").write_bytes(b"fake-image")

    async def fake_list_models(base_url):
        return [{"name": "vision:test"}]

    async def fake_stream_chat(base_url, payload):
        assert payload["images"]
        yield {"message": {"content": "A test image"}}

    monkeypatch.setattr(ollama, "list_models", fake_list_models)
    monkeypatch.setattr(ollama, "stream_chat", fake_stream_chat)
    result = asyncio.run(service.analyze_image("image.png", "Describe", "vision:test", True))
    assert result["analysis"] == "A test image"
