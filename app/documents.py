import csv
import hashlib
import re
import uuid
import zipfile
from collections import Counter
from pathlib import Path

from docx import Document
from openpyxl import Workbook, load_workbook
from pypdf import PdfReader

from app.search import tokenize

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".json",
    ".csv",
    ".py",
    ".js",
    ".ts",
    ".html",
    ".css",
    ".sql",
    ".xml",
    ".yaml",
    ".yml",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
UPLOAD_EXTENSIONS = {".pdf", *IMAGE_EXTENSIONS}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 50000
MAX_BATCH_FILES = 20


class DocumentService:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _resolve(self, path: str, must_be_file: bool = True) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        root = self.root.resolve()
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = candidate.resolve()
        if candidate != root and root not in candidate.parents:
            raise ValueError("Path must stay inside the local documents folder.")
        if must_be_file and not candidate.is_file():
            raise FileNotFoundError("Document not found.")
        if not must_be_file and not candidate.is_dir():
            raise FileNotFoundError("Directory not found.")
        return candidate

    def _check_size(self, path: Path) -> None:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("File exceeds the 10 MB Phase 3 limit.")

    def save_upload(self, filename: str, content: bytes, allowed_extensions: set[str] | None = None) -> dict:
        if not content:
            raise ValueError("Empty file.")
        if len(content) > MAX_FILE_BYTES:
            raise ValueError("File exceeds the 10 MB upload limit.")
        allowed = {extension.lower() for extension in (allowed_extensions or UPLOAD_EXTENSIONS)}
        safe_name = filename.replace("\\", "/").split("/")[-1]
        safe_name = re.sub(r"[\x00-\x1f]", "", safe_name).strip()
        if not safe_name:
            raise ValueError("Filename is required.")
        extension = Path(safe_name).suffix.lower()
        if extension not in allowed:
            raise ValueError("Only PDF and image files are allowed for upload.")
        upload_dir = self.root / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        output_path = upload_dir / f"{uuid.uuid4().hex}_{safe_name}"
        output_path.write_bytes(content)
        return {
            "path": str(output_path.relative_to(self.root)),
            "name": safe_name,
            "extension": extension,
            "size": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        }

    def _read_pdf(self, path: Path, ocr: bool) -> str:
        reader = PdfReader(str(path))
        parts = []
        for index, page in enumerate(reader.pages):
            if index >= 20:
                break
            parts.append(page.extract_text() or "")
        text = "\n".join(parts).strip()
        if not text and ocr:
            text = self._ocr_pdf(path)
        return text

    def _ocr_pdf(self, path: Path) -> str:
        try:
            from pdf2image import convert_from_path
            import pytesseract
        except ImportError as error:
            raise RuntimeError("Optional OCR dependencies are not installed.") from error
        images = convert_from_path(str(path), dpi=150, first_page=1, last_page=3, thread_count=1)
        parts = []
        for image in images:
            try:
                parts.append(pytesseract.image_to_string(image, lang="tam+eng"))
            except Exception:
                parts.append(pytesseract.image_to_string(image, lang="eng"))
        return "\n".join(parts)

    def _ocr_image(self, path: Path) -> str:
        try:
            from PIL import Image
            import pytesseract
        except ImportError as error:
            raise RuntimeError("Optional OCR dependencies are not installed.") from error
        with Image.open(path) as image:
            try:
                return pytesseract.image_to_string(image, lang="tam+eng")
            except Exception:
                return pytesseract.image_to_string(image, lang="eng")

    def _read_docx(self, path: Path) -> tuple[str, list[list[list[str]]]]:
        document = Document(str(path))
        parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        tables = []
        for table in document.tables:
            rows = [[cell.text for cell in row.cells] for row in table.rows]
            tables.append(rows)
            parts.extend(" | ".join(row) for row in rows)
        return "\n".join(parts), tables

    def _read_xlsx(self, path: Path) -> tuple[str, list[list[list[str]]]]:
        workbook = load_workbook(filename=path, read_only=True, data_only=True)
        parts = []
        tables = []
        for sheet in workbook.worksheets:
            rows = []
            for row_index, row in enumerate(sheet.iter_rows(values_only=True)):
                if row_index >= 500:
                    break
                values = ["" if value is None else str(value) for value in row]
                rows.append(values)
                parts.append(" | ".join(values))
            tables.append(rows)
        workbook.close()
        return "\n".join(parts), tables

    def _read_csv(self, path: Path) -> tuple[str, list[list[str]]]:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = []
            for row_index, row in enumerate(csv.reader(handle)):
                if row_index >= 500:
                    break
                rows.append(row)
        return "\n".join(" | ".join(row) for row in rows), [rows]

    def _read_zip(self, path: Path) -> tuple[str, list[str]]:
        members = []
        parts = []
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist()[:10]:
                if info.is_dir() or Path(info.filename).suffix.lower() not in TEXT_EXTENSIONS:
                    continue
                if info.file_size > 1024 * 1024:
                    continue
                members.append(info.filename)
                parts.append(archive.read(info).decode("utf-8", errors="replace"))
        return "\n".join(parts), members

    def process(self, path: str, ocr: bool = False) -> dict:
        file_path = self._resolve(path)
        self._check_size(file_path)
        extension = file_path.suffix.lower()
        tables = []
        members = []
        if extension == ".csv":
            text, tables = self._read_csv(file_path)
        elif extension in TEXT_EXTENSIONS:
            text = file_path.read_text(encoding="utf-8", errors="replace")
        elif extension == ".pdf":
            text = self._read_pdf(file_path, ocr)
        elif extension == ".docx":
            text, tables = self._read_docx(file_path)
        elif extension == ".xlsx":
            text, tables = self._read_xlsx(file_path)
        elif extension in IMAGE_EXTENSIONS:
            text = self._ocr_image(file_path) if ocr else ""
        elif extension == ".zip":
            text, members = self._read_zip(file_path)
        else:
            raise ValueError(f"Unsupported file type: {extension}")
        truncated = len(text) > MAX_TEXT_CHARS
        return {
            "name": file_path.name,
            "path": str(file_path.relative_to(self.root)),
            "extension": extension,
            "size": file_path.stat().st_size,
            "text": text[:MAX_TEXT_CHARS],
            "truncated": truncated,
            "tables": tables,
            "members": members,
            "sha256": hashlib.sha256(file_path.read_bytes()).hexdigest(),
        }

    def batch(self, directory: str, extensions: list[str] | None = None, ocr: bool = False) -> dict:
        folder = self._resolve(directory, must_be_file=False)
        allowed = {extension.lower() for extension in extensions} if extensions else None
        files = []
        errors = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or (allowed and path.suffix.lower() not in allowed):
                continue
            if len(files) >= MAX_BATCH_FILES:
                break
            try:
                files.append(self.process(str(path.relative_to(self.root)), ocr))
            except Exception as error:
                errors.append({"path": str(path.relative_to(self.root)), "error": str(error)})
        hashes = {}
        for item in files:
            hashes.setdefault(item["sha256"], []).append(item["path"])
        duplicates = [paths for paths in hashes.values() if len(paths) > 1]
        return {"files": files, "duplicates": duplicates, "errors": errors, "count": len(files)}

    def search(self, query: str, extensions: list[str] | None = None) -> list[str]:
        folder = self._resolve(".", must_be_file=False)
        allowed = {extension.lower() for extension in extensions} if extensions else None
        results = []
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or (allowed and path.suffix.lower() not in allowed):
                continue
            if query.casefold() in path.name.casefold():
                results.append(str(path.relative_to(self.root)))
            if len(results) >= 50:
                break
        return results

    def summarize(self, text: str, max_sentences: int = 3) -> str:
        sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]
        if not sentences:
            return ""
        frequencies = Counter(token for sentence in sentences for token in tokenize(sentence))
        scored = []
        for index, sentence in enumerate(sentences):
            tokens = tokenize(sentence)
            score = sum(frequencies[token] for token in tokens) / max(1, len(tokens) ** 0.5)
            scored.append((index, sentence, score))
        selected = sorted(sorted(scored, key=lambda item: item[2], reverse=True)[:max_sentences])
        return " ".join(sentence for _, sentence, _ in selected)

    def parse_questions(self, text: str) -> list[list[str]]:
        rows = []
        current = None

        def flush() -> None:
            nonlocal current
            if current is None:
                return
            if len(current["options"]) != 4 or not current["answer"]:
                raise ValueError("Each question needs four options and an answer.")
            answer = current["answer"].upper()
            answer_number = ord(answer) - ord("A") + 1 if answer in {"A", "B", "C", "D"} else int(answer)
            if answer_number not in {1, 2, 3, 4}:
                raise ValueError("Answer must be 1, 2, 3, or 4.")
            rows.append(
                [
                    current["question"],
                    current["options"]["A"],
                    current["options"]["B"],
                    current["options"]["C"],
                    current["options"]["D"],
                    str(answer_number),
                ]
            )
            current = None

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            question_match = re.match(r"^(?:Q(?:uestion)?\s*)?(\d+)[.)]\s*(.*)$", line, re.IGNORECASE)
            option_match = re.match(r"^([A-D])[.)]\s+(.*)$", line, re.IGNORECASE)
            answer_match = re.match(r"^(?:Answer|Ans|Correct answer)\s*[:.-]?\s*([A-D1-4])$", line, re.IGNORECASE)
            if question_match:
                flush()
                current = {"question": question_match.group(2), "options": {}, "answer": ""}
            elif option_match and current is not None:
                current["options"][option_match.group(1).upper()] = option_match.group(2)
            elif answer_match and current is not None:
                current["answer"] = answer_match.group(1).upper()
        flush()
        if not rows:
            raise ValueError("No complete questions found.")
        return rows

    def write_excel(self, rows: list[list[str]], output_name: str, question_format: bool = False) -> str:
        if not rows:
            raise ValueError("At least one row is required.")
        if Path(output_name).name != output_name or not output_name.lower().endswith(".xlsx"):
            raise ValueError("Output must be a simple .xlsx filename.")
        if question_format:
            for row in rows:
                if len(row) < 6 or str(row[5]) not in {"1", "2", "3", "4"}:
                    raise ValueError("Question rows need four options and an answer from 1 to 4.")
        self.root.mkdir(parents=True, exist_ok=True)
        output_path = self.root / output_name
        workbook = Workbook()
        sheet = workbook.active
        if question_format:
            sheet.append(["Question", "Option 1", "Option 2", "Option 3", "Option 4", "Answer"])
        for row in rows:
            sheet.append([str(value) for value in row])
        workbook.save(output_path)
        workbook.close()
        return str(output_path.relative_to(self.root))

    def extract_images(self, path: str) -> list[str]:
        file_path = self._resolve(path)
        if file_path.suffix.lower() != ".pdf":
            raise ValueError("Image extraction currently supports PDF files.")
        reader = PdfReader(str(file_path))
        output_dir = self.root / "extracted" / file_path.stem
        output_dir.mkdir(parents=True, exist_ok=True)
        outputs = []
        count = 0
        for page in reader.pages:
            for image in page.images:
                if count >= 5:
                    return outputs
                safe_name = Path(image.name).name
                output_path = output_dir / f"{count + 1}_{safe_name}"
                output_path.write_bytes(image.data)
                outputs.append(str(output_path.relative_to(self.root)))
                count += 1
        return outputs
