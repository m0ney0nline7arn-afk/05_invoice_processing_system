
from pathlib import Path

from pypdf import PdfReader


SCENARIO_DIR = Path("data/stage2/scenarios")
SPECIAL_DIR = Path("data/stage2/special")

EXPECTED_SCENARIOS = [
    "valid_01",
    "valid_02",
    "valid_03",
    "valid_04",
    "valid_05",
    "missing_number",
    "missing_supplier",
    "invalid_date",
    "wrong_total",
    "wrong_line_total",
    "duplicate_number",
    "invalid_price",
    "no_items",
]


def verify_scenarios():

    print("\n--- Scenario PDFs ---")

    for scenario_id in EXPECTED_SCENARIOS:

        path = SCENARIO_DIR / f"{scenario_id}.pdf"

        if not path.exists():
            print(f"FAIL: Missing {path.name}")
            continue

        try:
            reader = PdfReader(str(path))

            text = "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )

            if not text.strip():
                print(f"FAIL: No text in {path.name}")
            else:
                print(f"PASS: {path.name}")

        except Exception as error:
            print(f"FAIL: {path.name}: {error}")

    actual_count = len(list(SCENARIO_DIR.glob("*.pdf")))

    print(f"\nScenario PDF count: {actual_count}/13")


def verify_special_files():

    print("\n--- Special PDFs ---")

    empty_path = SPECIAL_DIR / "empty.pdf"
    corrupted_path = SPECIAL_DIR / "corrupted.pdf"
    no_text_path = SPECIAL_DIR / "no_text_layer.pdf"

    # Empty file
    if empty_path.exists() and empty_path.stat().st_size == 0:
        print("PASS: empty.pdf")
    else:
        print("FAIL: empty.pdf")

    # Corrupted PDF
    try:
        PdfReader(str(corrupted_path))
        print("FAIL: corrupted.pdf was unexpectedly readable")
    except Exception:
        print("PASS: corrupted.pdf")

    # PDF without text layer
    try:
        reader = PdfReader(str(no_text_path))

        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

        if text.strip():
            print("FAIL: no_text_layer.pdf contains text")
        else:
            print("PASS: no_text_layer.pdf")

    except Exception as error:
        print(f"FAIL: no_text_layer.pdf: {error}")


if __name__ == "__main__":

    verify_scenarios()
    verify_special_files()
