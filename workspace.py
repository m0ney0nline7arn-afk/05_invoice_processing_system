"""Local review workspace for invoice documents."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path

from pypdf import PdfReader
import pymupdf
from pdf_extractor import extract_pdf_text

ROOT = Path(__file__).resolve().parent
DEFAULT_HOME = Path(os.environ.get("INVOICE_WORKSPACE", ROOT / "data" / "workspace"))
FIELDS = ("invoice_number", "invoice_date", "due_date", "currency", "document_type",
          "supplier_name", "supplier_tax_id", "supplier_address", "supplier_account",
          "supplier_bank", "supplier_bank_code", "supplier_phone", "supplier_email",
          "buyer_name", "buyer_tax_id", "buyer_address", "buyer_account", "buyer_bank",
          "buyer_bank_code", "buyer_phone", "buyer_email", "comment", "subtotal",
          "discount", "tax", "total")
LABELS = {
    "invoice_number": ["INVOICE NO", "INVOICE №", "Invoice number", "Номер счета", "Номер счёта", "Счет №", "Счёт №"],
    "invoice_date": ["Date", "Invoice date", "Дата", "Дата счета", "Дата счёта"],
    "due_date": ["Due date", "Срок оплаты", "Оплатить до"],
    "currency": ["Currency", "Валюта"],
    "document_type": ["Document type", "Тип документа"],
    "supplier_name": ["Supplier", "Seller", "Поставщик", "Продавец"],
    "buyer_name": ["Buyer", "Customer", "Покупатель", "Заказчик"],
    "supplier_tax_id": ["Supplier INN", "Supplier STIR", "ИНН поставщика", "STIR поставщика"],
    "buyer_tax_id": ["Buyer INN", "ИНН покупателя"],
    "supplier_address": ["Supplier address", "Адрес поставщика"],
    "buyer_address": ["Buyer address", "Адрес покупателя"],
    "supplier_account": ["Supplier account", "Счёт поставщика", "Расчетный счет поставщика"],
    "buyer_account": ["Buyer account", "Счёт покупателя"],
    "supplier_bank": ["Supplier bank", "Банк поставщика"],
    "buyer_bank": ["Buyer bank", "Банк покупателя"],
    "supplier_bank_code": ["Supplier BIC", "Supplier MFO", "БИК поставщика", "МФО поставщика"],
    "buyer_bank_code": ["Buyer BIC", "БИК покупателя", "МФО покупателя"],
    "supplier_phone": ["Supplier phone", "Телефон поставщика"],
    "buyer_phone": ["Buyer phone", "Телефон покупателя"],
    "supplier_email": ["Supplier email", "Email поставщика"],
    "buyer_email": ["Buyer email", "Email покупателя"],
    "comment": ["Comment", "Основание", "Комментарий"],
    "subtotal": ["Subtotal", "Сумма без налога", "Итого без НДС"],
    "discount": ["Discount", "Скидка"],
    "tax": ["Tax", "VAT", "НДС", "Сумма налога"],
    "total": ["Total", "Итого", "Итоговая сумма", "Всего к оплате"],
}
ITEM_LABELS = {
    "description": ["Item", "Description", "Наименование", "Товар"],
    "quantity": ["Quantity", "Количество", "Кол-во"],
    "unit_price": ["Unit price", "Цена", "Цена за единицу"],
    "line_total": ["Line total", "Сумма строки", "Сумма"],
    "code": ["Code", "SKU", "Артикул", "Код"],
    "unit": ["Unit", "Ед. изм."],
    "discount": ["Item discount", "Скидка позиции"],
    "tax_rate": ["Tax rate", "Ставка НДС"],
    "tax": ["Item tax", "НДС позиции"],
}
MONEY = {"subtotal", "discount", "tax", "total"}
ITEM_NUMBERS = {"quantity", "unit_price", "line_total", "discount", "tax_rate", "tax"}
CURRENCIES = {"руб": "RUB", "рубли": "RUB", "₽": "RUB", "сум": "UZS",
              "сўм": "UZS", "so'm": "UZS", "$": "USD", "доллар": "USD", "€": "EUR"}

def decimal_text(value):
    if value is None or str(value).strip() == "":
        return None
    s = re.sub(r"[\s\u00a0\u202f]", "", str(value))
    if "," in s and "." in s:
        sep = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if sep == "," else ",", "").replace(sep, ".")
    else:
        s = s.replace(",", ".")
    number = Decimal(s)
    if not number.is_finite():
        raise InvalidOperation
    return str(number)

def date_text(value):
    if value is None or not str(value).strip():
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError("Некорректная дата")

def _matches(text, aliases):
    names = "|".join(re.escape(x) for x in sorted(aliases, key=len, reverse=True))
    if not names:
        return []
    return list(re.finditer(r"^[ \t]*(?:" + names + r")[ \t]*:[ \t]*([^\r\n]*)",
                            text, re.I | re.M))

def table_items(path, rules):
    """Read simple column-aligned or pipe-separated invoice tables across pages."""
    aliases = {k: list(v) for k, v in ITEM_LABELS.items()}
    for key, names in rules.get("columns", {}).items():
        if key in aliases and isinstance(names, list):
            aliases[key] = [str(x) for x in names] + aliases[key]
    lookup = {name.casefold().strip(): key for key, names in aliases.items() for name in names}
    def split(line):
        return [x.strip() for x in (line.strip().strip("|").split("|") if "|" in line
                else re.split(r"\s{2,}|\t", line.strip()))]
    result, mapping = [], None
    reader = PdfReader(str(path))
    for page in reader.pages:
        text = page.extract_text(extraction_mode="layout") or ""
        for line in text.splitlines():
            cols = split(line)
            keys = [lookup.get(c.casefold()) for c in cols]
            if "description" in keys and "quantity" in keys and "unit_price" in keys:
                mapping = keys
                continue
            if not mapping or len(cols) != len(mapping):
                continue
            if any(":" in c for c in cols):
                continue
            item = {k: None for k in ITEM_LABELS}
            for key, val in zip(mapping, cols):
                if key:
                    item[key] = val or None
            try:
                if not all(decimal_text(item.get(k)) is not None for k in ("quantity", "unit_price", "line_total")):
                    continue
            except (InvalidOperation, ValueError):
                continue
            result.append(item)
    return result

def extract_fields(path, rules=None):
    rules = rules or {}
    text = extract_pdf_text(path)
    page_texts = [page.extract_text() or "" for page in PdfReader(str(path)).pages]
    data = {field: None for field in FIELDS}
    data["_pdf_type"] = ("Текстовый" if all(p.strip() for p in page_texts)
                         else "Смешанный" if any(p.strip() for p in page_texts) else "Сканированный")
    evidence = {}
    aliases = {k: list(v) for k, v in LABELS.items()}
    for key, names in rules.get("aliases", {}).items():
        if key in aliases and isinstance(names, list):
            aliases[key] = [str(x) for x in names] + aliases[key]
    warnings = []
    for field, names in aliases.items():
        found = _matches(text, names)
        vals = list(dict.fromkeys(m.group(1).strip() for m in found if m.group(1).strip()))
        if vals:
            data[field] = vals[0]
            page_number = next((i for i, page in enumerate(page_texts, 1)
                                if _matches(page, names)), None)
            evidence[field] = {"raw": vals[0], "method": "label", "page": page_number,
                               "fragment": found[0].group(0).strip()}
        if len(vals) > 1:
            warnings.append({"field": field, "level": "warning", "reason": "Противоречивые значения",
                             "action": "Сверьте значения с PDF", "values": vals})
    with pymupdf.open(str(path)) as pdf:
        for entry in evidence.values():
            if entry["page"]:
                boxes = pdf[entry["page"] - 1].search_for(entry["fragment"])
                if boxes:
                    entry["bbox"] = list(boxes[0])
    if data["currency"]:
        c = data["currency"].strip().lower()
        data["currency"] = CURRENCIES.get(c, c.upper())
    items = []
    starts = _matches(text, ITEM_LABELS["description"])
    for i, match in enumerate(starts):
        block = text[match.end():starts[i+1].start() if i+1 < len(starts) else len(text)]
        item = {k: None for k in ITEM_LABELS}
        item["description"] = match.group(1).strip() or None
        for key, names in ITEM_LABELS.items():
            if key == "description":
                continue
            m = _matches(block, names)
            if m:
                item[key] = m[0].group(1).strip() or None
        items.append(item)
    if not items:
        items = table_items(path, rules)
    for field in ("invoice_date", "due_date"):
        if data.get(field):
            try:
                if rules.get("date_format"):
                    data[field] = datetime.strptime(data[field], rules["date_format"]).date().isoformat()
                else:
                    data[field] = date_text(data[field])
            except ValueError:
                pass
    def normalize_number(value):
        if rules.get("decimal_separator") == "," and value is not None:
            value = str(value).replace(".", "")
        return decimal_text(value)
    for field in MONEY:
        if data.get(field) is not None:
            try:
                data[field] = normalize_number(data[field])
            except (InvalidOperation, ValueError):
                pass
    for item in items:
        for field in ITEM_NUMBERS:
            if item.get(field) is not None:
                try:
                    item[field] = normalize_number(item[field])
                except (InvalidOperation, ValueError):
                    pass
    if rules.get("tax_mode") in ("included", "separate"):
        data["_tax_mode"] = rules["tax_mode"]
    data["items"] = items
    return data, evidence, warnings

def validate(data, tolerance="0.01", required=None):
    issues = []
    def add(field, level, reason, action="Сверьте с исходным документом"):
        issues.append({"field": field, "level": level, "reason": reason, "action": action,
                       "value": data.get(field), "status": "Открыто"})
    required = required if required is not None else ["invoice_number", "invoice_date", "supplier_name", "currency", "total"]
    for field in required:
        if data.get(field) in (None, ""):
            add(field, "error", "Обязательное поле отсутствует")
    numbers = {}
    for field in MONEY:
        try:
            value = decimal_text(data.get(field))
            numbers[field] = Decimal(value) if value is not None else None
            if numbers[field] is not None and numbers[field] < 0:
                add(field, "error", "Отрицательная сумма")
        except (InvalidOperation, ValueError):
            add(field, "error", "Некорректное число")
    for field in ("invoice_date", "due_date"):
        try:
            date_text(data.get(field))
        except ValueError:
            add(field, "error", "Некорректная дата")
    if data.get("currency") and not re.fullmatch(r"[A-Z]{3}", str(data["currency"])):
        add("currency", "error", "Ожидается трёхбуквенный код валюты")
    tol = Decimal(tolerance)
    lines = []
    for i, item in enumerate(data.get("items") or []):
        label = f"items[{i+1}]"
        if not item.get("description"):
            add(label, "error", "Нет наименования позиции")
        try:
            q, p, t = (decimal_text(item.get(k)) for k in ("quantity", "unit_price", "line_total"))
            if None in (q, p, t):
                add(label, "info", "Недостаточно данных для проверки строки")
                continue
            q, p, t = map(Decimal, (q, p, t))
            if q <= 0 or p < 0 or t < 0:
                add(label, "error", "Некорректные значения позиции")
            elif abs(q * p - t) > tol:
                add(label, "error", "Сумма строки не совпадает с количеством × ценой")
            lines.append(t)
        except (InvalidOperation, ValueError):
            add(label, "error", "Некорректное число в позиции")
    if not data.get("items"):
        add("items", "info", "Недостаточно данных для проверки строк")
    if lines and len(lines) == len(data.get("items", [])) and numbers.get("subtotal") is not None:
        if abs(sum(lines, Decimal(0)) - numbers["subtotal"]) > tol:
            add("subtotal", "warning", "Сумма строк отличается от суммы без налога")
    if all(numbers.get(k) is not None for k in ("subtotal", "tax", "total")):
        expected = numbers["subtotal"] + (Decimal(0) if data.get("_tax_mode") == "included" else numbers["tax"]) - (numbers.get("discount") or Decimal(0))
        if abs(expected - numbers["total"]) > tol:
            add("total", "error", "Итог отличается от суммы без налога с учётом налога и скидки")
    else:
        add("total", "info", "Недостаточно данных для проверки итога")
    return issues

class Workspace:
    def __init__(self, home=None):
        self.home = Path(home if home is not None else os.environ.get("INVOICE_WORKSPACE", DEFAULT_HOME))
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "originals").mkdir(exist_ok=True)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
              id INTEGER PRIMARY KEY, filename TEXT NOT NULL, original TEXT NOT NULL,
              digest TEXT NOT NULL, pages INTEGER, status TEXT NOT NULL, data TEXT,
              evidence TEXT, issues TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
              archived INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS document_digest ON documents(digest);
            CREATE TABLE IF NOT EXISTS versions (
              id INTEGER PRIMARY KEY, document_id INTEGER REFERENCES documents(id),
              kind TEXT, data TEXT, issues TEXT, reason TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS suppliers (
              id INTEGER PRIMARY KEY, name TEXT, details TEXT, rules TEXT, active INTEGER DEFAULT 1);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS batches (id INTEGER PRIMARY KEY, results TEXT,
              created TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS changes (id INTEGER PRIMARY KEY,
              document_id INTEGER REFERENCES documents(id), field TEXT, old_value TEXT,
              new_value TEXT, reason TEXT, author TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
            """)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.home / "workspace.sqlite3")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def setting(self, key, default=None):
        with self.db() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.db() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value, ensure_ascii=False)))

    def documents(self):
        with self.db() as db:
            rows = db.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
        return [self.decode(r) for r in rows]

    @staticmethod
    def decode(row):
        out = dict(row)
        for key in ("data", "evidence", "issues"):
            if key in out:
                out[key] = json.loads(out[key]) if out[key] else ({} if key != "issues" else [])
        return out

    def document(self, doc_id):
        with self.db() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        return self.decode(row) if row else None

    def history(self, doc_id):
        with self.db() as db:
            rows = db.execute("SELECT * FROM versions WHERE document_id=? ORDER BY id DESC", (doc_id,)).fetchall()
        return [self.decode(r) for r in rows]

    def changes(self, doc_id):
        with self.db() as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM changes WHERE document_id=? ORDER BY id DESC", (doc_id,))]

    def _rules(self, supplier):
        if not supplier:
            return {}
        with self.db() as db:
            row = db.execute("SELECT rules FROM suppliers WHERE name=? AND active=1 ORDER BY id LIMIT 1",
                             (supplier,)).fetchone()
        return json.loads(row[0]) if row else {}

    def analyze(self, path):
        data, evidence, issues = extract_fields(path)
        if not any(data.get(k) for k in ("invoice_number", "supplier_name", "invoice_date", "total")):
            raise ValueError("Поля счёта не распознаны. Введите данные вручную.")
        rules = self._rules(data.get("supplier_name"))
        if rules:
            data, evidence, issues = extract_fields(path, rules)
        if data.get("_pdf_type") == "Смешанный":
            issues.append({"field": "document", "level": "warning", "reason": "Часть страниц не содержит текста",
                           "action": "Сверьте все страницы вручную"})
        issues += self.check(data)
        return data, evidence, issues

    def check(self, data):
        return validate(data, self.setting("tolerance", "0.01"), self.setting("required", None))

    def upload(self, filename, content, allow_duplicate=False):
        if len(content) > self.setting("max_mb", 20) * 1024 * 1024:
            raise ValueError("Превышен допустимый размер файла")
        if not filename.lower().endswith(".pdf") or not content.startswith(b"%PDF-"):
            raise ValueError("Ожидается PDF")
        digest = hashlib.sha256(content).hexdigest()
        with self.db() as db:
            duplicate = db.execute("SELECT id FROM documents WHERE digest=? ORDER BY id LIMIT 1", (digest,)).fetchone()
        if duplicate and not allow_duplicate:
            return {"status": "Дубликат", "id": duplicate[0], "filename": filename}
        import io as io_module
        reader = PdfReader(io_module.BytesIO(content))
        if reader.is_encrypted:
            raise ValueError("PDF защищён паролем")
        pages = len(reader.pages)
        if not pages or pages > self.setting("max_pages", 100):
            raise ValueError("Недопустимое число страниц")
        internal = uuid.uuid4().hex + ".pdf"
        path = self.home / "originals" / internal
        path.write_bytes(content)
        try:
            data, evidence, issues = self.analyze(path)
            status = "Требует проверки"
            for other_id in self.possible_duplicates(data):
                issues.append({"field": "invoice_number", "level": "warning",
                               "reason": f"Возможный дубликат: {other_id}",
                               "action": "Сравните документы"})
        except Exception as exc:
            data, evidence = {k: None for k in FIELDS}, {}
            data["items"] = []
            if not any((p.extract_text() or "").strip() for p in reader.pages):
                data["_pdf_type"] = "Сканированный"
            issues = [{"field": "document", "level": "error", "reason": str(exc),
                       "action": "Введите данные вручную или установите OCR для сканов"}]
            status = "Ошибка"
        with self.db() as db:
            cur = db.execute("INSERT INTO documents(filename,original,digest,pages,status,data,evidence,issues) VALUES (?,?,?,?,?,?,?,?)",
                (filename, internal, digest, pages, status, self.dumps(data), self.dumps(evidence), self.dumps(issues)))
            doc_id = cur.lastrowid
            self._version(db, doc_id, "Извлечение", data, issues, "Первичная обработка")
        return {"status": status, "id": doc_id, "filename": filename, "pages": pages,
                "bytes": len(content)}

    @staticmethod
    def dumps(value):
        return json.dumps(value, ensure_ascii=False, default=str)

    def _version(self, db, doc_id, kind, data, issues, reason):
        db.execute("INSERT INTO versions(document_id,kind,data,issues,reason) VALUES (?,?,?,?,?)",
                   (doc_id, kind, self.dumps(data), self.dumps(issues), reason))

    def possible_duplicates(self, data, exclude=None):
        result = []
        for doc in self.documents():
            if doc["id"] == exclude:
                continue
            other = doc["data"]
            norm = lambda value: str(value or "").casefold().strip()
            same_supplier = bool(norm(data.get("supplier_name"))) and norm(data.get("supplier_name")) == norm(other.get("supplier_name"))
            number, other_number = norm(data.get("invoice_number")), norm(other.get("invoice_number"))
            same_number = bool(number and other_number) and number == other_number
            similar = bool(number and other_number) and SequenceMatcher(None, number, other_number).ratio() >= 0.88
            same_date = bool(data.get("invoice_date")) and data.get("invoice_date") == other.get("invoice_date")
            same_amount = bool(data.get("currency") and data.get("total")) and all(
                data.get(k) == other.get(k) for k in ("currency", "total"))
            if same_supplier and (same_number or (similar and same_date and same_amount)):
                result.append(doc["id"])
        return result

    def save_review(self, doc_id, data, reason, confirm=False, author="", duplicate_confirmed=False):
        issues = self.check(data)
        duplicates = self.possible_duplicates(data, doc_id)
        if duplicates:
            issues.append({"field": "invoice_number", "level": "warning", "reason": f"Возможный дубликат: {duplicates}",
                           "action": "Сравните документы перед подтверждением"})
        if confirm and any(i["level"] == "error" for i in issues):
            raise ValueError("Исправьте ошибки перед подтверждением")
        if confirm and duplicates and not duplicate_confirmed:
            raise ValueError("Проверьте возможный дубликат и подтвердите отдельную запись")
        status = "Подтверждён" if confirm else "Требует проверки"
        previous = self.document(doc_id)
        if previous is None:
            raise ValueError("Документ не найден")
        with self.db() as db:
            db.execute("UPDATE documents SET data=?,issues=?,status=?,archived=0 WHERE id=?",
                       (self.dumps(data), self.dumps(issues), status, doc_id))
            self._version(db, doc_id, "Подтверждение" if confirm else "Редактирование", data, issues, reason)
            old = previous["data"]
            for field in set(old) | set(data):
                if old.get(field) != data.get(field):
                    db.execute("INSERT INTO changes(document_id,field,old_value,new_value,reason,author) VALUES (?,?,?,?,?,?)",
                               (doc_id, field, self.dumps(old.get(field)), self.dumps(data.get(field)), reason, author))
        return issues

    def reprocess(self, doc_id):
        doc = self.document(doc_id)
        data, evidence, issues = self.analyze(self.home / "originals" / doc["original"])
        with self.db() as db:
            self._version(db, doc_id, "Повторное извлечение", data, issues, "Текущая запись сохранена")
        return data, issues

    def archive(self, doc_id):
        with self.db() as db:
            db.execute("UPDATE documents SET archived=1,status='Архивирован' WHERE id=?", (doc_id,))
            doc = db.execute("SELECT data,issues FROM documents WHERE id=?", (doc_id,)).fetchone()
            if doc:
                self._version(db, doc_id, "Архивирование", json.loads(doc[0]), json.loads(doc[1]), "Архивирование")

    def suppliers(self):
        with self.db() as db:
            rows = db.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
        return [{**dict(r), "details": json.loads(r["details"]), "rules": json.loads(r["rules"])} for r in rows]

    def save_supplier(self, name, details, rules, active=True, supplier_id=None):
        with self.db() as db:
            values = (name, self.dumps(details), self.dumps(rules), int(active))
            if supplier_id is None:
                db.execute("INSERT INTO suppliers(name,details,rules,active) VALUES (?,?,?,?)", values)
            else:
                db.execute("UPDATE suppliers SET name=?,details=?,rules=?,active=? WHERE id=?", (*values, supplier_id))

    def save_batch(self, results):
        with self.db() as db:
            return db.execute("INSERT INTO batches(results) VALUES (?)", (self.dumps(results),)).lastrowid

    def batches(self):
        with self.db() as db:
            rows = db.execute("SELECT * FROM batches ORDER BY id DESC").fetchall()
        return [{**dict(r), "results": json.loads(r["results"])} for r in rows]
