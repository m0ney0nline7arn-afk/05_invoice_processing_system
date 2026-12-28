
import invoice_processor

from database import (
    init_database,
    save_invoice,
    get_invoice,
    list_invoices,
    save_processing_error,
)

import logging

import sqlite3
import pytest

def test_process_invoice_returns_id(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "service.db"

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

    assert isinstance(invoice_id, int)
    assert invoice_id > 0


def test_process_invoice_saves_to_database(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "service.db"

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


def test_process_invoice_saves_items(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "service.db"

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

    assert len(saved["items"]) == 1
    assert saved["items"][0]["description"] == "Test Product"


def test_process_invoice_does_not_use_main_database(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "isolated_test.db"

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

    invoice_processor.process_invoice(valid_pdf)

    assert db_path.exists()
    assert len(list_invoices(db_path)) == 1

def test_configure_logging_uses_project_root(
    tmp_path,
    monkeypatch,
):
    project_root = tmp_path / "project"
    working_directory = tmp_path / "other"

    project_root.mkdir()
    working_directory.mkdir()

    monkeypatch.setattr(
        invoice_processor,
        "PROJECT_ROOT",
        project_root,
    )

    monkeypatch.chdir(working_directory)

    captured = {}

    def fake_basic_config(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(
        invoice_processor.logging,
        "basicConfig",
        fake_basic_config,
    )

    invoice_processor.configure_logging()

    expected_path = (
        project_root
        / "data"
        / "logs"
        / "invoice_processing.log"
    )

    file_handler = captured["handlers"][0]

    try:
        assert isinstance(file_handler, logging.FileHandler)
        assert file_handler.baseFilename == str(expected_path.resolve())
        assert expected_path.parent.exists()
    finally:
        for handler in captured["handlers"]:
            handler.close()


def test_configure_logging_resolves_relative_custom_path(
    tmp_path,
    monkeypatch,
):
    project_root = tmp_path / "project"

    project_root.mkdir()

    monkeypatch.setattr(
        invoice_processor,
        "PROJECT_ROOT",
        project_root,
    )

    captured = {}

    def fake_basic_config(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(
        invoice_processor.logging,
        "basicConfig",
        fake_basic_config,
    )

    invoice_processor.configure_logging("custom/logs/test.log")

    expected_path = (
        project_root
        / "custom"
        / "logs"
        / "test.log"
    )

    file_handler = captured["handlers"][0]

    try:
        assert file_handler.baseFilename == str(expected_path.resolve())
        assert expected_path.parent.exists()
    finally:
        for handler in captured["handlers"]:
            handler.close()

def test_process_invoice_saves_processing_error(
    no_text_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "service.db"

    monkeypatch.setattr(
        invoice_processor,
        "init_database",
        lambda: init_database(db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_processing_error",
        lambda pdf_path, error_type, error_message: (
            save_processing_error(
                pdf_path,
                error_type,
                error_message,
                db_path,
            )
        ),
    )

    with pytest.raises(invoice_processor.InvoiceProcessingError):
        invoice_processor.process_invoice(no_text_pdf)

    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            """
            SELECT pdf_path, error_type, error_message
            FROM processing_errors
            """
        ).fetchone()

    assert row is not None
    assert row[0] == str(no_text_pdf)
    assert row[1] != ""
    assert row[2] != ""


def test_process_invoice_does_not_save_invalid_invoice(
    no_text_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "service.db"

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

    with pytest.raises(invoice_processor.InvoiceProcessingError):
        invoice_processor.process_invoice(no_text_pdf)

    assert list_invoices(db_path) == []

def test_process_invoice_preserves_original_exception(
    no_text_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "service.db"

    monkeypatch.setattr(
        invoice_processor,
        "init_database",
        lambda: init_database(db_path),
    )

    monkeypatch.setattr(
        invoice_processor,
        "save_processing_error",
        lambda *args, **kwargs: None,
    )

    with pytest.raises(
        invoice_processor.InvoiceProcessingError
    ) as exc_info:
        invoice_processor.process_invoice(no_text_pdf)

    assert exc_info.value.__cause__ is not None
    assert isinstance(
        exc_info.value.__cause__,
        Exception,
    )