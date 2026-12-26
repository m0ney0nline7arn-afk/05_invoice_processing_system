
import argparse
import json
import logging
import sys
from pathlib import Path

from database import (
    InvoiceStorageError,
    get_invoice,
    init_database,
    list_invoices,
)
from invoice_processor import (
    InvoiceProcessingError,
    configure_logging,
    process_invoice,
)

logger = logging.getLogger(__name__)


def print_invoice(invoice: dict) -> None:

    print("\n========== INVOICE ==========")

    print(f"ID:       {invoice['id']}")
    print(f"Number:   {invoice['invoice_number']}")
    print(f"Supplier: {invoice['supplier_name']}")
    print(f"Date:     {invoice['invoice_date']}")
    print(f"Currency: {invoice['currency']}")

    print(f"Subtotal: {invoice['subtotal']}")
    print(f"Tax:      {invoice['tax']}")
    print(f"Total:    {invoice['total']}")

    print("\nItems:")

    for index, item in enumerate(invoice["items"], start=1):

        print(f"\nItem #{index}")
        print(f"Description: {item['description']}")
        print(f"Quantity:    {item['quantity']}")
        print(f"Unit price:  {item['unit_price']}")
        print(f"Line total:  {item['line_total']}")

    print("=============================\n")


def command_process(args) -> int:

    invoice_id = process_invoice(args.pdf)

    print(f"Invoice successfully saved. ID: {invoice_id}")

    return 0


def command_list(args) -> int:

    invoices = list_invoices()

    if not invoices:
        print("No invoices found.")
        return 0

    print("\n========== INVOICES ==========")

    for invoice in invoices:

        print(
            f"ID: {invoice['id']} | "
            f"Number: {invoice['invoice_number']} | "
            f"Supplier: {invoice['supplier_name']} | "
            f"Date: {invoice['invoice_date']} | "
            f"Total: {invoice['total']} {invoice['currency']}"
        )

    print("==============================\n")

    return 0


def command_show(args) -> int:

    invoice = get_invoice(args.id)

    if invoice is None:
        print(f"Invoice with ID {args.id} not found.")
        return 1

    print_invoice(invoice)

    return 0


def command_init(args) -> int:

    init_database()

    print("Database initialized successfully.")

    return 0


def command_export_json(args) -> int:

    invoices = list_invoices()

    export_data = []

    for invoice in invoices:

        full_invoice = get_invoice(invoice["id"])

        export_data.append(full_invoice)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(
            export_data,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print(f"Export completed: {output_path}")

    return 0


def build_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(
        description="Invoice Processing System"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    # Process PDF
    process_parser = subparsers.add_parser(
        "process",
        help="Process and save an invoice PDF"
    )

    process_parser.add_argument(
        "pdf",
        help="Path to the invoice PDF file"
    )

    process_parser.set_defaults(func=command_process)

    # List invoices
    list_parser = subparsers.add_parser(
        "list",
        help="Display all saved invoices"
    )

    list_parser.set_defaults(func=command_list)

    # Show invoice
    show_parser = subparsers.add_parser(
        "show",
        help="Display a saved invoice"
    )

    show_parser.add_argument(
        "id",
        type=int,
        help="Invoice database ID"
    )

    show_parser.set_defaults(func=command_show)

    # Initialize database
    init_parser = subparsers.add_parser(
        "init",
        help="Initialize SQLite database"
    )

    init_parser.set_defaults(func=command_init)

    # Export JSON
    export_parser = subparsers.add_parser(
        "export-json",
        help="Export invoices to JSON"
    )

    export_parser.add_argument(
        "--output",
        default="data/exports/invoices.json",
        help="Output JSON file path"
    )

    export_parser.set_defaults(func=command_export_json)

    return parser


def main() -> int:

    configure_logging()

    parser = build_parser()

    args = parser.parse_args()

    try:

        return args.func(args)

    except (
        InvoiceProcessingError,
        InvoiceStorageError,
        OSError,
        ValueError,
    ) as error:

        logger.error("CLI operation failed: %s", error)

        print(f"ERROR: {error}", file=sys.stderr)

        return 1


if __name__ == "__main__":
    sys.exit(main())
