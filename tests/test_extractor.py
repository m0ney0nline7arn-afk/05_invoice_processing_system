import pytest

from pdf_extractor import (
    extract_pdf_text,
    PDFNotFoundError,
    InvalidPDFFormatError,
    EmptyPDFError,
    CorruptedPDFError,
    NoTextLayerError,
)


def test_extract_valid_pdf(valid_pdf):
    text = extract_pdf_text(valid_pdf)

    assert isinstance(text, str)
    assert "INV-2026-001" in text
    assert "Test Supplier LLC" in text
    assert "Subtotal" in text


def test_extract_missing_file(tmp_path):
    path = tmp_path / "missing.pdf"

    with pytest.raises(PDFNotFoundError):
        extract_pdf_text(path)


def test_extract_empty_file(tmp_path):
    path = tmp_path / "empty.pdf"
    path.write_bytes(b"")

    with pytest.raises(EmptyPDFError):
        extract_pdf_text(path)


def test_extract_wrong_format(tmp_path):
    path = tmp_path / "invoice.txt"
    path.write_text("Not a PDF", encoding="utf-8")

    with pytest.raises(InvalidPDFFormatError):
        extract_pdf_text(path)


def test_extract_corrupted_pdf(tmp_path):
    path = tmp_path / "corrupted.pdf"
    path.write_bytes(b"%PDF-1.4 corrupted content")

    with pytest.raises(CorruptedPDFError):
        extract_pdf_text(path)


def test_extract_pdf_without_text_layer(no_text_pdf):
    with pytest.raises(NoTextLayerError):
        extract_pdf_text(no_text_pdf)