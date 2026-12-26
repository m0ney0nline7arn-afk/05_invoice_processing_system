
import argparse
import hashlib
import json

from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from pdf_generator import generate_invoice_pdf
from synthetic_data import generate_invoices
from test_scenarios import generate_test_scenarios


DEFAULT_OUTPUT = Path("data/test_datasets")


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


def invoice_to_dict(invoice) -> dict:

    return serialize_value(asdict(invoice))


def calculate_hash(data: bytes) -> str:

    return hashlib.sha256(data).hexdigest()


def generate_dataset(
    dataset_name: str,
    count: int = 20,
    seed: int = 42,
    output_dir: str | Path = DEFAULT_OUTPUT,
    overwrite: bool = False,
) -> Path:

    if not dataset_name.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Dataset name contains invalid characters.")

    if count <= 0:
        raise ValueError("Count must be greater than zero.")

    output_dir = Path(output_dir)
    dataset_dir = output_dir / dataset_name

    if dataset_dir.exists():

        if not overwrite:
            raise FileExistsError(
                f"Dataset already exists: {dataset_dir}. "
                "Use --overwrite to replace it."
            )

        import shutil
        shutil.rmtree(dataset_dir)

    pdf_dir = dataset_dir / "pdf"
    pdf_dir.mkdir(parents=True, exist_ok=True)

    invoices = generate_invoices(
        count=count,
        seed=seed
    )

    invoice_records = []

    for invoice in invoices:

        filename = f"{invoice.invoice_number}.pdf"
        pdf_path = pdf_dir / filename

        generate_invoice_pdf(invoice, pdf_path)

        pdf_hash = calculate_hash(pdf_path.read_bytes())

        invoice_records.append({
            "invoice": invoice_to_dict(invoice),
            "pdf_filename": filename,
            "pdf_sha256": pdf_hash,
            "expected_result": "PASS",
        })

    scenario_records = []

    for scenario in generate_test_scenarios(seed):

        filename = f"{scenario.scenario_id}.pdf"
        pdf_path = pdf_dir / filename

        generate_invoice_pdf(scenario.invoice, pdf_path)

        scenario_records.append({
            "scenario_id": scenario.scenario_id,
            "description": scenario.description,
            "expected_result": scenario.expected_result,
            "invoice": invoice_to_dict(scenario.invoice),
            "pdf_filename": filename,
            "pdf_sha256": calculate_hash(pdf_path.read_bytes()),
        })

    manifest = {
        "dataset_name": dataset_name,
        "seed": seed,
        "random_invoice_count": count,
        "scenario_count": len(scenario_records),
        "generator_version": "1.0",
        "invoices": invoice_records,
        "scenarios": scenario_records,
    }

    manifest_path = dataset_dir / "manifest.json"

    manifest_path.write_text(
        json.dumps(
            manifest,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    manifest_hash = calculate_hash(manifest_path.read_bytes())

    metadata = {
        "dataset_name": dataset_name,
        "seed": seed,
        "invoice_count": count,
        "scenario_count": len(scenario_records),
        "manifest_sha256": manifest_hash,
    }

    (dataset_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    return dataset_dir


def verify_dataset(dataset_dir: str | Path) -> bool:

    dataset_dir = Path(dataset_dir)

    manifest_path = dataset_dir / "manifest.json"

    if not manifest_path.exists():
        raise FileNotFoundError("manifest.json not found.")

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    all_records = (
        manifest["invoices"] +
        manifest["scenarios"]
    )

    errors = []

    for record in all_records:

        pdf_path = dataset_dir / "pdf" / record["pdf_filename"]

        if not pdf_path.exists():
            errors.append(
                f"Missing PDF: {record['pdf_filename']}"
            )
            continue

        actual_hash = calculate_hash(pdf_path.read_bytes())

        if actual_hash != record["pdf_sha256"]:
            errors.append(
                f"Hash mismatch: {record['pdf_filename']}"
            )

    if errors:

        for error in errors:
            print(f"ERROR: {error}")

        return False

    print("Dataset integrity: PASSED")
    print(f"Random invoices: {manifest['random_invoice_count']}")
    print(f"Test scenarios: {manifest['scenario_count']}")

    return True


def main():

    parser = argparse.ArgumentParser(
        description="Reproducible invoice test dataset generator"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    generate_parser = subparsers.add_parser("generate")

    generate_parser.add_argument(
        "--name",
        default="dataset_001"
    )

    generate_parser.add_argument(
        "--count",
        type=int,
        default=20
    )

    generate_parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    generate_parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT)
    )

    generate_parser.add_argument(
        "--overwrite",
        action="store_true"
    )

    generate_parser.set_defaults(action="generate")

    verify_parser = subparsers.add_parser("verify")

    verify_parser.add_argument("dataset")

    verify_parser.set_defaults(action="verify")

    args = parser.parse_args()

    if args.action == "generate":

        dataset_dir = generate_dataset(
            dataset_name=args.name,
            count=args.count,
            seed=args.seed,
            output_dir=args.output,
            overwrite=args.overwrite,
        )

        print(f"Dataset generated: {dataset_dir}")

    elif args.action == "verify":

        success = verify_dataset(args.dataset)

        if not success:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
