
from decimal import Decimal

import pytest

from invoice_transformer import transform_invoice
from invoice_calculator import (
    calculate_invoice,
    round_money,
    InvoiceCalculationError,
)
from invoice_validator import InvoiceValidationError


def test_calculate_valid_invoice(parsed_invoice):
    invoice = transform_invoice(parsed_invoice)
    result = calculate_invoice(invoice)

    assert result.declared_subtotal == Decimal("20.00")
    assert result.calculated_subtotal == Decimal("20.00")
    assert result.tax == Decimal("2.00")
    assert result.declared_total == Decimal("22.00")
    assert result.calculated_total == Decimal("22.00")


def test_calculate_valid_line_total(parsed_invoice):
    invoice = transform_invoice(parsed_invoice)
    result = calculate_invoice(invoice)

    assert result.items[0].declared_line_total == Decimal("20.00")
    assert result.items[0].calculated_line_total == Decimal("20.00")


def test_calculate_invalid_line_total(parsed_invoice):
    parsed_invoice.items[0].line_total = "25.00"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceCalculationError):
        calculate_invoice(invoice)


def test_calculate_invalid_subtotal(parsed_invoice):
    parsed_invoice.subtotal = "25.00"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceCalculationError):
        calculate_invoice(invoice)


def test_calculate_invalid_total(parsed_invoice):
    parsed_invoice.total = "30.00"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceCalculationError):
        calculate_invoice(invoice)


def test_calculate_decimal_values(parsed_invoice):
    parsed_invoice.items[0].quantity = "3"
    parsed_invoice.items[0].unit_price = "10.15"
    parsed_invoice.items[0].line_total = "30.45"
    parsed_invoice.subtotal = "30.45"
    parsed_invoice.tax = "3.05"
    parsed_invoice.total = "33.50"

    invoice = transform_invoice(parsed_invoice)
    result = calculate_invoice(invoice)

    assert result.items[0].calculated_line_total == Decimal("30.45")
    assert result.calculated_subtotal == Decimal("30.45")
    assert result.tax == Decimal("3.05")
    assert result.calculated_total == Decimal("33.50")


def test_calculate_negative_values(parsed_invoice):
    parsed_invoice.tax = "-2.00"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceValidationError):
        calculate_invoice(invoice)


def test_calculate_zero_values(parsed_invoice):
    parsed_invoice.items[0].unit_price = "0"
    parsed_invoice.items[0].line_total = "0"
    parsed_invoice.subtotal = "0"
    parsed_invoice.tax = "0"
    parsed_invoice.total = "0"

    invoice = transform_invoice(parsed_invoice)
    result = calculate_invoice(invoice)

    assert result.calculated_subtotal == Decimal("0.00")
    assert result.calculated_total == Decimal("0.00")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("10.125", "10.13"),
        ("10.124", "10.12"),
        ("10.005", "10.01"),
        ("0", "0.00"),
        ("100", "100.00"),
    ],
)
def test_round_money(value, expected):
    assert round_money(Decimal(value)) == Decimal(expected)

def test_reject_fractional_cent_tax(parsed_invoice):
    parsed_invoice.tax = "2.004"
    invoice = transform_invoice(parsed_invoice)

    with pytest.raises(InvoiceCalculationError):
        calculate_invoice(invoice)