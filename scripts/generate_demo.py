import argparse
import csv
import hashlib
import json
import shutil
import sys

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pdf_generator import generate_invoice_pdf
from special_pdf_generator import generate_special_pdfs
from test_scenarios import generate_test_scenarios

DEFAULT_OUTPUT = ROOT / "data" / "demo"

SPECIAL_STATUSES = {
    "empty": "PDF_ERROR",
    "corrupted": "PDF_ERROR",
    "no_text_layer": "NO_TEXT_LAYER",
}

INVOICE_FIELDS = [
    "scenario_id", "filename", "invoice_number", "supplier_name",
    "invoice_date", "currency", "subtotal", "tax", "total",
    "expected_status", "description",
]

ITEM_FIELDS = [
    "scenario_id", "invoice_number", "item_index", "description",
    "quantity", "unit_price", "line_total",
]


def serialize_value(value):
    if isinstance(value, (Decimal, date)):
        return str(value)
    if isinstance(value, list):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {
            key: serialize_value(item)
            for key, item in value.items()
        }
    return value


def calculate_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, fields: list[str], records: list[dict]):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file, fieldnames=fields, extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(records)


def get_category(scenario_id: str) -> str:
    if scenario_id.startswith("valid_"):
        return "valid"
    if scenario_id == "duplicate_number":
        return "duplicates"
    return "invalid"


def create_readme(output_dir: Path, seed: int, records: list[dict]):
    counts = {
        category: sum(r["category"] == category for r in records)
        for category in ("valid", "invalid", "duplicates")
    }

    content = f"""# Invoice Processing Demo Dataset

## Generation parameters

- Seed: {seed}
- Valid PDFs: {counts["valid"]}
- Invalid PDFs: {counts["invalid"]}
- Duplicate PDFs: {counts["duplicates"]}
- Total PDFs: {len(records)}

## Directory structure

- valid/ — valid invoices.
- invalid/ — invalid invoices and special PDF files.
- duplicates/ — duplicate invoice scenarios.

## Expected results

- expected_invoices.csv
- expected_items.csv
- manifest.json

## Reproducibility

The same seed and generator version produce the same invoice data.
PDF hashes may differ because of generation timestamps.

## Safety

All invoice data is synthetic.
"""

    (output_dir / "README.md").write_text(content, encoding="utf-8")


def generate_demo(
    seed: int = 42,
    output_dir: str | Path = DEFAULT_OUTPUT,
    overwrite: bool = False,
    scenario_ids: list[str] | None = None,
):
    all_scenarios = generate_test_scenarios(seed)

    available_ids = {
        scenario.scenario_id for scenario in all_scenarios
    } | set(SPECIAL_STATUSES)

    selected_ids = (
        set(scenario_ids) if scenario_ids else available_ids
    )

    unknown_ids = selected_ids - available_ids
    if unknown_ids:
        raise ValueError(
            f"Unknown scenarios: {', '.join(sorted(unknown_ids))}"
        )

    scenarios = [
        scenario for scenario in all_scenarios
        if scenario.scenario_id in selected_ids
    ]

    output_dir = Path(output_dir)
    if not output_dir.is_absolute():
        output_dir = ROOT / output_dir
    output_dir = output_dir.resolve()

    if output_dir.exists():
        if not overwrite:
            raise FileExistsError(
                f"Demo dataset already exists: {output_dir}. "
                "Use --overwrite to replace it."
            )
        if output_dir == ROOT or ROOT not in output_dir.parents:
            raise ValueError("Overwrite is allowed only inside the project.")
        print(f"WARNING: Deleting {output_dir}")
        shutil.rmtree(output_dir)

    for category in ("valid", "invalid", "duplicates"):
        (output_dir / category).mkdir(parents=True, exist_ok=True)

    invoice_records = []
    item_records = []
    manifest_records = []

    for scenario in scenarios:
        category = get_category(scenario.scenario_id)
        relative_path = f"{category}/{scenario.scenario_id}.pdf"
        pdf_path = output_dir / relative_path
        invoice = scenario.invoice

        generate_invoice_pdf(invoice, pdf_path)

        invoice_records.append({
            "scenario_id": scenario.scenario_id,
            "filename": relative_path,
            "invoice_number": invoice.invoice_number,
            "supplier_name": invoice.supplier_name,
            "invoice_date": invoice.invoice_date,
            "currency": invoice.currency,
            "subtotal": invoice.subtotal,
            "tax": invoice.tax,
            "total": invoice.total,
            "expected_status": scenario.expected_result,
            "description": scenario.description,
        })

        for index, item in enumerate(invoice.items, start=1):
            item_records.append({
                "scenario_id": scenario.scenario_id,
                "invoice_number": invoice.invoice_number,
                "item_index": index,
                "description": item.description,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "line_total": item.line_total,
            })

        manifest_records.append({
            "scenario_id": scenario.scenario_id,
            "category": category,
            "filename": relative_path,
            "expected_status": scenario.expected_result,
            "invoice": serialize_value(asdict(invoice)),
            "pdf_sha256": calculate_hash(pdf_path),
        })

    special_files = []

    if selected_ids & set(SPECIAL_STATUSES):
        generated_files = generate_special_pdfs(
            output_dir=output_dir / "invalid",
            overwrite=False,
        )

        for pdf_path in generated_files:
            if pdf_path.stem not in selected_ids:
                pdf_path.unlink()
                continue

            special_files.append(pdf_path)
            relative_path = pdf_path.relative_to(output_dir).as_posix()
            status = SPECIAL_STATUSES[pdf_path.stem]

            invoice_records.append({
                "scenario_id": pdf_path.stem,
                "filename": relative_path,
                "expected_status": status,
                "description": f"Special PDF test: {pdf_path.name}",
            })

            manifest_records.append({
                "scenario_id": pdf_path.stem,
                "category": "invalid",
                "filename": relative_path,
                "expected_status": status,
                "pdf_sha256": calculate_hash(pdf_path),
            })

    write_csv(
        output_dir / "expected_invoices.csv",
        INVOICE_FIELDS,
        invoice_records,
    )
    write_csv(
        output_dir / "expected_items.csv",
        ITEM_FIELDS,
        item_records,
    )

    manifest = {
        "dataset_name": "invoice_processing_demo",
        "seed": seed,
        "generator_version": "2.1",
        "invoice_pdf_count": len(scenarios),
        "special_pdf_count": len(special_files),
        "total_pdf_count": len(manifest_records),
        "scenario_count": len(manifest_records),
        "invoices": manifest_records,
    }

    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    create_readme(output_dir, seed, manifest_records)

    print("\nDemo dataset generated successfully.")
    print(f"Output directory: {output_dir}")
    print(f"Invoice scenarios: {len(scenarios)}")
    print(f"Special PDF files: {len(special_files)}")
    print(f"Total PDF files: {len(manifest_records)}")
    print(f"Invoice CSV rows: {len(invoice_records)}")
    print(f"Item CSV rows: {len(item_records)}")

    return output_dir


def main():
    parser = argparse.ArgumentParser(
        description="Generate invoice demo dataset"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--scenario", nargs="+")
    parser.add_argument("--list-scenarios", action="store_true")
    args = parser.parse_args()

    if args.list_scenarios:
        for scenario in generate_test_scenarios(args.seed):
            print(f"{scenario.scenario_id:25} {scenario.expected_result}")
        for name, status in SPECIAL_STATUSES.items():
            print(f"{name:25} {status}")
        return

    try:
        generate_demo(
            seed=args.seed,
            output_dir=args.output,
            overwrite=args.overwrite,
            scenario_ids=args.scenario,
        )
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()