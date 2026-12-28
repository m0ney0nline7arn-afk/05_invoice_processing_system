from datetime import date
from decimal import Decimal

import pytest
from reportlab.pdfgen import canvas

from invoice_parser import InvoiceItem, ParsedInvoice


@pytest.fixture
def invoice_text():
    return """INVOICE NO: INV-2026-001
Supplier: Test Supplier LLC
Date: 2026-12-27
Currency: USD

Item: Test Product
Quantity: 2
Unit price: 10.00
Line total: 20.00

Subtotal: 20.00
Tax: 2.00
Total: 22.00
"""


@pytest.fixture
def valid_pdf(tmp_path):
    path = tmp_path / "valid_invoice.pdf"

    pdf = canvas.Canvas(str(path))
    lines = [
        "INVOICE NO: INV-2026-001",
        "Supplier: Test Supplier LLC",
        "Date: 2026-12-27",
        "Currency: USD",
        "Item: Test Product",
        "Quantity: 2",
        "Unit price: 10.00",
        "Line total: 20.00",
        "Subtotal: 20.00",
        "Tax: 2.00",
        "Total: 22.00",
    ]

    y = 800
    for line in lines:
        pdf.drawString(50, y, line)
        y -= 25

    pdf.save()
    return path


@pytest.fixture
def no_text_pdf(tmp_path):
    path = tmp_path / "no_text.pdf"

    pdf = canvas.Canvas(str(path))
    pdf.rect(50, 700, 200, 50)
    pdf.save()

    return path


@pytest.fixture
def parsed_invoice():
    return ParsedInvoice(
        invoice_number="INV-2026-001",
        supplier_name="Test Supplier LLC",
        invoice_date="2026-12-27",
        currency="USD",
        subtotal="20.00",
        tax="2.00",
        total="22.00",
        items=[
            InvoiceItem(
                description="Test Product",
                quantity="2",
                unit_price="10.00",
                line_total="20.00",
            )
        ],
    )


@pytest.fixture
def decimal_values():
    return {
        "zero": Decimal("0.00"),
        "positive": Decimal("10.50"),
        "negative": Decimal("-10.50"),
    }

from invoice_transformer import transform_invoice
from invoice_calculator import calculate_invoice


@pytest.fixture
def calculated_invoice(parsed_invoice):
    transformed = transform_invoice(parsed_invoice)
    return calculate_invoice(transformed)