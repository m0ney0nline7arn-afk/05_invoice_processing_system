# Invoice Processing Demo Dataset

## Generation parameters

- Seed: 42
- Valid PDFs: 5
- Invalid PDFs: 10
- Duplicate PDFs: 1
- Total PDFs: 16

## Directory structure

- valid/ — valid invoices.
- invalid/ — invalid invoices and special PDF files.
- duplicates/ — duplicate invoice scenarios.

## Expected results

- expected_invoices.csv
- expected_items.csv
- manifest.json

## Reproducibility

The same seed and generator version produce the same invoice data.
PDF hashes may differ because of generation timestamps.

## Safety

All invoice data is synthetic.
