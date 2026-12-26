
import re

from invoice_transformer import TransformedInvoice


class InvoiceValidationError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        message = "\n".join(f"- {error}" for error in errors)
        super().__init__(f"Invoice validation failed:\n{message}")


def validate_invoice(invoice: TransformedInvoice) -> None:
    errors = []

    # Required invoice fields
    if not invoice.invoice_number:
        errors.append("Invoice number is missing.")

    if not invoice.supplier_name:
        errors.append("Supplier name is missing.")

    if invoice.invoice_date is None:
        errors.append("Invoice date is missing.")

    if not invoice.currency:
        errors.append("Currency is missing.")
    elif not re.fullmatch(r"[A-Z]{3}", invoice.currency):
        errors.append("Currency must be a three-letter uppercase code.")

    # Required financial fields
    financial_fields = {
        "Subtotal": invoice.subtotal,
        "Tax": invoice.tax,
        "Total": invoice.total,
    }

    for field_name, value in financial_fields.items():
        if value is None:
            errors.append(f"{field_name} is missing.")
        elif not value.is_finite():
            errors.append(f"{field_name} must be a finite number.")
        elif value < 0:
            errors.append(f"{field_name} cannot be negative.")

    # Invoice items
    if not invoice.items:
        errors.append("Invoice contains no items.")

    for index, item in enumerate(invoice.items, start=1):

        if not item.description:
            errors.append(f"Item #{index}: description is missing.")

        numeric_fields = {
            "quantity": item.quantity,
            "unit price": item.unit_price,
            "line total": item.line_total,
        }

        for field_name, value in numeric_fields.items():

            if value is None:
                errors.append(
                    f"Item #{index}: {field_name} is missing."
                )
                continue

            if not value.is_finite():
                errors.append(
                    f"Item #{index}: {field_name} must be a finite number."
                )
                continue

            if value < 0:
                errors.append(
                    f"Item #{index}: {field_name} cannot be negative."
                )

            if field_name == "quantity" and value == 0:
                errors.append(
                    f"Item #{index}: quantity must be greater than zero."
                )

    if errors:
        raise InvoiceValidationError(errors)

    return None