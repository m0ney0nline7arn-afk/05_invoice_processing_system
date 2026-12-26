
import argparse
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from synthetic_data import (
    SyntheticInvoice,
    generate_invoices,
)

DEFAULT_OUTPUT_DIR = Path("data/generated")


def generate_invoice_pdf(
    invoice: SyntheticInvoice,
    output_path: str | Path
) -> Path:

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    pdf = canvas.Canvas(
        str(output_path),
        pagesize=A4
    )

    width, height = A4

    x = 60
    y = height - 60
    line_spacing = 22

    def write_line(text: str, bold: bool = False) -> None:
        nonlocal y

        if y < 60:
            pdf.showPage()
            y = height - 60

        font = "Helvetica-Bold" if bold else "Helvetica"

        pdf.setFont(font, 11)
        pdf.drawString(x, y, text)

        y -= line_spacing

    # Invoice header
    write_line(
        f"INVOICE NO: {invoice.invoice_number}",
        bold=True
    )

    write_line("")

    # Supplier information
    write_line(f"Supplier: {invoice.supplier_name}")
    write_line(f"Date: {invoice.invoice_date}")
    write_line(f"Currency: {invoice.currency}")

    write_line("")
    write_line("ITEMS", bold=True)
    write_line("")

    # Invoice items
    for item in invoice.items:

        write_line(f"Item: {item.description}")
        write_line(f"Quantity: {item.quantity}")
        write_line(f"Unit price: {item.unit_price}")
        write_line(f"Line total: {item.line_total}")
        write_line("")

    # Financial summary
    write_line(f"Subtotal: {invoice.subtotal}")
    write_line(f"Tax: {invoice.tax}")
    write_line(f"Total: {invoice.total}", bold=True)

    pdf.save()

    return output_path


def generate_pdf_batch(
    count: int = 10,
    seed: int = 42,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR
) -> list[Path]:

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    invoices = generate_invoices(
        count=count,
        seed=seed
    )

    generated_files = []

    for invoice in invoices:

        filename = f"{invoice.invoice_number}.pdf"

        output_path = output_dir / filename

        generate_invoice_pdf(
            invoice,
            output_path
        )

        generated_files.append(output_path)

    return generated_files


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Synthetic Invoice PDF Generator"
    )

    parser.add_argument(
        "--count",
        type=int,
        default=10,
        help="Number of invoices to generate"
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed"
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT_DIR),
        help="Output directory"
    )

    args = parser.parse_args()

    files = generate_pdf_batch(
        count=args.count,
        seed=args.seed,
        output_dir=args.output
    )

    print(f"\nGenerated {len(files)} PDF invoices:")

    for file_path in files:
        print(f"- {file_path}")


if __name__ == "__main__":
    main()
