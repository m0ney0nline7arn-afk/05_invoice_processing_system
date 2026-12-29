"""Generate a separate, reproducible collection of synthetic invoice PDFs."""
import argparse
import json
import random
import shutil
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
SUPPLIERS = ["Ладога Комплект", "Вектор Снаб", "Маяк Деталь", "Сфера Поставка", "Орбита Тара",
             "Atlas Components", "Cedar Freight", "North Loom", "Copper Finch", "Amber Tools"]
PRODUCTS = ["Крепёж", "Панель", "Кабель", "Упаковка", "Модуль"]
EN_PRODUCTS = ["Fastener", "Panel", "Cable", "Package", "Module"]

def register_font():
    candidates = [Path("C:/Windows/Fonts/arial.ttf"),
                  Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                  Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
                  Path("/Library/Fonts/Arial.ttf")]
    for path in candidates:
        if path.is_file():
            pdfmetrics.registerFont(TTFont("DemoUnicode", str(path)))
            return
    raise RuntimeError("Установите шрифт Arial, DejaVu Sans или Liberation Sans с кириллицей.")

def make_pdf(path, invoice, style, multipage):
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    y = 790
    def line(text, size=11):
        nonlocal y
        if y < 55:
            pdf.showPage()
            y = 790
        pdf.setFont("DemoUnicode", size)
        pdf.drawString(38, y, text)
        y -= 19
    ru = style in (1, 3)
    names = (["Номер счёта", "Поставщик", "Дата", "Валюта", "Сумма без налога", "Скидка", "НДС", "Итого"]
             if ru else ["Invoice number", "Supplier", "Invoice date", "Currency", "Subtotal", "Discount", "Tax", "Total"])
    keys = ["invoice_number", "supplier_name", "invoice_date", "currency", "subtotal", "discount", "tax", "total"]
    for label, key in zip(names[:4], keys[:4]):
        line(f"{label}: {invoice[key]}", 12)
    y -= 12
    if style in (0, 1):
        labels = ["Наименование", "Количество", "Цена", "Сумма строки"] if ru else ["Item", "Quantity", "Unit price", "Line total"]
        for item in invoice["items"]:
            for label, key in zip(labels, ["description", "quantity", "unit_price", "line_total"]):
                line(f"{label}: {item[key]}")
            y -= 5
    else:
        header = ("Unit price | Description | Line total | Quantity" if style == 4 else
                  "Наименование | Количество | Цена | Сумма строки" if ru else "Description | Quantity | Unit price | Line total")
        line(header, 10)
        for index, item in enumerate(invoice["items"]):
            if multipage and index == 2:
                pdf.showPage()
                y = 790
                line(header, 10)
            order = ["unit_price", "description", "line_total", "quantity"] if style == 4 else ["description", "quantity", "unit_price", "line_total"]
            line(" | ".join(str(item[k]) for k in order), 10)
    y -= 12
    for label, key in zip(names[4:], keys[4:]):
        if invoice[key] is not None:
            line(f"{label}: {invoice[key]}")
    pdf.save()

def generate(output, seed=42):
    register_font()
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Каталог не пуст: {output}. Укажите новый каталог.")
    output.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    manifest = []
    for i in range(50):
        style = i % 5
        ru = style in (1, 3)
        items = []
        for j in range(3 + (i % 3 == 0)):
            quantity = rng.randint(1, 9)
            price = Decimal(rng.randint(100, 9000)) / 100
            items.append({"description": (PRODUCTS if ru else EN_PRODUCTS)[(i+j) % 5],
                          "quantity": str(quantity), "unit_price": f"{price:.2f}",
                          "line_total": f"{price*quantity:.2f}"})
        subtotal = sum(Decimal(x["line_total"]) for x in items)
        discount = Decimal("1.00") if i % 4 == 0 else Decimal("0.00")
        tax = ((subtotal-discount)*Decimal("0.10")).quantize(Decimal("0.01")) if i % 3 else Decimal("0.00")
        total = subtotal - discount + tax + (Decimal("5.00") if i < 10 else Decimal("0.00"))
        invoice = {"invoice_number": f"DEMO-{i+1:04d}", "supplier_name": SUPPLIERS[i % 10],
                   "invoice_date": str(date(2026, 1, 1) + timedelta(days=i*5)),
                   "currency": ["UZS", "USD", "RUB"][i % 3], "subtotal": f"{subtotal:.2f}",
                   "discount": f"{discount:.2f}" if discount else None, "tax": f"{tax:.2f}",
                   "total": f"{total:.2f}", "items": items}
        name = f"invoice-{i+1:03d}.pdf"
        make_pdf(output / name, invoice, style, style >= 2 and i % 4 == 0)
        reference = f"invoice-{i+1:03d}.json"
        (output / reference).write_text(json.dumps(invoice, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest.append({"pdf": name, "reference": reference, "format": style,
                         "intentional_error": i < 10, "duplicate": False})
    for i in range(5):
        source = manifest[i]
        name = f"duplicate-{i+1:03d}.pdf"
        shutil.copyfile(output / source["pdf"], output / name)
        manifest.append({**source, "pdf": name, "duplicate": True})
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "demo")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--demo-db", type=Path, help="Отдельное хранилище для демонстрации")
    args = parser.parse_args()
    try:
        manifest = generate(args.output, args.seed)
        if args.demo_db:
            from workspace import Workspace
            ws = Workspace(args.demo_db)
            for item in manifest:
                path = args.output / item["pdf"]
                ws.upload(path.name, path.read_bytes())
        print(f"Создано PDF: {len(manifest)}. Каталог: {args.output}")
    except (FileExistsError, RuntimeError) as exc:
        parser.error(str(exc))

if __name__ == "__main__":
    main()
