
import re
from dataclasses import dataclass


@dataclass
class InvoiceItem:
    description: str | None
    quantity: str | None
    unit_price: str | None
    line_total: str | None


@dataclass
class ParsedInvoice:
    invoice_number: str | None
    supplier_name: str | None
    invoice_date: str | None
    currency: str | None
    subtotal: str | None
    tax: str | None
    total: str | None
    items: list[InvoiceItem]


class InvoiceParsingError(Exception):
    """Base exception for invoice parsing errors."""


class EmptyInvoiceTextError(InvoiceParsingError):
    """Raised when invoice text is empty."""

class UnknownInvoiceLayoutError(InvoiceParsingError):
    """Raised when text does not match the supported layout."""

def extract_field(text: str, pattern: str) -> str | None:
    match = re.search(
        pattern,
        text,
        re.IGNORECASE | re.MULTILINE
    )

    if not match:
        return None

    value = match.group(1).strip()
    return value if value else None


def extract_invoice_number(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*INVOICE[ \t]*(?:№|NO\.?|#)[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
    )


def extract_supplier_name(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*Supplier[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
    )


def extract_invoice_date(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*Date[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
    )


def extract_currency(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*Currency[ \t]*:[ \t]*([A-Za-z]{3})[ \t]*$"
    )


def extract_subtotal(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*Subtotal[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
    )


def extract_tax(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*Tax[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
    )


def extract_total(text: str) -> str | None:
    return extract_field(
        text,
        r"^[ \t]*Total[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
    )


def extract_invoice_items(text: str) -> list[InvoiceItem]:
    item_pattern = re.compile(
        r"^[ \t]*Item[ \t]*:[ \t]*([^\r\n]*?)[ \t]*\r?\n"
        r"(.*?)"
        r"(?=^[ \t]*Item[ \t]*:|^[ \t]*Subtotal[ \t]*:|\Z)",
        re.IGNORECASE | re.MULTILINE | re.DOTALL
    )

    items = []

    for match in item_pattern.finditer(text):
        description = match.group(1).strip()
        item_block = match.group(2)

        quantity = extract_field(
            item_block,
            r"^[ \t]*Quantity[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
        )

        unit_price = extract_field(
            item_block,
            r"^[ \t]*Unit[ \t]+price[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
        )

        line_total = extract_field(
            item_block,
            r"^[ \t]*Line[ \t]+total[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
        )

        items.append(
            InvoiceItem(
                description=description or None,
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total
            )
        )

    return items

def detect_invoice_layout(text: str) -> str:
    if not text or not text.strip():
        raise EmptyInvoiceTextError(
            "Cannot detect invoice layout: text is empty."
        )

    # Check structural markers, not field values.
    # A missing invoice number or supplier must reach validation.
    markers = (
        r"^[ \t]*INVOICE[ \t]*(?:№|NO\.?|#)[ \t]*:",
        r"^[ \t]*Supplier[ \t]*:",
        r"^[ \t]*Date[ \t]*:",
        r"^[ \t]*Currency[ \t]*:",
        r"^[ \t]*Item[ \t]*:",
        r"^[ \t]*Subtotal[ \t]*:",
        r"^[ \t]*Tax[ \t]*:",
        r"^[ \t]*Total[ \t]*:",
    )

    matches = sum(
        bool(re.search(pattern, text, re.IGNORECASE | re.MULTILINE))
        for pattern in markers
    )
    invoice_marker_found = bool(
        re.search(
            r"^[ \t]*INVOICE[ \t]*(?:№|NO\.?|#)[ \t]*:",
            text,
            re.IGNORECASE | re.MULTILINE
        )
    )

    if not invoice_marker_found or matches < 4:
        raise UnknownInvoiceLayoutError(
            "Unsupported invoice layout: "
            f"only {matches} of {len(markers)} markers found."
        )

    return "standard_v1"

from collections.abc import Callable


InvoiceParser = Callable[[str], ParsedInvoice]

PARSER_REGISTRY: dict[str, InvoiceParser] = {}


def register_invoice_parser(
    layout: str,
    parser: InvoiceParser
) -> None:
    if not layout:
        raise ValueError("Parser layout cannot be empty.")

    if layout in PARSER_REGISTRY:
        raise ValueError(
            f"Parser for layout '{layout}' is already registered."
        )

    PARSER_REGISTRY[layout] = parser


def unregister_invoice_parser(layout: str) -> None:
    PARSER_REGISTRY.pop(layout, None)


def parse_standard_v1(text: str) -> ParsedInvoice:
    if not text or not text.strip():
        raise EmptyInvoiceTextError(
            "Cannot parse invoice: text is empty."
        )

    return ParsedInvoice(
        invoice_number=extract_invoice_number(text),
        supplier_name=extract_supplier_name(text),
        invoice_date=extract_invoice_date(text),
        currency=extract_currency(text),
        subtotal=extract_subtotal(text),
        tax=extract_tax(text),
        total=extract_total(text),
        items=extract_invoice_items(text)
    )


register_invoice_parser("standard_v1", parse_standard_v1)


def parse_invoice_text(
    text: str,
    layout: str = "standard_v1"
) -> ParsedInvoice:
    if not text or not text.strip():
        raise EmptyInvoiceTextError(
            "Cannot parse invoice: text is empty."
        )

    parser = PARSER_REGISTRY.get(layout)

    if parser is None:
        raise UnknownInvoiceLayoutError(
            f"No parser registered for layout '{layout}'."
        )

    return parser(text)


def print_invoice(invoice: ParsedInvoice) -> None:
    print("\n========== INVOICE DATA ==========")
    print(f"Invoice Number: {invoice.invoice_number}")
    print(f"Supplier:       {invoice.supplier_name}")
    print(f"Date:           {invoice.invoice_date}")
    print(f"Currency:       {invoice.currency}")
    print(f"Subtotal:       {invoice.subtotal}")
    print(f"Tax:            {invoice.tax}")
    print(f"Total:          {invoice.total}")

    print("\n========== INVOICE ITEMS ==========")

    if not invoice.items:
        print("No invoice items found.")

    for index, item in enumerate(invoice.items, start=1):
        print(f"\nItem #{index}")
        print(f"Description: {item.description}")
        print(f"Quantity:    {item.quantity}")
        print(f"Unit Price:  {item.unit_price}")
        print(f"Line Total:  {item.line_total}")

    print("\n===================================")
