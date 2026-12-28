
# Architecture and Extension Points

## 1. Module Responsibilities

| Module                 | Responsibility                                 |
| ---------------------- | ---------------------------------------------- |
| pdf_extractor.py       | Extract text from PDF files                    |
| invoice_parser.py      | Detect invoice layout and parse extracted text |
| invoice_transformer.py | Convert extracted strings into typed data      |
| invoice_validator.py   | Validate invoice fields and values             |
| invoice_calculator.py  | Calculate totals and verify financial values   |
| database.py            | SQLite initialization, storage and retrieval   |
| invoice_processor.py   | Coordinate the invoice processing pipeline     |
| main.py                | CLI commands and user interaction              |

## 2. Processing Pipeline

PDF file
    |
    v
pdf_extractor.py
    |
    v
invoice_parser.py
    |
    v
invoice_transformer.py
    |
    v
invoice_validator.py
    |
    v
invoice_calculator.py
    |
    v
database.py

invoice_processor.py coordinates the pipeline.
main.py provides the CLI interface.

## 3. Extension Points

### 3.1 Multiple Invoice Layouts

Current implementation:

- PARSER_REGISTRY
- register_invoice_parser()
- unregister_invoice_parser()
- parse_invoice_text()

Future possibilities:

- Additional invoice layouts
- Supplier-specific parsers
- Different parsing strategies

### 3.2 PDF Extraction and OCR

Current implementation:

- PDF text extraction through pdf_extractor.py

Future possibilities:

- OCR for scanned PDFs
- Alternative PDF extraction engines
- Image preprocessing

OCR is not implemented.

### 3.3 Data Export

Current implementation:

- JSON export

Future possibilities:

- CSV export
- Excel export
- External reporting systems

### 3.4 Database

Current implementation:

- SQLite storage
- Invoice retrieval
- Processing error storage

Future possibilities:

- PostgreSQL
- Other database backends

### 3.5 Processing

Current implementation:

- Single-invoice processing
- Central orchestration through invoice_processor.py

Future possibilities:

- Batch processing
- Background jobs
- API integration
- Manual review workflow

### 3.6 User Interface

Current implementation:

- CLI through main.py

Future possibilities:

- Web interface
- Desktop GUI
- REST API

## 4. Reusable Components

Potential candidates for the common templates folder:

- PDF text extraction
- SQLite connection management
- Database initialization
- Synthetic data generation
- Logging configuration
- Processing error handling
- CLI command structure
- Pytest test structure

These components should be evaluated for reuse
after the project architecture is finalized.

## 5. Current Scope

The following features are intentionally not implemented:

- OCR
- Additional invoice parsers
- Excel and CSV export
- GUI
- Manual review
- Batch processing
- REST API
- PostgreSQL support

The current objective is a stable local invoice-processing core.
