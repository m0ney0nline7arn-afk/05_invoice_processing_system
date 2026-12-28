
import sqlite3

import pytest

from database import (
    init_database,
    save_invoice,
    get_invoice,
    list_invoices,
    save_processing_error,
    DuplicateInvoiceError,
    InvoiceStorageError,
)


def test_create_database_tables(tmp_path):
    db_path = tmp_path / "test.db"

    init_database(db_path)

    with sqlite3.connect(db_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert {"invoices", "invoice_items", "processing_errors"} <= tables


def test_save_invoice(calculated_invoice, tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    invoice_id = save_invoice(calculated_invoice, db_path)

    assert isinstance(invoice_id, int)
    assert invoice_id > 0


def test_save_invoice_items(calculated_invoice, tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    invoice_id = save_invoice(calculated_invoice, db_path)
    saved = get_invoice(invoice_id, db_path)

    assert len(saved["items"]) == 1
    assert saved["items"][0]["description"] == "Test Product"


def test_get_invoice_by_id(calculated_invoice, tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    invoice_id = save_invoice(calculated_invoice, db_path)
    saved = get_invoice(invoice_id, db_path)

    assert saved is not None
    assert saved["invoice_number"] == "INV-2026-001"
    assert saved["supplier_name"] == "Test Supplier LLC"


def test_get_nonexistent_invoice(tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    assert get_invoice(999, db_path) is None


def test_list_invoices(calculated_invoice, tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    save_invoice(calculated_invoice, db_path)

    invoices = list_invoices(db_path)

    assert len(invoices) == 1
    assert invoices[0]["invoice_number"] == "INV-2026-001"


def test_duplicate_invoice(calculated_invoice, tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    save_invoice(calculated_invoice, db_path)

    with pytest.raises(DuplicateInvoiceError):
        save_invoice(calculated_invoice, db_path)


def test_same_number_different_suppliers(
    calculated_invoice,
    tmp_path,
):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    save_invoice(calculated_invoice, db_path)

    calculated_invoice.supplier_name = "Another Supplier LLC"

    second_id = save_invoice(calculated_invoice, db_path)

    assert second_id > 0
    assert len(list_invoices(db_path)) == 2


def test_transaction_rollback(calculated_invoice, tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    with sqlite3.connect(db_path) as connection:
        connection.execute("""
            CREATE TRIGGER reject_invoice_item
            BEFORE INSERT ON invoice_items
            BEGIN
                SELECT RAISE(ABORT, 'Forced test failure');
            END;
        """)

    with pytest.raises(InvoiceStorageError):
        save_invoice(calculated_invoice, db_path)

    assert list_invoices(db_path) == []


def test_database_persistence_after_reinitialization(
    calculated_invoice,
    tmp_path,
):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    invoice_id = save_invoice(calculated_invoice, db_path)

    init_database(db_path)

    saved = get_invoice(invoice_id, db_path)

    assert saved is not None
    assert saved["invoice_number"] == "INV-2026-001"

def test_save_processing_error(tmp_path):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    error_id = save_processing_error(
        pdf_path="data/demo/invalid/test.pdf",
        error_type="InvoiceProcessingError",
        error_message="Test processing failure",
        database_path=db_path,
    )

    assert isinstance(error_id, int)
    assert error_id > 0

    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            """
            SELECT pdf_path, error_type, error_message
            FROM processing_errors
            WHERE id = ?
            """,
            (error_id,),
        ).fetchone()

    assert row == (
        "data/demo/invalid/test.pdf",
        "InvoiceProcessingError",
        "Test processing failure",
    )


def test_save_processing_error_with_invalid_database_path(tmp_path):
    invalid_path = tmp_path / "missing_directory" / "test.db"

    with pytest.raises(InvoiceStorageError):
        save_processing_error(
            pdf_path="test.pdf",
            error_type="TestError",
            error_message="Test message",
            database_path=invalid_path,
        )

def test_save_processing_error_handles_database_failure(
    tmp_path,
):
    db_path = tmp_path / "test.db"
    init_database(db_path)

    with sqlite3.connect(db_path) as connection:
        connection.execute("""
            DROP TABLE processing_errors
        """)

    with pytest.raises(InvoiceStorageError):
        save_processing_error(
            pdf_path="test.pdf",
            error_type="TestError",
            error_message="Test message",
            database_path=db_path,
        )