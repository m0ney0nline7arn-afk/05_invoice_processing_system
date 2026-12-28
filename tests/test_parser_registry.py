import pytest

from invoice_parser import (
    PARSER_REGISTRY,
    ParsedInvoice,
    UnknownInvoiceLayoutError,
    parse_invoice_text,
    register_invoice_parser,
    unregister_invoice_parser,
)


@pytest.fixture
def cleanup_test_parser():
    layout = "test_layout"

    unregister_invoice_parser(layout)

    yield layout

    unregister_invoice_parser(layout)


def test_standard_parser_is_registered():
    assert "standard_v1" in PARSER_REGISTRY


def test_register_custom_parser(cleanup_test_parser):
    layout = cleanup_test_parser

    def custom_parser(text):
        return ParsedInvoice(
            invoice_number="TEST-001",
            supplier_name="Test Supplier",
            invoice_date="2026-01-01",
            currency="USD",
            subtotal="100.00",
            tax="10.00",
            total="110.00",
            items=[],
        )

    register_invoice_parser(layout, custom_parser)

    result = parse_invoice_text(
        "test invoice",
        layout=layout,
    )

    assert result.invoice_number == "TEST-001"


def test_unknown_layout_raises_error():
    with pytest.raises(UnknownInvoiceLayoutError):
        parse_invoice_text(
            "test invoice",
            layout="unknown_layout",
        )


def test_duplicate_parser_registration_raises_error(
    cleanup_test_parser,
):
    layout = cleanup_test_parser

    def custom_parser(text):
        return None

    register_invoice_parser(layout, custom_parser)

    with pytest.raises(ValueError):
        register_invoice_parser(layout, custom_parser)