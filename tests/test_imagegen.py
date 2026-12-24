import asyncio

import httpx
import pytest

from app.imagegen import ImageService, clamp_dimension, external_url


@pytest.fixture
def service(tmp_path):
    return ImageService(tmp_path / "images")


def test_clamp_dimension():
    assert clamp_dimension(100) == 256
    assert clamp_dimension(512) == 512
    assert clamp_dimension(4096) == 1024


def test_external_url_uses_allowlisted_host():
    url = external_url("a cat", 512, 512, 7)
    assert url.startswith("https://image.pollinations.ai/prompt/")
    assert "a%20cat" in url
    assert "width=512" in url


def test_generate_local_creates_png(service):
    name = service.generate_local("tamil sun", "circles", 512, 512)
    assert name.startswith("image_") and name.endswith(".png")
    path = service.read_image(name)
    assert path.read_bytes().startswith(b"\x89PNG")
    assert len(service.list_images()) == 1


def test_generate_local_rejects_bad_style(service):
    with pytest.raises(ValueError):
        service.generate_local("cat", "unknown-style", 512, 512)


def test_read_image_rejects_unsafe_names(service):
    with pytest.raises(ValueError):
        service.read_image("../secret.png")
    with pytest.raises(FileNotFoundError):
        service.read_image("image_missing_1.png")


def test_generate_external_requires_enable_and_confirmation(service):
    with pytest.raises(ValueError):
        asyncio.run(service.generate_external("cat", 512, 512, enabled=False, confirm=True))
    with pytest.raises(ValueError):
        asyncio.run(service.generate_external("cat", 512, 512, enabled=True, confirm=False))


def test_generate_external_success_with_mock(service, monkeypatch):
    class FakeResponse:
        headers = {"content-type": "image/png"}
        content = b"\x89PNG fake image bytes"

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url):
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    name = asyncio.run(service.generate_external("cat", 512, 512, enabled=True, confirm=True))
    assert service.read_image(name).read_bytes() == b"\x89PNG fake image bytes"
