import csv
import io
import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from evaluate_extraction import evaluate
from workspace import Workspace, extract_fields, validate
from workspace_export import csv_bytes, excel_bytes, json_bytes

DEMO = Path(__file__).resolve().parents[1] / "docs" / "demo"


def test_demo_reference_quality():
    result = evaluate(DEMO)
    assert result["documents"] == 50
    assert result["duplicates_excluded"] == 5
    assert result["required_correct"] == result["required_total"]
    assert result["items_correct"] == result["items_total"]
    assert result["missing_fields"] == result["incorrect_fields"] == 0
    assert result["documents_with_issues"] == 10


def test_review_duplicate_versions_and_restart(tmp_path, valid_pdf):
    ws = Workspace(tmp_path / "review")
    content = valid_pdf.read_bytes()
    first = ws.upload("test.pdf", content)
    doc_id = first["id"]
    assert ws.upload("again.pdf", content)["status"] == "Дубликат"
    doc = ws.document(doc_id)
    assert doc["status"] == "Требует проверки"
    edited = dict(doc["data"], comment="Проверено вручную")
    ws.save_review(doc_id, edited, "Сверка", confirm=True, author="Редактор")
    assert ws.changes(doc_id)[0]["field"] == "comment"
    ws.reprocess(doc_id)
    restarted = Workspace(tmp_path / "review")
    assert restarted.document(doc_id)["data"]["comment"] == "Проверено вручную"
    assert restarted.document(doc_id)["status"] == "Подтверждён"
    assert len(restarted.history(doc_id)) == 3
    assert (restarted.home / "originals" / doc["original"]).read_bytes() == content


def test_validation_and_exports(tmp_path):
    ws = Workspace(tmp_path)
    entry = ws.upload("demo.pdf", (DEMO / "invoice-011.pdf").read_bytes())
    doc = ws.document(entry["id"])
    wrong = dict(doc["data"], total="999999")
    assert any(i["level"] == "error" for i in validate(wrong))
    with pytest.raises(ValueError):
        ws.save_review(doc["id"], wrong, "Проверка", confirm=True)
    ws.save_review(doc["id"], doc["data"], "Проверка", confirm=True)
    docs = [ws.document(doc["id"])]
    payload = json.loads(json_bytes(docs))
    assert payload["schema_version"] == 1
    assert payload["invoices"][0]["id"] == doc["id"]
    rows = list(csv.reader(io.StringIO(csv_bytes(docs).decode("utf-8-sig")), delimiter=";"))
    assert len(rows) == 2
    book = load_workbook(io.BytesIO(excel_bytes(docs)))
    assert book.sheetnames == ["Счета", "Позиции", "Поставщики", "Проверки"]
    assert book["Позиции"].max_row == len(doc["data"]["items"]) + 1


def test_no_text_and_batch_separation(tmp_path, no_text_pdf, valid_pdf):
    ws = Workspace(tmp_path)
    failed = ws.upload("scan.pdf", no_text_pdf.read_bytes())
    assert failed["status"] == "Ошибка"
    assert ws.document(failed["id"])["issues"]
    good = ws.upload("good.pdf", valid_pdf.read_bytes())
    batch = ws.save_batch([failed, good])
    assert ws.batches()[0]["id"] == batch
    assert len(ws.documents()) == 2


def test_profiles_and_possible_duplicates(tmp_path):
    ws = Workspace(tmp_path)
    ws.save_supplier("Поставщик", {"tax_id": "001234"}, {"aliases": {"invoice_number": ["Документ"]}})
    assert ws.suppliers()[0]["details"]["tax_id"] == "001234"
    row = ws.upload("first.pdf", (DEMO / "invoice-011.pdf").read_bytes())
    doc = ws.document(row["id"])
    assert ws.possible_duplicates(doc["data"]) == [doc["id"]]
    assert ws.possible_duplicates(doc["data"], exclude=doc["id"]) == []


def test_supplier_alias_and_duplicate_confirmation(tmp_path):
    example = DEMO.parent / "scenarios" / "supplier-profile.pdf"
    raw, _, _ = extract_fields(example)
    assert raw["invoice_number"] is None
    ws = Workspace(tmp_path)
    ws.save_supplier(raw["supplier_name"], {}, {"aliases": {"invoice_number": ["Код документа"]}})
    first = ws.upload("profile.pdf", example.read_bytes())
    doc = ws.document(first["id"])
    assert doc["data"]["invoice_number"] == "PROFILE-001"
    second = ws.upload("copy.pdf", example.read_bytes(), allow_duplicate=True)
    copy = ws.document(second["id"])
    with pytest.raises(ValueError, match="дубликат"):
        ws.save_review(copy["id"], copy["data"], "Проверка", confirm=True)
    ws.save_review(copy["id"], copy["data"], "Проверка", confirm=True, duplicate_confirmed=True)
    assert ws.document(copy["id"])["status"] == "Подтверждён"
