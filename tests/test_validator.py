from decimal import Decimal

import pytest

from invoice_transformer import transform_invoice
from invoice_validator import (
    validate_invoice,
    InvoiceValidationError,
)


def test_validate_valid_invoice(parsed_invoice):
    invoice = transform_invoice(parsed_invoice)

    assert validate_invoice(invoice) is None


@pytest.mark.parametrize(
    "field",
    ["invoice_number", "supplier_name", "invoice_date", "currency"],
)
def test_validate_missing_required_header_field(parsed_invoice, field):
    setattr(parsed_invoice, field, None)
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


def test_validate_missing_items(parsed_invoice):
    parsed_invoice.items = []
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


@pytest.mark.parametrize(
    "field",
    ["subtotal", "tax", "total"],
)
def test_validate_negative_header_amount(parsed_invoice, field):
    setattr(parsed_invoice, field, "-10.00")
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


def test_validate_negative_quantity(parsed_invoice):
    parsed_invoice.items[0].quantity = "-1"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


def test_validate_zero_quantity(parsed_invoice):
    parsed_invoice.items[0].quantity = "0"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


def test_validate_negative_unit_price(parsed_invoice):
    parsed_invoice.items[0].unit_price = "-10.00"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


def test_validate_negative_line_total(parsed_invoice):
    parsed_invoice.items[0].line_total = "-20.00"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)


def test_validate_zero_amounts(parsed_invoice):
    parsed_invoice.subtotal = "0"
    parsed_invoice.tax = "0"
    parsed_invoice.total = "0"
    parsed_invoice.items[0].unit_price = "0"
    parsed_invoice.items[0].line_total = "0"

    invoice = transform_invoice(parsed_invoice)

    assert validate_invoice(invoice) is None


def test_validate_invalid_currency(parsed_invoice):
    parsed_invoice.currency = "US"

    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        validate_invoice(invoice)