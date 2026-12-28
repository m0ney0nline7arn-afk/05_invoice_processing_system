
import argparse
from dataclasses import dataclass
from pathlib import Path
from decimal import Decimal

from synthetic_data import (
    SyntheticInvoice,
    SyntheticInvoiceItem,
    generate_invoices,
)
from pdf_generator import generate_invoice_pdf


@dataclass
class TestScenario:
    scenario_id: str
    description: str
    invoice: SyntheticInvoice
    expected_result: str
    __test__ = False


def clone_invoice(invoice: SyntheticInvoice) -> SyntheticInvoice:
    return SyntheticInvoice(
        invoice_number=invoice.invoice_number,
        supplier_name=invoice.supplier_name,
        invoice_date=invoice.invoice_date,
        currency=invoice.currency,
        items=[
            SyntheticInvoiceItem(
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=item.line_total,
            )
            for item in invoice.items
        ],
        subtotal=invoice.subtotal,
        tax=invoice.tax,
        total=invoice.total,
    )


def generate_test_scenarios(seed: int = 42) -> list[TestScenario]:

    valid_invoices = generate_invoices(count=5, seed=seed)

    scenarios = []

    # 1–5. Five valid invoices
    for index, invoice in enumerate(valid_invoices, start=1):
        invoice.invoice_number = f"TEST-VALID-{index:03d}"

        scenarios.append(
            TestScenario(
                scenario_id=f"valid_{index:02d}",
                description=f"Valid invoice #{index}",
                invoice=invoice,
                expected_result="PASS",
            )
        )

    base_invoice = valid_invoices[0]

    # 6. Missing invoice number
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = ""

    scenarios.append(
        TestScenario(
            "missing_number",
            "Missing invoice number",
            invoice,
            "VALIDATION_ERROR",
        )
    )

    # 7. Missing supplier
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = "TEST-MISSING-SUPPLIER"
    invoice.supplier_name = ""

    scenarios.append(
        TestScenario(
            "missing_supplier",
            "Missing supplier name",
            invoice,
            "VALIDATION_ERROR",
        )
    )

    # 8. Invalid date
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = "TEST-INVALID-DATE"
    invoice.invoice_date = "INVALID-DATE"

    scenarios.append(
        TestScenario(
            "invalid_date",
            "Invalid invoice date",
            invoice,
            "VALIDATION_ERROR",
        )
    )

    # 9. Incorrect invoice total
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = "TEST-WRONG-TOTAL"
    invoice.total += Decimal("10.00")

    scenarios.append(
        TestScenario(
            "wrong_total",
            "Incorrect declared invoice total",
            invoice,
            "CALCULATION_ERROR",
        )
    )

    # 10. Incorrect item line total
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = "TEST-WRONG-LINE-TOTAL"
    invoice.items[0].line_total += Decimal("10.00")

    scenarios.append(
        TestScenario(
            "wrong_line_total",
            "Incorrect declared item line total",
            invoice,
            "CALCULATION_ERROR",
        )
    )

    # 11. Duplicate invoice number
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = base_invoice.invoice_number

    scenarios.append(
        TestScenario(
            "duplicate_number",
            "Duplicate invoice number",
            invoice,
            "DUPLICATE",
        )
    )

    # 12. Invalid price
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = "TEST-NEGATIVE-PRICE"
    invoice.items[0].unit_price = Decimal("-10.00")

    scenarios.append(
        TestScenario(
            "invalid_price",
            "Negative unit price",
            invoice,
            "VALIDATION_ERROR",
        )
    )

    # 13. Missing item positions
    invoice = clone_invoice(base_invoice)
    invoice.invoice_number = "TEST-NO-ITEMS"
    invoice.items = []
    invoice.subtotal = Decimal("0.00")
    invoice.tax = Decimal("0.00")
    invoice.total = Decimal("0.00")

    scenarios.append(
        TestScenario(
            "no_items",
            "Invoice without item positions",
            invoice,
            "VALIDATION_ERROR",
        )
    )

    return scenarios


def generate_scenario_pdfs(
    output_dir: str | Path,
    seed: int = 42,
    overwrite: bool = False,
) -> list[Path]:

    output_dir = Path(output_dir)
    scenarios = generate_test_scenarios(seed)

    output_dir.mkdir(parents=True, exist_ok=True)

    output_files = [
        output_dir / f"{scenario.scenario_id}.pdf"
        for scenario in scenarios
    ]

    existing_files = [
        path for path in output_files if path.exists()
    ]

    if existing_files and not overwrite:
        raise FileExistsError(
            "Some scenario files already exist. "
            "Use overwrite=True only if you want to replace them."
        )

    generated_files = []

    for scenario, output_path in zip(scenarios, output_files):
        generate_invoice_pdf(
            scenario.invoice,
            output_path,
        )
        generated_files.append(output_path)

    return generated_files


def main():

    parser = argparse.ArgumentParser(
        description="Generate invoice test scenarios"
    )

    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output",
        default="data/stage2/scenarios",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
    )

    args = parser.parse_args()

    scenarios = generate_test_scenarios(args.seed)

    files = generate_scenario_pdfs(
        output_dir=args.output,
        seed=args.seed,
        overwrite=args.overwrite,
    )

    print(f"Generated scenarios: {len(scenarios)}")
    print(f"Generated PDF files: {len(files)}")

    for scenario in scenarios:
        print(
            f"{scenario.scenario_id:25} "
            f"{scenario.expected_result:20} "
            f"{scenario.description}"
        )


if __name__ == "__main__":
    main()
