"""Compare the bundled synthetic PDFs with their reference JSON files."""
import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from workspace import extract_fields, validate

REQUIRED = ("invoice_number", "invoice_date", "supplier_name", "currency", "total")
NUMBERS = {"quantity", "unit_price", "line_total", "subtotal", "discount", "tax", "total"}

def equal(key, actual, expected):
    if actual is None or expected is None:
        return actual is expected
    if key in NUMBERS:
        try:
            return Decimal(str(actual)) == Decimal(str(expected))
        except InvalidOperation:
            return False
    return actual == expected

def evaluate(folder):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    result = dict(documents=0, duplicates_excluded=0, required_correct=0, required_total=0,
                  items_correct=0, items_total=0, missing_fields=0, incorrect_fields=0,
                  documents_with_issues=0, documents_sent_to_review=0)
    for entry in manifest:
        if entry["duplicate"]:
            result["duplicates_excluded"] += 1
            continue
        reference = json.loads((folder / entry["reference"]).read_text(encoding="utf-8"))
        actual, _, warnings = extract_fields(folder / entry["pdf"])
        result["documents"] += 1
        result["documents_sent_to_review"] += 1
        for key in REQUIRED:
            result["required_total"] += 1
            result["required_correct"] += int(equal(key, actual.get(key), reference.get(key)))
        for key, val in actual.items():
            if key == "items" or key.startswith("_"):
                continue
            if reference.get(key) is not None and val is None:
                result["missing_fields"] += 1
            elif not equal(key, val, reference.get(key)):
                result["incorrect_fields"] += 1
        a, b = actual["items"], reference["items"]
        result["items_total"] += max(len(a), len(b))
        for x, y in zip(a, b):
            if all(equal(k, x.get(k), v) for k, v in y.items()):
                result["items_correct"] += 1
        if warnings or validate(actual):
            result["documents_with_issues"] += 1
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", type=Path, default=Path(__file__).parent / "docs" / "demo")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.folder), ensure_ascii=False, indent=2))
