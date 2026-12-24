from pathlib import Path

import psutil
import pytest

from app.math import MAX_MATH_IMAGE_BYTES, MathService
from app.schemas import AppSettings


@pytest.fixture
def service(tmp_path):
    return MathService(tmp_path / "math")


def test_status_reports_optional_ocr(service):
    status = service.status()
    assert status["ocr_available"] is False
    assert status["recommended_ram_gb"] == 16


def test_save_upload_validates_extension_and_size(service):
    with pytest.raises(ValueError):
        service.save_upload("notes.txt", b"data")
    with pytest.raises(ValueError):
        service.save_upload("photo.png", b"x" * (MAX_MATH_IMAGE_BYTES + 1))
    name = service.save_upload("photo.png", b"\x89PNG fake")
    assert name.startswith("math_") and name.endswith(".png")
    service.delete_upload(name)
    assert not (service.root / name).exists()


def test_upload_name_validation(service):
    with pytest.raises(ValueError):
        service.delete_upload("../secret.png")
    with pytest.raises(FileNotFoundError):
        service.latex_from_image("math_missing1.png")


def test_latex_from_image_requires_optional_package(service):
    name = service.save_upload("photo.png", b"\x89PNG fake")
    with pytest.raises(RuntimeError):
        service.latex_from_image(name)


def test_latex_from_image_ram_gate(service, monkeypatch):
    name = service.save_upload("photo.png", b"\x89PNG fake")
    monkeypatch.setattr(
        "app.math.importlib.util.find_spec", lambda name: object() if name == "pix2tex" else None
    )
    monkeypatch.setattr(psutil, "virtual_memory", lambda: type("Mem", (), {"total": 8 * 1024**3})())
    with pytest.raises(ValueError):
        service.latex_from_image(name)


def test_katex_static_assets_exist():
    root = Path(__file__).resolve().parent.parent / "app" / "static" / "vendor" / "katex"
    assert (root / "katex.min.js").is_file()
    assert (root / "katex.min.css").is_file()
    assert any((root / "fonts").glob("KaTeX_Main-Regular.woff2"))


def test_external_images_disabled_by_default():
    assert AppSettings().image_external_enabled is False
