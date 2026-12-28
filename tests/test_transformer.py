from datetime import date
from decimal import Decimal

import pytest

from invoice_transformer import (
    transform_invoice,
    InvalidDateError,
    InvalidDecimalError,
)


def test_transform_valid_invoice(parsed_invoice):
    invoice = transform_invoice(parsed_invoice)

    assert invoice.invoice_number == "INV-2026-001"
    assert invoice.supplier_name == "Test Supplier LLC"
    assert invoice.invoice_date == date(2026, 12, 27)
    assert invoice.currency == "USD"
    assert invoice.subtotal == Decimal("20.00")
    assert invoice.tax == Decimal("2.00")
    assert invoice.total == Decimal("22.00")


def test_transform_item_values(parsed_invoice):
    invoice = transform_invoice(parsed_invoice)
    item = invoice.items[0]

    assert item.description == "Test Product"
    assert item.quantity == Decimal("2")
    assert item.unit_price == Decimal("10.00")
    assert item.line_total == Decimal("20.00")


def test_transform_invalid_date(parsed_invoice):
    parsed_invoice.invoice_date = "invalid-date"

    with pytest.raises(InvalidDateError):
        transform_invoice(parsed_invoice)


@pytest.mark.parametrize(
    "field",
    ["subtotal", "tax", "total"],
)
def test_transform_invalid_header_decimal(parsed_invoice, field):
    setattr(parsed_invoice, field, "not-a-number")

    with pytest.raises(InvalidDecimalError):
        transform_invoice(parsed_invoice)


@pytest.mark.parametrize(
    "field",
    ["quantity", "unit_price", "line_total"],
)
def test_transform_invalid_item_decimal(parsed_invoice, field):
    setattr(parsed_invoice.items[0], field, "not-a-number")

    with pytest.raises(InvalidDecimalError):
        transform_invoice(parsed_invoice)


def test_transform_decimal_precision(parsed_invoice):
    parsed_invoice.subtotal = "10.123456"
    invoice = transform_invoice(parsed_invoice)

    assert invoice.subtotal == Decimal("10.123456")


def test_transform_zero_values(parsed_invoice):
    parsed_invoice.tax = "0"
    invoice = transform_invoice(parsed_invoice)

    assert invoice.tax == Decimal("0")


def test_transform_negative_values(parsed_invoice):
    parsed_invoice.tax = "-5.00"
    invoice = transform_invoice(parsed_invoice)

    assert invoice.tax == Decimal("-5.00")