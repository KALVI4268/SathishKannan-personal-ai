import base64
import importlib.util
import wave
from datetime import datetime, timezone
from pathlib import Path

from app import ollama


class MediaService:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _resolve(self, path: str) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        root = self.root.resolve()
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = candidate.resolve()
        if candidate != root and root not in candidate.parents:
            raise ValueError("Path must stay inside the local media folder.")
        if not candidate.is_file():
            raise FileNotFoundError("Media file not found.")
        return candidate

    def status(self) -> dict:
        return {
            "tts_available": importlib.util.find_spec("pyttsx3") is not None,
            "stt_available": importlib.util.find_spec("vosk") is not None,
            "ocr_available": importlib.util.find_spec("PIL") is not None and importlib.util.find_spec("pytesseract") is not None,
            "vision_note": "Vision analysis requires an installed local vision model and owner approval.",
        }

    def save_voice_upload(self, content: bytes) -> str:
        self.root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        path = self.root / f"voice_{timestamp}.wav"
        path.write_bytes(content)
        return path.name

    def delete_voice_upload(self, name: str) -> None:
        if Path(name).name != name or not name.startswith("voice_"):
            raise ValueError("Invalid voice upload name.")
        path = self.root / name
        if path.is_file():
            path.unlink()

    def speak(self, text: str, confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Confirmation is required before playing audio.")
        try:
            import pyttsx3
        except ImportError as error:
            raise RuntimeError("TTS is disabled. Install requirements-media.txt and a local speech engine.") from error
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        engine.stop()
        return {"status": "spoken", "characters": len(text)}

    def transcribe(self, path: str, model_path: str) -> dict:
        audio_path = self._resolve(path)
        model = Path(model_path)
        if not model.is_dir():
            raise FileNotFoundError("Vosk model directory not found.")
        try:
            from vosk import KaldiRecognizer, Model
        except ImportError as error:
            raise RuntimeError("STT is disabled. Install requirements-media.txt and a Vosk model.") from error
        with wave.open(str(audio_path), "rb") as audio:
            recognizer = KaldiRecognizer(Model(str(model)), audio.getframerate())
            parts = []
            while True:
                data = audio.readframes(4000)
                if not data:
                    break
                if recognizer.AcceptWaveform(data):
                    parts.append(recognizer.Result())
            parts.append(recognizer.FinalResult())
        return {"text": " ".join(parts), "format": audio_path.suffix.lower()}

    def ocr_image(self, path: str) -> dict:
        image_path = self._resolve(path)
        try:
            from PIL import Image
            import pytesseract
        except ImportError as error:
            raise RuntimeError("OCR is disabled. Install requirements-media.txt and Tesseract.") from error
        with Image.open(image_path) as image:
            try:
                text = pytesseract.image_to_string(image, lang="tam+eng")
            except Exception:
                text = pytesseract.image_to_string(image, lang="eng")
        return {"text": text, "name": image_path.name}

    async def analyze_image(self, path: str, prompt: str, model: str, confirm: bool) -> dict:
        if not confirm:
            raise ValueError("Confirmation is required before vision analysis.")
        image_path = self._resolve(path)
        base_url = ollama.get_base_url()
        installed = await ollama.list_models(base_url)
        names = {item.get("name") or item.get("model") for item in installed}
        if model not in names:
            raise ValueError("Install the selected local vision model first.")
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "images": [encoded],
            "stream": True,
        }
        parts = []
        async for item in ollama.stream_chat(base_url, payload):
            if item.get("error"):
                raise RuntimeError(item["error"])
            parts.append(item.get("message", {}).get("content", ""))
        return {"model": model, "analysis": "".join(parts)}
