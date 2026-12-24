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

EXAM_HEADER_FOOTER = re.compile(
    r"(Test Date|Test Time|^Subject\b|Section\s*:|Correct Answer will carry|Incorrect Answer|"
    r"Options shown in green|Chosen option|Negative mark|^\*\s*Note)",
    re.IGNORECASE,
)
EXAM_QUESTION_MARKER = re.compile(r"^(?:Q\.\s*\d+|\d+[.)])", re.IGNORECASE)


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

    def parse_exam_questions(self, text: str) -> list[dict]:
        header_footer = EXAM_HEADER_FOOTER
        blocks = []
        current = None
        awaiting = False

        def flush() -> None:
            nonlocal current
            if current is not None and len(current["options"]) == 4 and all(current["options"].values()):
                blocks.append(current)
            current = None

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or header_footer.search(line):
                continue
            question_match = re.match(r"^(?:Q\.\s*(\d+)|(\d+)[.)])\s*(.*)$", line, re.IGNORECASE)
            if question_match:
                flush()
                number = question_match.group(1) or question_match.group(2)
                current = {
                    "number": int(number),
                    "question": question_match.group(3).strip(),
                    "options": {},
                    "answer": "",
                }
                awaiting = False
                continue
            if current is None:
                continue
            if re.fullmatch(r"Ans\.?", line, re.IGNORECASE):
                awaiting = True
                continue
            answer_match = re.match(r"^(?:Answer|Ans)\s*[:.-]\s*([A-D1-4])\b", line, re.IGNORECASE)
            if answer_match:
                current["answer"] = answer_match.group(1).upper()
                awaiting = False
                continue
            option_match = re.match(r"^([A-D])[.)]\s*(.*)$", line, re.IGNORECASE)
            if option_match:
                current["options"][option_match.group(1).upper()] = option_match.group(2).strip()
                awaiting = False
                continue
            if current["options"]:
                last_letter = next(reversed(current["options"]))
                current["options"][last_letter] = f"{current['options'][last_letter]} {line}".strip()
            else:
                current["question"] = f"{current['question']} {line}".strip()
        flush()
        return blocks

    def count_exam_questions(self, text: str) -> int:
        count = 0
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or EXAM_HEADER_FOOTER.search(line):
                continue
            if EXAM_QUESTION_MARKER.match(line):
                count += 1
        return count

    @staticmethod
    def _color_kind(char: dict) -> str:
        color = char.get("non_stroking_color")
        if not isinstance(color, (tuple, list)) or len(color) < 3:
            return "other"
        red, green, blue = (float(value) for value in color[:3])
        if green > 0.5 and red < 0.5 and blue < 0.5:
            return "green"
        if red > 0.6 and green < 0.4 and blue < 0.4:
            return "red"
        if max(red, green, blue) < 0.5:
            return "dark"
        return "other"

    def _colored_lines(self, page) -> list[dict]:
        rows = []
        for char in sorted(page.chars, key=lambda item: (item["top"], item["x0"])):
            if rows and abs(char["top"] - rows[-1][0]["top"]) <= 2:
                rows[-1].append(char)
            else:
                rows.append([char])
        lines = []
        for chars in rows:
            chars.sort(key=lambda item: item["x0"])
            lines.append(
                {
                    "text": "".join(char["text"] for char in chars),
                    "kinds": [self._color_kind(char) for char in chars],
                }
            )
        return lines

    @staticmethod
    def _resolve_question_number(digits: str, valid_numbers: set[int] | None) -> int | None:
        if valid_numbers is None:
            return int(digits)
        number = int(digits)
        if number in valid_numbers:
            return number
        maximum = max(valid_numbers) if valid_numbers else 0
        while len(digits) > 1 and number > maximum:
            digits = digits[:-1]
            number = int(digits)
            if number in valid_numbers:
                return number
        return None

    def answers_from_colored_lines(self, lines: list[dict], valid_numbers: set[int] | None = None) -> dict:
        answers = {}
        current = None
        awaiting = False
        for line in lines:
            text = line["text"]
            stripped = text.strip()
            if not stripped:
                continue
            question_match = re.match(r"^Q\.\s*(\d+)", stripped)
            if question_match:
                current = self._resolve_question_number(question_match.group(1), valid_numbers)
                awaiting = False
                continue
            if re.match(r"^Ans\.?", stripped, re.IGNORECASE):
                awaiting = current is not None
            if not awaiting or current is None:
                continue
            for match in re.finditer(r"([A-D])\.\s*", text):
                index = match.start()
                if index < len(line["kinds"]) and line["kinds"][index] == "green":
                    answers[current] = match.group(1)
        return answers

    def extract_answer_colors(self, path: Path, valid_numbers: set[int] | None = None) -> dict:
        try:
            import pdfplumber
        except ImportError as error:
            raise RuntimeError("PDF answer detection needs pdfplumber. Reinstall requirements.txt.") from error
        answers = {}
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                answers.update(self.answers_from_colored_lines(self._colored_lines(page), valid_numbers))
        return answers

    def extract_pdf_question_rows(self, path: str) -> dict:
        file_path = self._resolve(path)
        if file_path.suffix.lower() != ".pdf":
            raise ValueError("PDF question extraction currently supports PDF files.")
        text = self._read_pdf(file_path, ocr=False)
        blocks = self.parse_exam_questions(text)
        valid_numbers = {block["number"] for block in blocks}
        try:
            answers = self.extract_answer_colors(file_path, valid_numbers)
        except RuntimeError:
            answers = {}
        rows = []
        missing_answers = 0
        for block in blocks:
            letter = answers.get(block["number"], "") or block["answer"]
            if letter in {"A", "B", "C", "D"}:
                answer_number = str(ord(letter) - ord("A") + 1)
            elif letter in {"1", "2", "3", "4"}:
                answer_number = letter
            else:
                answer_number = ""
            if not answer_number:
                missing_answers += 1
            rows.append(
                [
                    block["question"],
                    block["options"]["A"],
                    block["options"]["B"],
                    block["options"]["C"],
                    block["options"]["D"],
                    answer_number,
                ]
            )
        if not rows:
            raise ValueError("No complete questions found in this PDF.")
        total_questions = self.count_exam_questions(text)
        return {
            "rows": rows,
            "total": len(blocks),
            "skipped": max(0, total_questions - len(blocks)),
            "missing_answers": missing_answers,
        }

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
