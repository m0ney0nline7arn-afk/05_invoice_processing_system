
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from invoice_transformer import TransformedInvoice
from invoice_validator import validate_invoice

MONEY_PRECISION = Decimal("0.01")


class InvoiceCalculationError(Exception):
    """Raised when invoice calculations do not match declared values."""


@dataclass
class CalculatedInvoiceItem:
    description: str
    quantity: Decimal
    unit_price: Decimal
    declared_line_total: Decimal
    calculated_line_total: Decimal


@dataclass
class CalculatedInvoice:
    invoice_number: str
    supplier_name: str
    invoice_date: object
    currency: str
    declared_subtotal: Decimal
    calculated_subtotal: Decimal
    tax: Decimal
    declared_total: Decimal
    calculated_total: Decimal
    items: list[CalculatedInvoiceItem]


def round_money(value: Decimal) -> Decimal:
    return value.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP
    )


def calculate_invoice(invoice: TransformedInvoice) -> CalculatedInvoice:

    validate_invoice(invoice)

    calculated_items = []

    for item in invoice.items:

        calculated_line_total = round_money(
            item.quantity * item.unit_price
        )

        calculated_items.append(
            CalculatedInvoiceItem(
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                declared_line_total=item.line_total,
                calculated_line_total=calculated_line_total
            )
        )

    calculated_subtotal = round_money(
        sum(
            (item.calculated_line_total for item in calculated_items),
            Decimal("0.00")
        )
    )

    calculated_tax = round_money(invoice.tax)

    calculated_total = round_money(
        calculated_subtotal + calculated_tax
    )

    errors = []

    if invoice.tax != calculated_tax:
        errors.append(
            f"Tax has more than two decimal places: {invoice.tax}"
        )
    
    for index, item in enumerate(calculated_items, start=1):
        if item.declared_line_total != item.calculated_line_total:
            errors.append(
                f"Item #{index}: declared line total "
                f"{item.declared_line_total} does not match "
                f"calculated line total {item.calculated_line_total}."
            )

    if invoice.subtotal != calculated_subtotal:
        errors.append(
            f"Declared subtotal {invoice.subtotal} does not match "
            f"calculated subtotal {calculated_subtotal}."
        )

    if invoice.total != calculated_total:
        errors.append(
            f"Declared total {invoice.total} does not match "
            f"calculated total {calculated_total}."
        )

    if errors:
        raise InvoiceCalculationError(
            "\n".join(errors)
        )

    return CalculatedInvoice(
        invoice_number=invoice.invoice_number,
        supplier_name=invoice.supplier_name,
        invoice_date=invoice.invoice_date,
        currency=invoice.currency,
        declared_subtotal=invoice.subtotal,
        calculated_subtotal=calculated_subtotal,
        tax=calculated_tax,
        declared_total=invoice.total,
        calculated_total=calculated_total,
        items=calculated_items
    )


def print_calculated_invoice(invoice: CalculatedInvoice) -> None:

    print("\n========== CALCULATED INVOICE ==========")

    print(f"Invoice Number: {invoice.invoice_number}")
    print(f"Supplier:       {invoice.supplier_name}")
    print(f"Date:           {invoice.invoice_date}")
    print(f"Currency:       {invoice.currency}")

    print("\nItems:")

    for index, item in enumerate(invoice.items, start=1):
        print(f"\nItem #{index}")
        print(f"Description:         {item.description}")
        print(f"Quantity:             {item.quantity}")
        print(f"Unit Price:           {item.unit_price}")
        print(f"Declared Line Total:  {item.declared_line_total}")
        print(f"Calculated Line Total: {item.calculated_line_total}")

    print("\nFinancial Summary:")
    print(f"Declared Subtotal:    {invoice.declared_subtotal}")
    print(f"Calculated Subtotal:  {invoice.calculated_subtotal}")
    print(f"Tax:                  {invoice.tax}")
    print(f"Declared Total:       {invoice.declared_total}")
    print(f"Calculated Total:     {invoice.calculated_total}")

    print("\nValidation: PASSED")
    print("Calculations: PASSED")
    print("========================================")
