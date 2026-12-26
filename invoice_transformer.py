
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from invoice_parser import ParsedInvoice


@dataclass
class TransformedInvoiceItem:
    description: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    line_total: Decimal | None


@dataclass
class TransformedInvoice:
    invoice_number: str | None
    supplier_name: str | None
    invoice_date: date | None
    currency: str | None
    subtotal: Decimal | None
    tax: Decimal | None
    total: Decimal | None
    items: list[TransformedInvoiceItem]


class InvoiceTransformationError(Exception):
    """Base exception for transformation errors."""


class InvalidDateError(InvoiceTransformationError):
    pass


class InvalidDecimalError(InvoiceTransformationError):
    pass


def convert_decimal(value: str | None, field_name: str) -> Decimal | None:
    if value is None:
        return None

    try:
        return Decimal(value.strip())
    except (InvalidOperation, ValueError):
        raise InvalidDecimalError(
            f"Invalid decimal value in '{field_name}': {value}"
        )


def convert_date(value: str | None) -> date | None:
    if value is None:
        return None

    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        raise InvalidDateError(
            f"Invalid invoice date: {value}"
        )


def transform_invoice(
    invoice: ParsedInvoice
) -> TransformedInvoice:

    transformed_items = []

    for index, item in enumerate(invoice.items, start=1):
        transformed_items.append(
            TransformedInvoiceItem(
                description=item.description,
                quantity=convert_decimal(
                    item.quantity,
                    f"items[{index}].quantity"
                ),
                unit_price=convert_decimal(
                    item.unit_price,
                    f"items[{index}].unit_price"
                ),
                line_total=convert_decimal(
                    item.line_total,
                    f"items[{index}].line_total"
                )
            )
        )

    return TransformedInvoice(
        invoice_number=invoice.invoice_number,
        supplier_name=invoice.supplier_name,
        invoice_date=convert_date(invoice.invoice_date),
        currency=invoice.currency,
        subtotal=convert_decimal(invoice.subtotal, "subtotal"),
        tax=convert_decimal(invoice.tax, "tax"),
        total=convert_decimal(invoice.total, "total"),
        items=transformed_items
    )


def print_transformed_invoice(invoice: TransformedInvoice) -> None:

    print("\n========== TRANSFORMED INVOICE ==========")

    print(f"Invoice Number: {invoice.invoice_number}")
    print(f"Supplier:       {invoice.supplier_name}")
    print(f"Date:           {invoice.invoice_date}")
    print(f"Currency:       {invoice.currency}")

    print(f"Subtotal:       {invoice.subtotal}")
    print(f"Tax:            {invoice.tax}")
    print(f"Total:          {invoice.total}")

    print("\n========== TRANSFORMED ITEMS ==========")

    for index, item in enumerate(invoice.items, start=1):
        print(f"\nItem #{index}")
        print(f"Description: {item.description}")
        print(f"Quantity:    {item.quantity}")
        print(f"Unit Price:  {item.unit_price}")
        print(f"Line Total:  {item.line_total}")

    print("\n========================================")
