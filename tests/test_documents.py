import csv
import zipfile

import pytest
from docx import Document
from openpyxl import load_workbook

from app.documents import DocumentService


def test_process_text_csv_docx_xlsx_and_zip(tmp_path):
    service = DocumentService(tmp_path)
    (tmp_path / "note.txt").write_text("Hello Tamil", encoding="utf-8")
    assert service.process("note.txt")["text"] == "Hello Tamil"

    with (tmp_path / "table.csv").open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows([["Question", "Answer"], ["Q1", "1"]])
    csv_result = service.process("table.csv")
    assert csv_result["tables"][0][1] == ["Q1", "1"]

    document = Document()
    document.add_paragraph("Word document")
    document.save(tmp_path / "sample.docx")
    assert "Word document" in service.process("sample.docx")["text"]

    workbook = load_workbook(tmp_path / "sample.xlsx") if (tmp_path / "sample.xlsx").exists() else None
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.active.append(["A", "B"])
    workbook.save(tmp_path / "sample.xlsx")
    assert "A | B" in service.process("sample.xlsx")["text"]

    with zipfile.ZipFile(tmp_path / "archive.zip", "w") as archive:
        archive.writestr("inside.txt", "ZIP text")
    zip_result = service.process("archive.zip")
    assert zip_result["members"] == ["inside.txt"]
    assert "ZIP text" in zip_result["text"]


def test_path_restrictions_and_batch_duplicates(tmp_path):
    service = DocumentService(tmp_path / "documents")
    (tmp_path / "documents").mkdir()
    (tmp_path / "documents" / "a.txt").write_text("same", encoding="utf-8")
    (tmp_path / "documents" / "b.txt").write_text("same", encoding="utf-8")
    with pytest.raises(ValueError):
        service.process("../outside.txt")
    result = service.batch(".")
    assert result["count"] == 2
    assert len(result["duplicates"][0]) == 2
    assert service.search("a")[0] == "a.txt"


def test_summary_questions_and_excel_validation(tmp_path):
    service = DocumentService(tmp_path)
    summary = service.summarize("This is one sentence. This is another sentence. Tamil text here.", 2)
    assert summary
    text = "1. What is Tamil?\nA) A language\nB) A fruit\nC) A color\nD) A number\nAnswer: A"
    rows = service.parse_questions(text)
    assert rows[0][-1] == "1"
    output = service.write_excel(rows, "questions.xlsx", question_format=True)
    workbook = load_workbook(tmp_path / output)
    assert workbook.active["A1"].value == "Question"
    assert workbook.active["F2"].value == "1"
    with pytest.raises(ValueError):
        service.write_excel([["Q", "A", "B", "C", "D", "5"]], "bad.xlsx", True)


def test_save_upload_validates_and_sanitizes(tmp_path):
    service = DocumentService(tmp_path)
    result = service.save_upload("../photo.png", b"fake-image")
    assert result["name"] == "photo.png"
    assert result["extension"] == ".png"
    assert (tmp_path / result["path"]).exists()
    with pytest.raises(ValueError):
        service.save_upload("bad.exe", b"bad")
    with pytest.raises(ValueError):
        service.save_upload("empty.pdf", b"")
