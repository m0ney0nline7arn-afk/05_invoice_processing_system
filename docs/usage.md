
# Usage Guide

## Requirements

- Python 3.10+
- Windows, Linux or macOS
- Readable PDF with a text layer

## Installation

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Initialize the database

```bash
python main.py init
```

The default SQLite database is stored at:

`data/invoices.db`

## Process an invoice

```bash
python main.py process docs/examples/input_invoice.pdf
```

The application extracts and validates invoice data before saving it.

## View the invoice register

```bash
python main.py list
```

## View an individual invoice

```bash
python main.py show 1
```

Replace `1` with the actual database ID.

## Export records

```bash
python main.py export-json
```

Default output:

`data/exports/invoices.json`

Custom output:

```bash
python main.py export-json --output docs/examples/export.json
```

## Run tests

```bash
python -m pytest -v
```

## Demo scenarios

The synthetic dataset is located in `data/demo/`.

| Scenario             | Expected result       |
| -------------------- | --------------------- |
| valid_01.pdf         | Successful processing |
| missing_number.pdf   | Validation error      |
| wrong_total.pdf      | Calculation error     |
| duplicate_number.pdf | Duplicate detection   |
| corrupted.pdf        | PDF processing error  |

## Portfolio demonstration

The isolated demonstration script is:

```bash
python scripts/portfolio_demo.py
```

It uses a separate database:

`data/portfolio_demo/invoices.db`

It generates:

- `docs/examples/extracted_invoice.json`
- `docs/examples/validation_result.txt`

The demonstration database is separate from the default application database.
