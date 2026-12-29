"""Exports for the local review workspace."""
import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook
from workspace import FIELDS

LABELS = {
    "invoice_number": "Номер счёта", "invoice_date": "Дата", "due_date": "Срок оплаты",
    "currency": "Валюта", "document_type": "Тип документа", "supplier_name": "Поставщик",
    "supplier_tax_id": "ИНН поставщика", "supplier_address": "Адрес поставщика",
    "supplier_account": "Счёт поставщика", "supplier_bank": "Банк поставщика",
    "supplier_bank_code": "Код банка поставщика", "supplier_phone": "Телефон поставщика",
    "supplier_email": "Email поставщика", "buyer_name": "Покупатель", "buyer_tax_id": "ИНН покупателя",
    "buyer_address": "Адрес покупателя", "buyer_account": "Счёт покупателя",
    "buyer_bank": "Банк покупателя", "buyer_bank_code": "Код банка покупателя",
    "buyer_phone": "Телефон покупателя", "buyer_email": "Email покупателя", "comment": "Комментарий",
    "subtotal": "Без налога", "discount": "Скидка", "tax": "Налог", "total": "Итого",
}
ITEM_COLUMNS = ("description", "code", "unit", "quantity", "unit_price", "discount", "tax_rate", "tax", "line_total")
ITEM_NAMES = ("Наименование", "Код", "Ед. изм.", "Количество", "Цена", "Скидка", "Ставка налога", "Налог", "Сумма строки")

def records(documents):
    return [{"id": d["id"], "status": d["status"], "filename": d["filename"], **d["data"]} for d in documents]

def json_bytes(documents):
    return json.dumps({"schema_version": 1, "invoices": records(documents)}, ensure_ascii=False, indent=2).encode()

def csv_bytes(documents, items=False, delimiter=";"):
    out = io.StringIO(newline="")
    if items:
        writer = csv.writer(out, delimiter=delimiter)
        writer.writerow(["ID", "Номер счёта", "№"] + list(ITEM_NAMES))
        for doc in documents:
            for index, item in enumerate(doc["data"].get("items", []), 1):
                writer.writerow([doc["id"], doc["data"].get("invoice_number"), index] +
                                [item.get(k) for k in ITEM_COLUMNS])
    else:
        writer = csv.writer(out, delimiter=delimiter)
        writer.writerow(["ID", "Статус"] + [LABELS[k] for k in FIELDS])
        for doc in documents:
            writer.writerow([doc["id"], doc["status"]] + [doc["data"].get(k) for k in FIELDS])
    return out.getvalue().encode("utf-8-sig")

def excel_bytes(documents):
    book = Workbook()
    sheet = book.active
    sheet.title = "Счета"
    sheet.append(["ID", "Статус"] + [LABELS[k] for k in FIELDS])
    items = book.create_sheet("Позиции")
    items.append(["ID", "Номер счёта", "№"] + list(ITEM_NAMES))
    suppliers = book.create_sheet("Поставщики")
    suppliers.append(["Название", "ИНН", "Адрес", "Банк", "Счёт", "Код банка"])
    issues = book.create_sheet("Проверки")
    issues.append(["ID", "Поле", "Уровень", "Причина", "Действие"])
    seen = set()
    def typed(key, value):
        if value is None:
            return None
        if key in ("subtotal", "discount", "tax", "total", "quantity", "unit_price", "line_total", "tax_rate"):
            try:
                number = Decimal(str(value))
                return number if number.is_finite() else value
            except InvalidOperation:
                return value
        if key in ("invoice_date", "due_date"):
            try:
                return date.fromisoformat(str(value))
            except ValueError:
                return value
        return value
    for doc in documents:
        data = doc["data"]
        sheet.append([doc["id"], doc["status"]] + [typed(k, data.get(k)) for k in FIELDS])
        for column, key in enumerate(FIELDS, 3):
            if key in ("subtotal", "discount", "tax", "total"):
                sheet.cell(sheet.max_row, column).number_format = '#,##0.00'
            elif key in ("invoice_date", "due_date"):
                sheet.cell(sheet.max_row, column).number_format = 'dd.mm.yyyy'
        for i, item in enumerate(data.get("items", []), 1):
            items.append([doc["id"], data.get("invoice_number"), i] + [typed(k, item.get(k)) for k in ITEM_COLUMNS])
            for column, key in enumerate(ITEM_COLUMNS, 4):
                if key in ("unit_price", "line_total", "discount", "tax"):
                    items.cell(items.max_row, column).number_format = '#,##0.00'
        name = (data.get("supplier_name"), data.get("supplier_tax_id"))
        if name[0] and name not in seen:
            seen.add(name)
            suppliers.append([data.get("supplier_" + k) for k in ("name", "tax_id", "address", "bank", "account", "bank_code")])
        for issue in doc["issues"]:
            issues.append([doc["id"]] + [issue.get(k) for k in ("field", "level", "reason", "action")])
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    for ws in book:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1E293B")
        for col in ws.columns:
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(45, max(12, max(len(str(c.value or "")) for c in col) + 2))
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
