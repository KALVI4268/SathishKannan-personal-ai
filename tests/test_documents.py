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


RRB_SAMPLE = """Test Date 07/05/2026
Subject RRB NTPC UnderGraduate CBT I
Q.1 A dealer sells a product at 15% profit and gains.
Find the cost price.
Ans
 A. ₹1,400
B. ₹1,800
C. ₹2,000
D. ₹1,200
Q.2 Empty image question
Ans
 A. 
B. 
C. 
D. 
Q.3 Another question
Ans
 A. one
B. two
C. three
D. four
"""


def test_parse_exam_questions_rrb_format():
    service = DocumentService.__new__(DocumentService)
    blocks = service.parse_exam_questions(RRB_SAMPLE)
    assert [block["number"] for block in blocks] == [1, 3]
    assert blocks[0]["question"].startswith("A dealer sells")
    assert "Find the cost price." in blocks[0]["question"]
    assert blocks[0]["options"]["B"] == "₹1,800"
    assert all(blocks[0]["options"].values())


def test_parse_exam_questions_numeric_answer_format():
    service = DocumentService.__new__(DocumentService)
    text = "1. What is 2+2?\nA) 3\nB) 4\nC) 5\nD) 6\nAnswer: B\n"
    blocks = service.parse_exam_questions(text)
    assert len(blocks) == 1
    assert blocks[0]["answer"] == "B"
    assert blocks[0]["options"]["B"] == "4"


def test_count_exam_questions_skips_headers():
    service = DocumentService.__new__(DocumentService)
    assert service.count_exam_questions(RRB_SAMPLE) == 3


def test_color_kind_classification():
    assert DocumentService._color_kind({"non_stroking_color": (0.25, 0.78, 0.29)}) == "green"
    assert DocumentService._color_kind({"non_stroking_color": (0.96, 0.09, 0.09)}) == "red"
    assert DocumentService._color_kind({"non_stroking_color": (0.14, 0.14, 0.14)}) == "dark"
    assert DocumentService._color_kind({"non_stroking_color": None}) == "other"


def test_answers_from_colored_lines_with_merged_ans():
    service = DocumentService.__new__(DocumentService)
    lines = [
        {"text": "Q.1 First question", "kinds": ["dark"] * 18},
        {"text": "AnsA. wrong", "kinds": ["dark"] * 3 + ["red"] * 8},
        {"text": "B. right", "kinds": ["green"] * 8},
        {"text": "C. wrong", "kinds": ["red"] * 8},
        {"text": "D. wrong", "kinds": ["red"] * 8},
    ]
    answers = service.answers_from_colored_lines(lines, {1})
    assert answers == {1: "B"}


def test_resolve_question_number_artifacts():
    valid = set(range(1, 101)) - {5, 19, 26}
    assert DocumentService._resolve_question_number("11", valid) == 11
    assert DocumentService._resolve_question_number("112", valid) == 11
    assert DocumentService._resolve_question_number("19", valid) is None
    assert DocumentService._resolve_question_number("5", valid) is None
    assert DocumentService._resolve_question_number("100", valid) == 100
