
import json
import logging
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import database
import invoice_processor


DB_PATH = ROOT / "data" / "portfolio_demo" / "invoices.db"
PDF_PATH = ROOT / "docs" / "examples" / "input_invoice.pdf"
EXPORT_PATH = ROOT / "docs" / "examples" / "extracted_invoice.json"
RESULT_PATH = ROOT / "docs" / "examples" / "validation_result.txt"
LOG_PATH = ROOT / "data" / "portfolio_demo" / "processing.log"


def configure_isolated_database():
    invoice_processor.init_database = (
        lambda: database.init_database(DB_PATH)
    )

    invoice_processor.save_invoice = (
        lambda invoice: database.save_invoice(invoice, DB_PATH)
    )

    invoice_processor.save_processing_error = (
        lambda pdf_path, error_type, error_message:
        database.save_processing_error(
            pdf_path, error_type, error_message, DB_PATH
        )
    )


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    configure_isolated_database()
    database.init_database(DB_PATH)

    invoice_processor.configure_logging(LOG_PATH)

    print("=== SUCCESSFUL PROCESSING ===")

    invoice_id = invoice_processor.process_invoice(PDF_PATH)
    print(f"Invoice ID: {invoice_id}")

    invoice = database.get_invoice(invoice_id, DB_PATH)

    EXPORT_PATH.write_text(
        json.dumps(invoice, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"JSON exported: {EXPORT_PATH}")

    print("\n=== INVOICE REGISTER ===")

    for item in database.list_invoices(DB_PATH):
        print(
            f"ID: {item['id']} | "
            f"Number: {item['invoice_number']} | "
            f"Supplier: {item['supplier_name']} | "
            f"Total: {item['total']} {item['currency']}"
        )

    print("\n=== DUPLICATE TEST ===")

    try:
        invoice_processor.process_invoice(PDF_PATH)
    except invoice_processor.InvoiceProcessingError as error:
        print(f"DUPLICATE DETECTED: {error}")

    print("\n=== INVALID INVOICE TEST ===")

    invalid_pdf = (
        ROOT / "data" / "demo" / "invalid" / "missing_number.pdf"
    )

    try:
        invoice_processor.process_invoice(invalid_pdf)
    except invoice_processor.InvoiceProcessingError as error:
        message = f"INVALID DOCUMENT DETECTED\n{error}\n"
        RESULT_PATH.write_text(message, encoding="utf-8")
        print(message)

    with sqlite3.connect(DB_PATH) as connection:
        invoice_count = connection.execute(
            "SELECT COUNT(*) FROM invoices"
        ).fetchone()[0]

        error_count = connection.execute(
            "SELECT COUNT(*) FROM processing_errors"
        ).fetchone()[0]

    print("\n=== FINAL DATABASE STATE ===")
    print("Invoices:", invoice_count)
    print("Processing errors:", error_count)
    print("\nPortfolio demo completed.")


if __name__ == "__main__":
    main()
