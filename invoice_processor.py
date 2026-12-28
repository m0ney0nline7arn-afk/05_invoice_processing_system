import logging

from pathlib import Path

from pdf_extractor import extract_pdf_text
from invoice_parser import (
    detect_invoice_layout,
    parse_invoice_text,
)
from invoice_transformer import transform_invoice
from invoice_calculator import calculate_invoice
from database import init_database, save_invoice, save_processing_error

PROJECT_ROOT = Path(__file__).resolve().parent

logger = logging.getLogger(__name__)


class InvoiceProcessingError(Exception):
    pass


def configure_logging(
    log_file: str | Path | None = None
) -> None:

    if log_file is None:
        log_path = PROJECT_ROOT / "data" / "logs" / "invoice_processing.log"
    else:
        log_path = Path(log_file)

        if not log_path.is_absolute():
            log_path = PROJECT_ROOT / log_path

    log_path.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | %(levelname)s | "
            "%(name)s | %(message)s"
        ),
        handlers=[
            logging.FileHandler(
                log_path,
                encoding="utf-8"
            ),
            logging.StreamHandler()
        ],
        force=True
    )


def process_invoice(
    pdf_path: str | Path
) -> int:

    try:
        logger.info("Starting invoice processing: %s", pdf_path)

        logger.info("Extracting PDF text")
        text = extract_pdf_text(pdf_path)

        logger.info("Detecting invoice layout")
        layout = detect_invoice_layout(text)
        logger.info("Detected layout: %s", layout)

        logger.info("Parsing invoice")
        parsed_invoice = parse_invoice_text(
            text,
            layout=layout
        )

        logger.info("Transforming invoice data")
        transformed_invoice = transform_invoice(parsed_invoice)

        logger.info("Validating and calculating invoice")
        calculated_invoice = calculate_invoice(transformed_invoice)

        logger.info("Initializing database")
        init_database()

        logger.info("Saving invoice to database")
        invoice_id = save_invoice(calculated_invoice)

        logger.info(
            "Invoice successfully processed. Database ID: %s",
            invoice_id
        )

        return invoice_id

    except Exception as error:

        logger.exception(
            "Invoice processing failed: %s",
            pdf_path
        )

        try:
            init_database()
            save_processing_error(
                pdf_path=pdf_path,
                error_type=type(error).__name__,
                error_message=str(error)
            )
        except Exception:
            logger.exception(
                "Failed to save processing error: %s",
                pdf_path
            )

        raise InvoiceProcessingError(
            f"Failed to process '{pdf_path}': {error}"
        ) from error