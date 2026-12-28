
import socket

import pytest

import invoice_processor

from database import init_database, save_invoice, get_invoice


def test_processing_works_without_network(
    valid_pdf,
    tmp_path,
    monkeypatch,
):
    db_path = tmp_path / "offline.db"

    def block_network(*args, **kwargs):
        raise RuntimeError("Network access is disabled in this test")

    monkeypatch.setattr(socket, "socket", block_network)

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

    assert get_invoice(invoice_id, db_path) is not None


def test_required_runtime_dependencies_are_available():
    import pypdf
    import reportlab
    import PIL

    assert pypdf is not None
    assert reportlab is not None
    assert PIL is not None
