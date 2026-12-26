
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal


@dataclass
class SyntheticInvoiceItem:
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


@dataclass
class SyntheticInvoice:
    invoice_number: str
    supplier_name: str
    invoice_date: date | str
    currency: str
    items: list[SyntheticInvoiceItem]
    subtotal: Decimal
    tax: Decimal
    total: Decimal


SUPPLIERS = [
    "ABC Supplies",
    "Global Trading",
    "Tech Distribution",
    "Office Solutions",
    "Industrial Parts",
    "Digital Market",
    "Prime Wholesale",
    "Universal Goods",
]

PRODUCTS = [
    "Office Paper",
    "Printer Ink",
    "Laptop Stand",
    "USB Cable",
    "Wireless Mouse",
    "Keyboard",
    "Monitor",
    "Desk Lamp",
    "Storage Box",
    "Network Adapter",
    "External Drive",
    "Office Chair",
    "Notebook",
    "Packaging Materials",
    "Power Adapter",
]

CURRENCIES = ["USD", "EUR", "GBP"]

MONEY_PRECISION = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    return value.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP
    )


def generate_invoice(
    invoice_index: int,
    rng: random.Random
) -> SyntheticInvoice:

    supplier = rng.choice(SUPPLIERS)

    invoice_number = f"INV-SYN-{invoice_index:04d}"

    start_date = date(2026, 1, 1)
    random_days = rng.randint(0, 364)

    invoice_date = start_date + timedelta(days=random_days)

    currency = rng.choice(CURRENCIES)

    item_count = rng.randint(2, 5)

    selected_products = rng.sample(
        PRODUCTS,
        k=item_count
    )

    items = []

    for product in selected_products:

        quantity = Decimal(rng.randint(1, 30))

        unit_price = Decimal(
            rng.randint(100, 50000)
        ) / Decimal("100")

        line_total = round_money(
            quantity * unit_price
        )

        items.append(
            SyntheticInvoiceItem(
                description=product,
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total
            )
        )

    subtotal = round_money(
        sum(
            (item.line_total for item in items),
            Decimal("0.00")
        )
    )

    tax_rate = Decimal(
        rng.choice([0, 5, 10, 12, 15, 20])
    ) / Decimal("100")

    tax = round_money(subtotal * tax_rate)

    total = round_money(subtotal + tax)

    return SyntheticInvoice(
        invoice_number=invoice_number,
        supplier_name=supplier,
        invoice_date=invoice_date,
        currency=currency,
        items=items,
        subtotal=subtotal,
        tax=tax,
        total=total
    )


def generate_invoices(
    count: int = 10,
    seed: int = 42
) -> list[SyntheticInvoice]:

    if count <= 0:
        raise ValueError("Invoice count must be greater than zero.")

    rng = random.Random(seed)

    return [
        generate_invoice(index, rng)
        for index in range(1, count + 1)
    ]


if __name__ == "__main__":

    invoices = generate_invoices(count=5, seed=42)

    for invoice in invoices:

        print("\n================================")
        print(f"Number:   {invoice.invoice_number}")
        print(f"Supplier: {invoice.supplier_name}")
        print(f"Date:     {invoice.invoice_date}")
        print(f"Currency: {invoice.currency}")

        for item in invoice.items:
            print(
                f"{item.description}: "
                f"{item.quantity} x {item.unit_price} "
                f"= {item.line_total}"
            )

        print(f"Subtotal: {invoice.subtotal}")
        print(f"Tax:      {invoice.tax}")
        print(f"Total:    {invoice.total}")
