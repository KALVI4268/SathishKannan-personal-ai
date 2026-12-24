import importlib.util
import re
from datetime import datetime, timezone
from pathlib import Path

import psutil

MAX_MATH_IMAGE_BYTES = 10 * 1024 * 1024
RECOMMENDED_RAM_GB = 16
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
UPLOAD_NAME_PATTERN = re.compile(r"^math_[A-Za-z0-9_.-]+$")


class MathService:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def status(self) -> dict:
        return {
            "ocr_available": importlib.util.find_spec("pix2tex") is not None,
            "recommended_ram_gb": RECOMMENDED_RAM_GB,
            "note": "Typing and rendering LaTeX works offline. Photo to LaTeX needs the optional pix2tex package and more RAM.",
        }

    def save_upload(self, filename: str, content: bytes) -> str:
        if len(content) > MAX_MATH_IMAGE_BYTES:
            raise ValueError("Image exceeds the 10 MB limit.")
        extension = Path(filename).suffix.lower()
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError("Only PNG, JPG, JPEG, WebP, and BMP images are supported.")
        self.root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        path = self.root / f"math_{timestamp}{extension}"
        path.write_bytes(content)
        return path.name

    def delete_upload(self, name: str) -> None:
        if not UPLOAD_NAME_PATTERN.match(name):
            raise ValueError("Invalid math upload name.")
        path = self.root / name
        if path.is_file():
            path.unlink()

    def latex_from_image(self, name: str) -> str:
        if not UPLOAD_NAME_PATTERN.match(name):
            raise ValueError("Invalid math upload name.")
        path = self.root / name
        if not path.is_file():
            raise FileNotFoundError("Image not found.")
        if importlib.util.find_spec("pix2tex") is None:
            raise RuntimeError(
                "Math OCR is disabled. Install requirements-math.txt (pix2tex) on a computer with at least "
                f"{RECOMMENDED_RAM_GB} GB RAM. Typing and rendering LaTeX still works without it."
            )
        ram_gb = psutil.virtual_memory().total / (1024**3)
        if ram_gb < RECOMMENDED_RAM_GB:
            raise ValueError(
                f"Math OCR needs at least {RECOMMENDED_RAM_GB} GB RAM; detected {ram_gb:.1f} GB. "
                "Typing and rendering LaTeX still works without it."
            )
        from pix2tex.cli import LatexOCR

        model = LatexOCR()
        result = model(str(path)).strip()
        if not result:
            raise ValueError("No formula could be detected in this image.")
        return result
