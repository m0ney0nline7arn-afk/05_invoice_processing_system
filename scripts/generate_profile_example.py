"""Generate a PDF with a supplier-specific invoice-number label."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reportlab.pdfgen import canvas
from generate_demo_data import register_font

def main():
    output = ROOT / "docs" / "scenarios"
    output.mkdir(parents=True, exist_ok=True)
    pdf_path = output / "supplier-profile.pdf"
    ref_path = output / "supplier-profile.json"
    if pdf_path.exists() or ref_path.exists():
        raise FileExistsError("Пример уже существует.")
    register_font()
    ref = json.loads((ROOT / "docs/demo/invoice-011.json").read_text(encoding="utf-8"))
    ref["invoice_number"] = "PROFILE-001"
    pdf = canvas.Canvas(str(pdf_path), invariant=1)
    pdf.setFont("DemoUnicode", 11)
    lines = [f"Код документа: {ref['invoice_number']}", f"Поставщик: {ref['supplier_name']}",
             f"Дата: {ref['invoice_date']}", f"Валюта: {ref['currency']}"]
    for item in ref["items"]:
        lines.extend([f"Наименование: {item['description']}", f"Количество: {item['quantity']}",
                      f"Цена: {item['unit_price']}", f"Сумма строки: {item['line_total']}"])
    for label, key in [("Сумма без налога", "subtotal"), ("Скидка", "discount"),
                       ("НДС", "tax"), ("Итого", "total")]:
        if ref[key] is not None:
            lines.append(f"{label}: {ref[key]}")
    y = 780
    for line in lines:
        if y < 50:
            pdf.showPage()
            pdf.setFont("DemoUnicode", 11)
            y = 780
        pdf.drawString(40, y, line)
        y -= 20
    pdf.save()
    ref_path.write_text(json.dumps(ref, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
