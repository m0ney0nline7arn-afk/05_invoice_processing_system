import pytest

from invoice_parser import (
    parse_invoice_text,
    detect_invoice_layout,
    UnknownInvoiceLayoutError,
)


def test_detect_supported_layout(invoice_text):
    layout = detect_invoice_layout(invoice_text)

    assert layout == "standard_v1"


def test_parse_invoice_number(invoice_text):
    invoice = parse_invoice_text(invoice_text)

    assert invoice.invoice_number == "INV-2026-001"


def test_parse_supplier(invoice_text):
    invoice = parse_invoice_text(invoice_text)

    assert invoice.supplier_name == "Test Supplier LLC"


def test_parse_date(invoice_text):
    invoice = parse_invoice_text(invoice_text)

    assert invoice.invoice_date == "2026-12-27"


def test_parse_currency(invoice_text):
    invoice = parse_invoice_text(invoice_text)

    assert invoice.currency == "USD"


def test_parse_financial_amounts(invoice_text):
    invoice = parse_invoice_text(invoice_text)

    assert invoice.subtotal == "20.00"
    assert invoice.tax == "2.00"
    assert invoice.total == "22.00"


def test_parse_line_items(invoice_text):
    invoice = parse_invoice_text(invoice_text)

    assert len(invoice.items) == 1

    item = invoice.items[0]

    assert item.description == "Test Product"
    assert item.quantity == "2"
    assert item.unit_price == "10.00"
    assert item.line_total == "20.00"


def test_missing_invoice_number():
    text = """Supplier: Test Supplier LLC
Date: 2026-12-27
Currency: USD
Subtotal: 20.00
Tax: 2.00
Total: 22.00
"""

    invoice = parse_invoice_text(text)

    assert invoice.invoice_number is None


def test_missing_supplier():
    text = """INVOICE NO: INV-2026-001
Date: 2026-12-27
Currency: USD
Subtotal: 20.00
Tax: 2.00
Total: 22.00
"""

    invoice = parse_invoice_text(text)

    assert invoice.supplier_name is None


def test_missing_financial_fields():
    text = """INVOICE NO: INV-2026-001
Supplier: Test Supplier LLC
Date: 2026-12-27
Currency: USD
"""

    invoice = parse_invoice_text(text)

    assert invoice.subtotal is None
    assert invoice.tax is None
    assert invoice.total is None


def test_unsupported_layout():
    text = """PURCHASE ORDER
Company: Unknown
Reference: 12345
Some random document content
"""

    with pytest.raises(UnknownInvoiceLayoutError):
        detect_invoice_layout(text)