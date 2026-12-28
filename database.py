
import sqlite3

from contextlib import closing
from contextlib import contextmanager
from pathlib import Path

from invoice_calculator import CalculatedInvoice


DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parent / "data" / "invoices.db"
)


class InvoiceStorageError(Exception):
    pass


class DuplicateInvoiceError(InvoiceStorageError):
    pass


def get_connection(
    database_path: str | Path = DEFAULT_DATABASE_PATH
) -> sqlite3.Connection:

    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


@contextmanager
def database_connection(database_path):
    with closing(get_connection(database_path)) as connection:
        with connection:
            yield connection


def init_database(
    database_path: str | Path = DEFAULT_DATABASE_PATH
) -> None:

    try:
        with database_connection(database_path) as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS invoices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_number TEXT NOT NULL,
                    supplier_name TEXT NOT NULL,
                    invoice_date TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    subtotal TEXT NOT NULL,
                    tax TEXT NOT NULL,
                    total TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (supplier_name, invoice_number)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS invoice_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    invoice_id INTEGER NOT NULL,
                    description TEXT NOT NULL,
                    quantity TEXT NOT NULL,
                    unit_price TEXT NOT NULL,
                    line_total TEXT NOT NULL,
                    FOREIGN KEY (invoice_id)
                        REFERENCES invoices(id)
                        ON DELETE CASCADE
                )
            """)
            
            connection.execute("""
                CREATE TABLE IF NOT EXISTS processing_errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pdf_path TEXT NOT NULL,
                    error_type TEXT NOT NULL,
                    error_message TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

    except sqlite3.Error as error:
        raise InvoiceStorageError(
            f"Database initialization failed: {error}"
        ) from error


def save_invoice(
    invoice: CalculatedInvoice,
    database_path: str | Path = DEFAULT_DATABASE_PATH
) -> int:

    try:
        with database_connection(database_path) as connection:

            cursor = connection.execute("""
                INSERT INTO invoices (
                    invoice_number,
                    supplier_name,
                    invoice_date,
                    currency,
                    subtotal,
                    tax,
                    total
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                invoice.invoice_number,
                invoice.supplier_name,
                invoice.invoice_date.isoformat(),
                invoice.currency,
                str(invoice.calculated_subtotal),
                str(invoice.tax),
                str(invoice.calculated_total)
            ))

            invoice_id = cursor.lastrowid

            for item in invoice.items:
                connection.execute("""
                    INSERT INTO invoice_items (
                        invoice_id,
                        description,
                        quantity,
                        unit_price,
                        line_total
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    invoice_id,
                    item.description,
                    str(item.quantity),
                    str(item.unit_price),
                    str(item.calculated_line_total)
                ))

            return invoice_id

    except sqlite3.IntegrityError as error:

        if getattr(error, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE":
            raise DuplicateInvoiceError(
                f"Invoice '{invoice.invoice_number}' from "
                f"'{invoice.supplier_name}' already exists."
            ) from error

        raise InvoiceStorageError(
            f"Database integrity error: {error}"
        ) from error

    except sqlite3.Error as error:
        raise InvoiceStorageError(
            f"Failed to save invoice: {error}"
        ) from error


def get_invoice(
    invoice_id: int,
    database_path: str | Path = DEFAULT_DATABASE_PATH
) -> dict | None:

    try:
        with database_connection(database_path) as connection:

            connection.row_factory = sqlite3.Row

            invoice = connection.execute("""
                SELECT *
                FROM invoices
                WHERE id = ?
            """, (invoice_id,)).fetchone()

            if invoice is None:
                return None

            items = connection.execute("""
                SELECT *
                FROM invoice_items
                WHERE invoice_id = ?
                ORDER BY id
            """, (invoice_id,)).fetchall()

            result = dict(invoice)
            result["items"] = [dict(item) for item in items]

            return result

    except sqlite3.Error as error:
        raise InvoiceStorageError(
            f"Failed to retrieve invoice: {error}"
        ) from error


def list_invoices(
    database_path: str | Path = DEFAULT_DATABASE_PATH
) -> list[dict]:

    try:
        with database_connection(database_path) as connection:

            connection.row_factory = sqlite3.Row

            rows = connection.execute("""
                SELECT *
                FROM invoices
                ORDER BY id DESC
            """).fetchall()

            return [dict(row) for row in rows]

    except sqlite3.Error as error:
        raise InvoiceStorageError(
            f"Failed to list invoices: {error}"
        ) from error

def save_processing_error(
    pdf_path: str | Path,
    error_type: str,
    error_message: str,
    database_path: str | Path = DEFAULT_DATABASE_PATH
) -> int:

    try:
        with database_connection(database_path) as connection:
            cursor = connection.execute("""
                INSERT INTO processing_errors (
                    pdf_path,
                    error_type,
                    error_message
                )
                VALUES (?, ?, ?)
            """, (
                str(pdf_path),
                error_type,
                error_message
            ))

            return cursor.lastrowid

    except sqlite3.Error as error:
        raise InvoiceStorageError(
            f"Failed to save processing error: {error}"
        ) from error