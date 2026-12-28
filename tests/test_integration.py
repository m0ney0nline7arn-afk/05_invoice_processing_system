
import csv

import pytest

import invoice_processor

from database import (
    init_database,
    save_invoice,
    get_invoice,
    list_invoices,
)


def test_pdf_to_sqlite_integration(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "integration.db"

    monkeypatch.setattr(
        invoice_processor,
        "init_database",
        lambda: init_database(db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_invoice",
        lambda invoice: save_invoice(invoice, db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_processing_error",
        lambda *args, **kwargs: None,
    )

    invoice_id = invoice_processor.process_invoice(valid_pdf)

    saved = get_invoice(invoice_id, db_path)

    assert saved is not None
    assert saved["invoice_number"] == "INV-2026-001"
    assert saved["supplier_name"] == "Test Supplier LLC"
    assert saved["currency"] == "USD"
    assert len(saved["items"]) == 1

    assert len(list_invoices(db_path)) == 1


def test_integration_preserves_financial_values(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "integration.db"

    monkeypatch.setattr(
        invoice_processor,
        "init_database",
        lambda: init_database(db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_invoice",
        lambda invoice: save_invoice(invoice, db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_processing_error",
        lambda *args, **kwargs: None,
    )

    invoice_id = invoice_processor.process_invoice(valid_pdf)
    saved = get_invoice(invoice_id, db_path)

    assert float(saved["subtotal"]) == pytest.approx(20.00)
    assert float(saved["tax"]) == pytest.approx(2.00)
    assert float(saved["total"]) == pytest.approx(22.00)


def test_integration_does_not_save_invalid_invoice(
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "integration.db"
    invalid_pdf = tmp_path / "invalid.pdf"
    invalid_pdf.write_bytes(b"%PDF-1.4 corrupted content")

    init_database(db_path)

    monkeypatch.setattr(
        invoice_processor,
        "init_database",
        lambda: init_database(db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_invoice",
        lambda invoice: save_invoice(invoice, db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_processing_error",
        lambda pdf_path, error_type, error_message: None,
    )

    with pytest.raises(invoice_processor.InvoiceProcessingError):
        invoice_processor.process_invoice(invalid_pdf)

    assert list_invoices(db_path) == []
