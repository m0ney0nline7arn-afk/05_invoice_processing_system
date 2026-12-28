# Invoice Processing System

A local Python application for extracting, validating, calculating,
and storing invoice data from PDF documents.

## 1. Business Problem

Businesses receive invoices in PDF format and often process their
data manually.

Manual processing takes time and creates risks:

- Incorrect data entry
- Calculation mistakes
- Missing invoice information
- Duplicate invoice records
- Difficulties maintaining an invoice register

## 2. Solution

Invoice Processing System automates the basic invoice-processing
workflow using a local Python application and SQLite database.

The application extracts text from supported PDF invoices,
parses invoice fields, transforms values into structured data,
validates the information, checks calculations, and stores
successfully processed invoices.

## 3. Target Customers

Potential users:

- Small and medium-sized businesses
- Accounting departments
- Administrative teams
- Companies processing recurring PDF invoices
- Freelancers and service providers

## 4. Current Features

- PDF text extraction
- Invoice layout detection
- Structured invoice data extraction
- Invoice data transformation
- Required-field validation
- Financial calculation validation
- Duplicate invoice detection
- SQLite database storage
- Invoice register
- Individual invoice retrieval
- Processing error logging and storage
- JSON export
- Synthetic demo dataset
- Automated tests

## 5. Technology Stack

- Python
- SQLite
- pypdf
- ReportLab
- pytest
- JSON
- Git

## 6. Architecture

The application uses a modular processing pipeline:

PDF document
    |
    v
PDF text extraction
    |
    v
Layout detection and parsing
    |
    v
Data transformation
    |
    v
Validation and calculations
    |
    v
SQLite persistence

Main modules:

| Module                 | Responsibility                       |
| ---------------------- | ------------------------------------ |
| pdf_extractor.py       | Extract text from PDF                |
| invoice_parser.py      | Detect layout and parse invoice data |
| invoice_transformer.py | Convert values into typed data       |
| invoice_validator.py   | Validate invoice fields              |
| invoice_calculator.py  | Verify financial calculations        |
| invoice_processor.py   | Coordinate processing                |
| database.py            | SQLite storage and retrieval         |
| main.py                | Command-line interface               |

Detailed architecture:

- docs/ARCHITECTURE_AND_EXTENSION_POINTS.md

## 7. Project Structure

    05_invoice_processing_system/
    ├── data/
    │   ├── demo/
    │   ├── exports/
    │   └── logs/
    ├── docs/
    │   ├── ARCHITECTURE_AND_EXTENSION_POINTS.md
    │   ├── REUSABLE_COMPONENTS.md
    │   ├── screenshots/
    │   └── examples/
    ├── scripts/
    ├── tests/
    ├── database.py
    ├── invoice_calculator.py
    ├── invoice_parser.py
    ├── invoice_processor.py
    ├── invoice_transformer.py
    ├── invoice_validator.py
    ├── main.py
    ├── pdf_extractor.py
    ├── requirements.txt
    └── requirements-dev.txt

## 8. Installation

Clone or download the repository.

Create a virtual environment:

    python -m venv .venv

Activate it on Windows PowerShell:

    .venv\Scripts\Activate.ps1

Install dependencies:

    python -m pip install -r requirements.txt

Install development dependencies:

    python -m pip install -r requirements-dev.txt

## 9. Usage

Initialize the database:

    python main.py init

Process an invoice:

    python main.py process data/demo/valid/valid_01.pdf

View the invoice register:

    python main.py list

View an individual invoice:

    python main.py show 1

Export invoice records to JSON:

    python main.py export-json

For available command options:

    python main.py --help

## 10. Demo Dataset

The project includes synthetic invoice documents for testing.

Generate the demo dataset:

    python scripts/generate_demo.py

The generated dataset includes valid, invalid, and duplicate
invoice scenarios.

All demonstration invoice data is synthetic.

## 11. Testing

Run the complete test suite:

    python -m pytest -v

The current project test suite contains 89 tests.

Compile Python modules:

    python -m compileall -q .

## 12. Current Limitations

- Supports the currently implemented standard_v1 invoice layout.
- PDF text extraction requires a readable text layer.
- Scanned documents requiring OCR are not supported.
- No graphical user interface.
- No REST API.
- No cloud deployment.
- No direct accounting-system integration.
- No implemented Excel or CSV invoice export.
- No implemented batch-processing interface.

## 13. Possible Future Extensions

- OCR for scanned invoices
- Additional invoice layouts
- Supplier-specific parsing
- Excel and CSV export
- Batch processing
- Manual review interface
- Web application
- REST API
- Accounting software integrations
- Cloud deployment

These are potential extensions, not features of the current version.

## 14. Project Status

**Status: In Development**

The core invoice-processing workflow is implemented and tested.

Currently available:

- PDF text extraction and parsing
- Invoice validation and financial calculations
- Duplicate detection
- SQLite database storage
- Command-line interface
- JSON export
- Automated test suite
- Synthetic demonstration dataset

Further development:

- Portfolio documentation and visual materials
- Additional invoice layouts
- OCR support for scanned documents
- Batch processing
- Excel and CSV export
- External system integrations

The project is currently a functional command-line prototype. It is not yet a production-ready commercial produc

The project has a modular architecture, automated tests,
local database persistence, synthetic demonstration data,
and a command-line interface.

It is intended as a portfolio demonstration of document
processing and business workflow automation.
