
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError, FileNotDecryptedError


# ==========================================
# CUSTOM EXCEPTIONS
# ==========================================

class PDFExtractionError(Exception):
    """Base exception for PDF extraction errors."""


class PDFNotFoundError(PDFExtractionError):
    """Raised when the PDF file does not exist."""


class InvalidPDFFormatError(PDFExtractionError):
    """Raised when the file does not have PDF extension."""


class EmptyPDFError(PDFExtractionError):
    """Raised when the file is empty."""


class CorruptedPDFError(PDFExtractionError):
    """Raised when the PDF is corrupted or cannot be read."""


class EncryptedPDFError(PDFExtractionError):
    """Raised when the PDF requires a password."""


class NoTextLayerError(PDFExtractionError):
    """Raised when the PDF contains no extractable text."""


# ==========================================
# PDF EXTRACTION
# ==========================================

def extract_pdf_text(file_path: str | Path) -> str:
    """
    Extract text from all pages of a PDF document.

    Args:
        file_path: Path to the PDF file.

    Returns:
        Extracted text from all pages.

    Raises:
        PDFNotFoundError
        InvalidPDFFormatError
        EmptyPDFError
        CorruptedPDFError
        EncryptedPDFError
        NoTextLayerError
    """

    path = Path(file_path)

    # 1. Check whether the file exists

    if not path.exists():
        raise PDFNotFoundError(
            f"File not found: {path}"
        )

    # 2. Check whether the path points to a file

    if not path.is_file():
        raise PDFNotFoundError(
            f"Path is not a file: {path}"
        )

    # 3. Check file extension

    if path.suffix.lower() != ".pdf":
        raise InvalidPDFFormatError(
            "Invalid file format. Expected a PDF file."
        )

    # 4. Check whether the file is empty

    if path.stat().st_size == 0:
        raise EmptyPDFError(
            "The PDF file is empty."
        )

    # 5. Open and validate PDF

    try:
        reader = PdfReader(str(path), strict=False)

        # Check password protection

        if reader.is_encrypted:
            try:
                result = reader.decrypt("")

                if not result:
                    raise EncryptedPDFError(
                        "PDF is password-protected."
                    )

            except EncryptedPDFError:
                raise

            except Exception as error:
                raise EncryptedPDFError(
                    "Cannot decrypt PDF without a password."
                ) from error

        # Check whether PDF contains pages

        if len(reader.pages) == 0:
            raise CorruptedPDFError(
                "PDF contains no pages."
            )

        # 6. Extract text from every page

        extracted_pages = []

        for page_number, page in enumerate(reader.pages, start=1):

            try:
                page_text = page.extract_text()

                if page_text:
                    extracted_pages.append(page_text)

            except Exception as error:
                raise CorruptedPDFError(
                    f"Failed to extract text from page {page_number}."
                ) from error

    except PDFExtractionError:
        raise

    except (PdfReadError, FileNotDecryptedError) as error:
        raise CorruptedPDFError(
            "PDF is corrupted or cannot be read."
        ) from error

    except OSError as error:
        raise PDFExtractionError(
            f"Cannot access PDF file: {error}"
        ) from error

    except Exception as error:
        raise CorruptedPDFError(
            f"Unexpected PDF processing error: {error}"
        ) from error

    # 7. Combine text from all pages

    full_text = "\n\n".join(extracted_pages)

    # 8. Check whether extractable text exists

    if not full_text.strip():
        raise NoTextLayerError(
            "No extractable text found. "
            "This PDF may contain scanned images. OCR is required."
        )

    return full_text


# ==========================================
# MANUAL TEST
# ==========================================

if __name__ == "__main__":

    import argparse

    parser = argparse.ArgumentParser(
        description="Extract text from a PDF document."
    )

    parser.add_argument(
        "file",
        help="Path to the PDF file."
    )

    args = parser.parse_args()

    try:
        text = extract_pdf_text(args.file)

        print("\nPDF successfully processed.")
        print("-" * 50)

        print(text)

        print("-" * 50)
        print(f"Extracted characters: {len(text)}")

    except PDFExtractionError as error:
        print(f"\n[ERROR] {error}")

        raise SystemExit(1)
