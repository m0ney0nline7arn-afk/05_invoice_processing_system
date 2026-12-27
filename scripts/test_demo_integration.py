
import csv
import sys
import tempfile
from pathlib import Path

from reportlab.pdfgen import canvas

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import database
import invoice_processor


DEMO_DIR = PROJECT_ROOT / "data" / "demo"
EXPECTED_CSV = DEMO_DIR / "expected_invoices.csv"
EXPECTED_ITEMS_CSV = DEMO_DIR / "expected_items.csv"


def get_exception_chain(error):
    result = []
    current = error

    while current is not None:
        result.append(current.__class__.__name__)
        current = current.__cause__ or current.__context__

    return result


def classify_error(error):
    chain = get_exception_chain(error)

    if "UnknownInvoiceLayoutError" in chain:
        return "UNKNOWN_LAYOUT"
    
    if "DuplicateInvoiceError" in chain:
        return "DUPLICATE"

    if "NoTextLayerError" in chain:
        return "NO_TEXT_LAYER"

    pdf_errors = {
        "EmptyPDFError",
        "CorruptedPDFError",
        "EncryptedPDFError",
        "PDFNotFoundError",
        "InvalidPDFFormatError",
        "PDFExtractionError",
    }

    if any(name in pdf_errors for name in chain):
        return "PDF_ERROR"

    if "InvoiceCalculationError" in chain:
        return "CALCULATION_ERROR"

    validation_errors = {
        "InvoiceValidationError",
        "InvalidDateError",
        "InvalidDecimalError",
        "EmptyInvoiceTextError",
    }

    if any(name in validation_errors for name in chain):
        return "VALIDATION_ERROR"

    return f"UNEXPECTED_ERROR: {chain[0]}"


def load_csv(path):
    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        return list(csv.DictReader(file))

def create_unknown_layout_pdf(path: Path) -> None:
    pdf = canvas.Canvas(str(path))

    pdf.drawString(50, 800, "PURCHASE ORDER")
    pdf.drawString(50, 770, "Order Reference: PO-2026-001")
    pdf.drawString(50, 740, "Vendor: Example Company")
    pdf.drawString(50, 710, "Delivery Location: Tashkent")
    pdf.drawString(50, 680, "Product Code: ABC-123")
    pdf.drawString(50, 650, "Amount Due: 1500.00")

    pdf.save()

def verify_saved_invoices(database_path, expected_rows, expected_items):
    saved = database.list_invoices(database_path)

    expected_valid = [
        row for row in expected_rows
        if row["expected_status"] == "PASS"
    ]

    errors = []

    if len(saved) != len(expected_valid):
        errors.append(
            f"Expected {len(expected_valid)} saved invoices, "
            f"found {len(saved)}."
        )

    for row in expected_valid:
        scenario_id = row["scenario_id"]

        matches = [
            invoice for invoice in saved
            if invoice["invoice_number"] == row["invoice_number"]
            and invoice["supplier_name"] == row["supplier_name"]
        ]

        if len(matches) != 1:
            errors.append(
                f"{scenario_id}: invoice was not uniquely saved."
            )
            continue

        invoice = database.get_invoice(
            matches[0]["id"],
            database_path
        )

        if invoice is None:
            errors.append(f"{scenario_id}: invoice not found.")
            continue

        checks = {
            "invoice_date": row["invoice_date"],
            "currency": row["currency"],
            "total": row["total"],
        }

        for field, expected_value in checks.items():
            actual_value = invoice[field]

            if str(actual_value) != str(expected_value):
                errors.append(
                    f"{scenario_id}: {field} mismatch. "
                    f"Expected {expected_value}, got {actual_value}."
                )

        scenario_items = [
            item for item in expected_items
            if item["scenario_id"] == scenario_id
        ]

        if len(invoice["items"]) != len(scenario_items):
            errors.append(
                f"{scenario_id}: expected {len(scenario_items)} items, "
                f"got {len(invoice['items'])}."
            )

    return errors

def verify_saved_errors(
    database_path,
    expected_rows,
    unknown_pdf_path
):
    expected_errors = sum(
        row["expected_status"] != "PASS"
        for row in expected_rows
    ) + 1

    errors = []

    with database.database_connection(database_path) as connection:
        saved_errors = connection.execute("""
            SELECT COUNT(*)
            FROM processing_errors
        """).fetchone()[0]

        unknown_errors = connection.execute("""
            SELECT COUNT(*)
            FROM processing_errors
            WHERE error_type = 'UnknownInvoiceLayoutError'
        """).fetchone()[0]

        unknown_path_errors = connection.execute("""
            SELECT COUNT(*)
            FROM processing_errors
            WHERE pdf_path = ?
            AND error_type = 'UnknownInvoiceLayoutError'
        """, (str(unknown_pdf_path),)).fetchone()[0]

    if saved_errors != expected_errors:
        errors.append(
            f"Expected {expected_errors} processing errors, "
            f"found {saved_errors}."
        )

    if unknown_errors != 1:
        errors.append(
            f"Expected 1 UnknownInvoiceLayoutError, "
            f"found {unknown_errors}."
        )

    if unknown_path_errors != 1:
        errors.append(
            "Unknown layout error was not correctly saved "
            "with the expected PDF path."
        )

    return errors

def main():
    if not EXPECTED_CSV.exists():
        print(f"ERROR: Expected CSV not found: {EXPECTED_CSV}")
        return 1

    if not EXPECTED_ITEMS_CSV.exists():
        print(f"ERROR: Expected items CSV not found: {EXPECTED_ITEMS_CSV}")
        return 1

    expected_rows = load_csv(EXPECTED_CSV)
    expected_items = load_csv(EXPECTED_ITEMS_CSV)

    if len(expected_rows) != 16:
        print(
            f"ERROR: Expected 16 scenarios, found {len(expected_rows)}."
        )
        return 1

    results = []

    original_init = invoice_processor.init_database
    original_save = invoice_processor.save_invoice
    original_save_error = invoice_processor.save_processing_error

    with tempfile.TemporaryDirectory(
        prefix="invoice_integration_"
    ) as temp_dir:

        test_database = Path(temp_dir) / "integration_test.db"

        unknown_pdf_path = Path(temp_dir) / "unknown_layout.pdf"
        create_unknown_layout_pdf(unknown_pdf_path)
        
        invoice_processor.init_database = (
            lambda: database.init_database(test_database)
        )

        invoice_processor.save_invoice = (
            lambda invoice: database.save_invoice(
                invoice,
                test_database
            )
        )
        
        invoice_processor.save_processing_error = (
            lambda pdf_path, error_type, error_message:
                database.save_processing_error(
                    pdf_path,
                    error_type,
                    error_message,
                    test_database
                )
        )

        try:
            database.init_database(test_database)

            for row in expected_rows:
                scenario_id = row["scenario_id"]
                pdf_path = DEMO_DIR / row["filename"]
                expected_status = row["expected_status"]

                try:
                    if not pdf_path.exists():
                        raise FileNotFoundError(
                            f"PDF not found: {pdf_path}"
                        )

                    invoice_processor.process_invoice(pdf_path)
                    actual_status = "PASS"

                except Exception as error:
                    actual_status = classify_error(error)

                results.append({
                    "scenario": scenario_id,
                    "expected": expected_status,
                    "actual": actual_status,
                    "passed": actual_status == expected_status,
                })

            try:
                invoice_processor.process_invoice(unknown_pdf_path)
                actual_status = "PASS"

            except Exception as error:
                actual_status = classify_error(error)

            results.append({
                "scenario": "unknown_layout",
                "expected": "UNKNOWN_LAYOUT",
                "actual": actual_status,
                "passed": actual_status == "UNKNOWN_LAYOUT",
            })
            
        finally:
            invoice_processor.init_database = original_init
            invoice_processor.save_invoice = original_save
            invoice_processor.save_processing_error = original_save_error
        storage_errors = verify_saved_invoices(
            test_database,
            expected_rows,
            expected_items
        )
        storage_errors.extend(
            verify_saved_errors(
                test_database,
                expected_rows,
                unknown_pdf_path
            )
        )

    print("\n========== INTEGRATION TEST ==========\n")

    for result in results:
        status = "PASS" if result["passed"] else "FAIL"

        print(
            f"[{status}] {result['scenario']:<20} "
            f"Expected: {result['expected']:<20} "
            f"Actual: {result['actual']}"
        )

    print("\n========== DATABASE CHECK ==========\n")

    if storage_errors:
        for error in storage_errors:
            print(f"[FAIL] {error}")
    else:
        print(
            "[PASS] Saved invoices, invoice items "
            "and processing errors verified."
        )

    passed_count = sum(
        result["passed"] for result in results
    )

    failed_count = len(results) - passed_count

    if storage_errors:
        failed_count += len(storage_errors)

    print("\n========== SUMMARY ==========\n")
    print(f"Scenarios: {len(results)}")
    print(f"Passed:    {passed_count}")
    print(f"Failed:    {failed_count}")

    if failed_count:
        print("\nINTEGRATION TEST FAILED.")
        return 1

    print("\nINTEGRATION TEST PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
