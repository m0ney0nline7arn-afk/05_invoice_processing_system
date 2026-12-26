
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def generate_special_pdfs(
    output_dir: str | Path = "data/stage2/special",
    overwrite: bool = False,
) -> list[Path]:

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = {
        "empty.pdf": b"",
        "corrupted.pdf": b"This is not a valid PDF document.",
    }

    no_text_path = output_dir / "no_text_layer.pdf"

    target_paths = [
        output_dir / filename for filename in files
    ] + [no_text_path]

    existing = [path for path in target_paths if path.exists()]

    if existing and not overwrite:
        raise FileExistsError(
            "Some special PDF files already exist. "
            "Use overwrite=True to replace them."
        )

    generated = []

    for filename, content in files.items():
        path = output_dir / filename
        path.write_bytes(content)
        generated.append(path)

    # Create a valid PDF containing graphical elements only.
    pdf = canvas.Canvas(str(no_text_path), pagesize=A4)

    width, height = A4

    pdf.setLineWidth(2)
    pdf.rect(50, height - 200, width - 100, 100)
    pdf.line(50, height - 250, width - 50, height - 250)

    pdf.save()

    generated.append(no_text_path)

    return generated


if __name__ == "__main__":

    files = generate_special_pdfs()

    print(f"Generated special files: {len(files)}")

    for file_path in files:
        print(f"- {file_path}")
