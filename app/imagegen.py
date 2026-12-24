import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx

MAX_IMAGE_BYTES = 10 * 1024 * 1024
EXTERNAL_HOST = "image.pollinations.ai"
STYLES = {"art", "gradient", "circles", "stripes"}
IMAGE_NAME_PATTERN = re.compile(r"^image_[A-Za-z0-9_.-]+\.png$")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def clamp_dimension(value: int) -> int:
    return max(256, min(value, 1024))


def external_url(prompt: str, width: int, height: int, seed: int) -> str:
    return (
        f"https://{EXTERNAL_HOST}/prompt/{quote(prompt, safe='')}?"
        f"width={width}&height={height}&seed={seed}&nologo=true"
    )


class ImageService:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def list_images(self) -> list[dict]:
        if not self.root.exists():
            return []
        images = []
        for path in sorted(self.root.glob("image_*.png"), reverse=True)[:100]:
            images.append(
                {
                    "name": path.name,
                    "size": path.stat().st_size,
                    "created_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                }
            )
        return images

    def read_image(self, name: str) -> Path:
        if not IMAGE_NAME_PATTERN.match(name):
            raise ValueError("Invalid image filename.")
        path = self.root / name
        if not path.is_file():
            raise FileNotFoundError("Image not found.")
        return path

    def _save(self, content: bytes) -> str:
        if len(content) > MAX_IMAGE_BYTES:
            raise ValueError("Generated image exceeds the 10 MB limit.")
        self.root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        path = self.root / f"image_{timestamp}.png"
        path.write_bytes(content)
        return path.name

    def generate_local(self, prompt: str, style: str, width: int, height: int) -> str:
        if style not in STYLES:
            raise ValueError(f"Unsupported style. Choose from: {', '.join(sorted(STYLES))}.")
        try:
            from PIL import Image, ImageDraw
        except ImportError as error:
            raise RuntimeError(
                "Local image generation needs Pillow. Install requirements-media.txt."
            ) from error
        width = clamp_dimension(width)
        height = clamp_dimension(height)
        seed = int(hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:8], 16)
        image = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(image)
        base = ((seed >> 16) % 180 + 40, (seed >> 8) % 180 + 40, seed % 180 + 40)
        for y in range(height):
            ratio = y / max(1, height - 1)
            color = tuple(min(255, int(channel * (1 - ratio * 0.6) + 40 * ratio)) for channel in base)
            draw.line([(0, y), (width, y)], fill=color)
        for index in range(6):
            x = (seed >> (index * 3)) % width
            y = (seed >> (index * 5 + 1)) % height
            radius = 20 + (seed >> index) % 120
            tint = tuple(min(255, channel + 60) for channel in base)
            if style == "circles":
                draw.ellipse([x - radius, y - radius, x + radius, y + radius], outline=tint, width=4)
            elif style == "stripes":
                draw.line([(x, 0), (x + radius, height)], fill=tint, width=6)
            elif style == "gradient":
                draw.rectangle([x, y, min(width, x + radius), min(height, y + radius)], fill=tint)
            else:
                points = [
                    ((x + radius) % width, y),
                    ((x + 2 * radius) % width, (y + radius) % height),
                    (x, (y + 2 * radius) % height),
                ]
                draw.polygon(points, outline=tint)
        from io import BytesIO

        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return self._save(buffer.getvalue())

    async def generate_external(self, prompt: str, width: int, height: int, enabled: bool, confirm: bool) -> str:
        if not enabled:
            raise ValueError("External AI image generation is disabled. Enable it in Settings first.")
        if not confirm:
            raise ValueError(
                "Owner confirmation is required: the prompt will be sent to an external image service."
            )
        width = clamp_dimension(width)
        height = clamp_dimension(height)
        seed = int(hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:8], 16)
        url = external_url(prompt, width, height, seed)
        async with httpx.AsyncClient(timeout=90, follow_redirects=False) as client:
            response = await client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "image" not in content_type:
                raise ValueError("External service did not return an image.")
            content = response.content
        if len(content) > MAX_IMAGE_BYTES:
            raise ValueError("Generated image exceeds the 10 MB limit.")
        return self._save(content)
