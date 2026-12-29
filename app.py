"""Russian local invoice review interface. Run with streamlit run app.py."""
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import streamlit as st
import pymupdf

from workspace import Workspace, FIELDS, DEFAULT_HOME, extract_fields
from workspace_export import LABELS, ITEM_COLUMNS, ITEM_NAMES, csv_bytes, excel_bytes, json_bytes

st.set_page_config(page_title="Обработка счетов", page_icon="📄", layout="wide")
ws = Workspace()
PAGES = ["Главная панель", "Загрузка документов", "Реестр счетов", "Проверка документов",
         "Пакетная обработка", "Поставщики", "Правила извлечения", "Отчёты", "Экспорт", "Настройки"]

def go(page, doc_id=None):
    st.session_state["pending_page"] = page
    if doc_id is not None:
        st.session_state["selected_doc"] = doc_id
    st.rerun()

def frame(docs):
    return [{"ID": d["id"], "Номер": d["data"].get("invoice_number"),
             "Дата": d["data"].get("invoice_date"), "Поставщик": d["data"].get("supplier_name"),
             "Покупатель": d["data"].get("buyer_name"), "Валюта": d["data"].get("currency"),
             "Сумма": d["data"].get("total"), "Статус": d["status"],
             "Загружен": d["created"], "Замечания": len(d["issues"])} for d in docs]

def filters(docs, prefix):
    a, b, c, d = st.columns(4)
    with a:
        start = st.date_input("Загружено с", value=None, key=prefix+"start")
    with b:
        end = st.date_input("По", value=None, key=prefix+"end")
    with c:
        status = st.selectbox("Статус", ["Все"] + sorted({x["status"] for x in docs}), key=prefix+"status")
    with d:
        currency = st.selectbox("Валюта", ["Все"] + sorted({x["data"]["currency"] for x in docs if x["data"].get("currency")}), key=prefix+"currency")
    a, b = st.columns(2)
    with a:
        supplier = st.selectbox("Поставщик", ["Все"] + sorted({x["data"]["supplier_name"] for x in docs if x["data"].get("supplier_name")}), key=prefix+"supplier")
    with b:
        query = st.text_input("Поиск по номеру, поставщику или имени файла", key=prefix+"query").casefold().strip()
    return [x for x in docs if (not start or x["created"][:10] >= str(start))
            and (not end or x["created"][:10] <= str(end))
            and (status == "Все" or x["status"] == status)
            and (currency == "Все" or x["data"].get("currency") == currency)
            and (supplier == "Все" or x["data"].get("supplier_name") == supplier)
            and (not query or query in " ".join(str(v or "") for v in
                 (x["filename"], x["data"].get("invoice_number"), x["data"].get("supplier_name"))).casefold())]

def totals(docs):
    sums = defaultdict(Decimal)
    for doc in docs:
        d = doc["data"]
        if doc["status"] == "Подтверждён" and d.get("currency") and d.get("total") is not None:
            try:
                sums[d["currency"]] += Decimal(str(d["total"]).replace(",", ".").replace(" ", ""))
            except Exception:
                pass
    return {k: str(v) for k, v in sorted(sums.items())}

def stats(docs):
    status = Counter(d["status"] for d in docs)
    cols = st.columns(6)
    for col, label, val in zip(cols, ["Документов", "На проверке", "Подтверждено", "Ошибки", "Дубликаты", "Поставщики"],
                               [len(docs), status["Требует проверки"], status["Подтверждён"],
                                status["Ошибка"], sum(any("дубликат" in i.get("reason", "").lower() for i in d["issues"]) for d in docs),
                                len({d["data"].get("supplier_name") for d in docs if d["data"].get("supplier_name")})]):
        col.metric(label, val)
    st.write("**Суммы подтверждённых счетов по валютам**")
    sums = totals(docs)
    if sums:
        for col, (currency, value) in zip(st.columns(len(sums)), sums.items()):
            col.metric(currency, value)
    else:
        st.caption("Нет данных")

def charts(docs):
    if not docs:
        st.info("Документов пока нет.")
        return
    a, b = st.columns(2)
    with a:
        st.write("Загрузки по дням")
        st.bar_chart(dict(sorted(Counter(d["created"][:10] for d in docs).items())))
        st.write("Поставщики")
        st.bar_chart(Counter(d["data"].get("supplier_name") or "Не указан" for d in docs).most_common(10) and
                     dict(Counter(d["data"].get("supplier_name") or "Не указан" for d in docs).most_common(10)))
    with b:
        st.write("Статусы")
        st.bar_chart(dict(Counter(d["status"] for d in docs)))
        st.write("Причины замечаний")
        reasons = Counter(i.get("reason", "") for d in docs for i in d["issues"] if i.get("level") != "info")
        if reasons:
            st.bar_chart(dict(reasons.most_common(10)))
        else:
            st.caption("Замечаний нет.")

def upload_page(batch=False):
    st.title("Пакетная обработка" if batch else "Загрузка документов")
    files = st.file_uploader("Выберите PDF", type=["pdf"], accept_multiple_files=True,
                             key="batchfiles" if batch else "uploadfiles")
    allow = st.checkbox("Сохранять точные дубликаты отдельными записями", key="allow"+str(batch))
    if st.button("Обработать выбранные файлы", disabled=not files, key="process"+str(batch)):
        if len(files) > ws.setting("max_batch", 50):
            st.error("Превышено допустимое число файлов в пакете.")
            return
        result = []
        progress = st.progress(0)
        for i, f in enumerate(files):
            try:
                row = ws.upload(f.name, f.getvalue(), allow_duplicate=allow)
            except Exception as e:
                row = {"filename": f.name, "status": "Ошибка", "error": str(e)}
            result.append(row)
            progress.progress((i+1)/len(files))
        batch_id = ws.save_batch(result)
        st.session_state["last_batch"] = batch_id
    if "last_batch" in st.session_state:
        found = next((b for b in ws.batches() if b["id"] == st.session_state["last_batch"]), None)
        if found:
            st.subheader("Результат пакета")
            st.dataframe(found["results"], use_container_width=True)
            for r in found["results"]:
                if r.get("id") and st.button("Открыть " + r["filename"], key="open"+str(batch)+r["filename"]+str(r["id"])):
                    go("Проверка документов", r["id"])
    if batch:
        st.subheader("История пакетов")
        for b in ws.batches():
            with st.expander(f"Пакет {b['id']} · {b['created']}"):
                st.dataframe(b["results"])
                st.download_button("Отчёт JSON", json.dumps(b["results"], ensure_ascii=False, indent=2),
                                   file_name=f"batch-{b['id']}.json", key=f"batchdl{b['id']}")
                failed = [r for r in b["results"] if r.get("status") == "Ошибка" and r.get("id")]
                if failed and st.button("Повторить извлечение ошибок", key=f"retry{b['id']}"):
                    results = []
                    for row in failed:
                        try:
                            current = ws.document(row["id"])
                            if current["status"] != "Ошибка":
                                continue
                            data, _ = ws.reprocess(row["id"])
                            ws.save_review(row["id"], data, "Повторная обработка ошибки")
                            results.append({"id": row["id"], "filename": row["filename"], "status": "Требует проверки"})
                        except Exception as exc:
                            results.append({"id": row["id"], "filename": row["filename"], "status": "Ошибка", "error": str(exc)})
                    ws.save_batch(results)
                    st.rerun()

def review():
    st.title("Проверка документов")
    docs = ws.documents()
    if not docs:
        st.info("Сначала загрузите PDF.")
        if st.button("К загрузке"):
            go("Загрузка документов")
        return
    ids = [d["id"] for d in docs]
    selected = st.session_state.get("selected_doc")
    if selected not in ids:
        selected = next((d["id"] for d in docs if d["status"] == "Требует проверки"), ids[0])
    lookup = {d["id"]: d for d in docs}
    doc_id = st.selectbox("Документ", ids, index=ids.index(selected),
                          format_func=lambda i: f"{i} · {lookup[i]['filename']} · {lookup[i]['status']}")
    st.session_state["selected_doc"] = doc_id
    doc = lookup[doc_id]
    st.caption(f"Статус · {doc['status']}")
    left, right = st.columns([1, 1])
    with left:
        field = st.selectbox("Источник поля", [""] + list(doc["evidence"]),
                             format_func=lambda k: LABELS.get(k, "Выберите поле"), key=f"source{doc_id}")
        evidence = doc["evidence"].get(field, {})
        if evidence:
            st.caption(f"Страница {evidence.get('page') or '—'} · {evidence.get('fragment', '')}")
        page = st.number_input("Страница PDF", min_value=1, max_value=max(1, doc["pages"]),
                               value=evidence.get("page") or 1, key=f"page{doc_id}-{field}")
        content = (ws.home / "originals" / doc["original"]).read_bytes()
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            pdf_page = pdf[page - 1]
            if evidence.get("bbox") and evidence.get("page") == page:
                mark = pdf_page.add_rect_annot(pymupdf.Rect(evidence["bbox"]))
                mark.set_colors(stroke=(0.1, 0.65, 0.95))
                mark.update()
            pix = pdf_page.get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3), alpha=False)
            st.image(pix.tobytes("png"), use_container_width=True)
        st.download_button("Скачать оригинал", content, file_name=doc["filename"])
    with right:
        data = doc["data"]
        st.subheader("Поля счёта")
        for issue in doc["issues"]:
            if issue["level"] in ("error", "warning"):
                label = LABELS.get(issue["field"], issue["field"])
                (st.error if issue["level"] == "error" else st.warning)(f"{label} · {issue['reason']}")
        duplicates = ws.possible_duplicates(data, doc_id)
        for other in duplicates:
            if st.button(f"Открыть возможный дубликат {other}"):
                go("Проверка документов", other)
        revision = hash(json.dumps(data, sort_keys=True, ensure_ascii=False))
        with st.form(f"review{doc_id}-{revision}"):
            edited = {k: v for k, v in data.items() if k.startswith("_")}
            main = ("invoice_number", "invoice_date", "supplier_name", "currency", "subtotal", "tax", "total")
            form_cols = st.columns(2)
            for i, k in enumerate(main):
                with form_cols[i % 2]:
                    edited[k] = st.text_input(LABELS[k], value=str(data.get(k) or ""), key=f"{doc_id}-{revision}-{k}") or None
            suppliers_list = ws.suppliers()
            supplier_ids = [None] + [s["id"] for s in suppliers_list if s["active"]]
            current_supplier = data.get("_supplier_id")
            linked = st.selectbox("Связать с поставщиком", supplier_ids,
                index=supplier_ids.index(current_supplier) if current_supplier in supplier_ids else 0,
                format_func=lambda x: "Без связи" if x is None else next(s["name"] for s in suppliers_list if s["id"] == x),
                key=f"linked{doc_id}-{revision}")
            if linked is not None:
                edited["_supplier_id"] = linked
            else:
                edited.pop("_supplier_id", None)
            with st.expander("Реквизиты и комментарий"):
                for k in FIELDS:
                    if k not in main:
                        edited[k] = st.text_input(LABELS[k], value=str(data.get(k) or ""), key=f"{doc_id}-{revision}-{k}") or None
            st.subheader("Товарные позиции")
            rows = [{name: str(item.get(k) or "") for k, name in zip(ITEM_COLUMNS, ITEM_NAMES)}
                    for item in data.get("items", [])]
            import pandas as pd
            table = pd.DataFrame(rows, columns=ITEM_NAMES).astype("string")
            result = st.data_editor(table, num_rows="dynamic", use_container_width=True, key=f"items{doc_id}-{revision}")
            reason = st.text_input("Причина изменения / комментарий")
            author = st.text_input("Имя проверяющего", key="author")
            duplicate_ok = st.checkbox("Проверил совпадения и подтверждаю отдельную запись") if duplicates else False
            save = st.form_submit_button("Сохранить черновик")
            confirm = st.form_submit_button("Подтвердить")
            if save or confirm:
                edited["items"] = [{k: (None if pd.isna(row[name]) or row[name] == "" else str(row[name]))
                                   for k, name in zip(ITEM_COLUMNS, ITEM_NAMES)}
                                  for _, row in result.iterrows()]
                try:
                    ws.save_review(doc_id, edited, reason or ("Подтверждение" if confirm else "Ручное редактирование"),
                                   confirm, author, duplicate_ok)
                    st.session_state["selected_doc"] = doc_id
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        with st.expander("Все результаты проверок"):
            for issue in doc["issues"]:
                label = LABELS.get(issue["field"], issue["field"])
                st.write(f"{label} · {issue['reason']} · {issue.get('action', '')}")
            if not doc["issues"]:
                st.success("Замечаний нет.")
        if st.button("Повторить извлечение"):
            try:
                data_new, issues = ws.reprocess(doc_id)
                st.session_state[f"comparison{doc_id}"] = (data_new, issues)
            except Exception as e:
                st.error(str(e))
        if f"comparison{doc_id}" in st.session_state:
            new, issues = st.session_state[f"comparison{doc_id}"]
            with st.expander("Сравнение новой версии", expanded=True):
                st.json({"Текущая": doc["data"], "Новая": new, "Проверки": issues})
                if st.button("Применить новую версию"):
                    ws.save_review(doc_id, new, "Применена повторная обработка")
                    del st.session_state[f"comparison{doc_id}"]
                    st.rerun()
        with st.expander("История изменений"):
            changes = ws.changes(doc_id)
            if changes:
                st.dataframe(changes, use_container_width=True)
            for v in ws.history(doc_id):
                st.write(f"{v['created']} · {v['kind']} · {v['reason']}")
                st.json(v["data"])

def registry():
    st.title("Реестр счетов")
    docs = filters(ws.documents(), "reg")
    st.dataframe(frame(docs), use_container_width=True)
    if docs:
        doc_id = st.selectbox("Документ", [d["id"] for d in docs])
        a, b, c = st.columns(3)
        if a.button("Открыть карточку"):
            go("Проверка документов", doc_id)
        if b.button("На проверку"):
            d = ws.document(doc_id)
            ws.save_review(doc_id, d["data"], "Возвращено на проверку")
            st.rerun()
        if c.checkbox("Подтвердить архивирование") and st.button("Архивировать"):
            ws.archive(doc_id)
            st.rerun()

def suppliers(rules=False):
    st.title("Правила извлечения" if rules else "Поставщики")
    entries = ws.suppliers()
    chosen = st.selectbox("Профиль", [None] + [s["id"] for s in entries],
                          format_func=lambda v: "Новый профиль" if v is None else next(s["name"] for s in entries if s["id"] == v))
    entry = next((s for s in entries if s["id"] == chosen), {"name": "", "details": {}, "rules": {}, "active": True})
    with st.form("profile"+str(chosen)+str(rules)):
        name = st.text_input("Название", entry["name"])
        details = st.text_area("Реквизиты JSON", json.dumps(entry["details"], ensure_ascii=False, indent=2))
        rule_text = st.text_area("Правила JSON", json.dumps(entry["rules"], ensure_ascii=False, indent=2),
                                 help='Пример: {"aliases": {"invoice_number": ["Документ"]}}')
        active = st.checkbox("Активен", bool(entry["active"]))
        if st.form_submit_button("Сохранить профиль"):
            try:
                detail_obj, rule_obj = json.loads(details), json.loads(rule_text)
                if not name.strip() or not isinstance(detail_obj, dict) or not isinstance(rule_obj, dict):
                    raise ValueError("Укажите название и объекты JSON")
                ws.save_supplier(name.strip(), detail_obj, rule_obj, active, chosen)
                st.success("Профиль сохранён.")
            except (ValueError, TypeError) as e:
                st.error(str(e))
    if entries:
        st.dataframe([{"Название": s["name"], "Активен": bool(s["active"]), **s["details"]} for s in entries])
    if chosen is not None and not rules:
        related = [d for d in ws.documents() if d["data"].get("_supplier_id") == chosen
                   or d["data"].get("supplier_name") == entry["name"]]
        st.write("Суммы по валютам", totals(related) or "Нет подтверждённых счетов")
        st.dataframe(frame(related))
        tax_id = entry["details"].get("tax_id")
        matches = [s["name"] for s in entries if s["id"] != chosen and
                   (s["name"].casefold().strip() == entry["name"].casefold().strip()
                    or (tax_id and s["details"].get("tax_id") == tax_id))]
        if matches:
            st.warning("Возможные дубликаты поставщика · " + ", ".join(matches))
    if rules:
        docs = ws.documents()
        if docs:
            did = st.selectbox("PDF для проверки", [d["id"] for d in docs])
            if st.button("Сравнить правила"):
                d = ws.document(did)
                try:
                    before, _, _ = extract_fields(ws.home / "originals" / d["original"])
                    after, _, issues = extract_fields(ws.home / "originals" / d["original"], json.loads(rule_text))
                    st.json({"До": before, "После": after, "Замечания": issues})
                except Exception as e:
                    st.error(str(e))

def export_page():
    st.title("Экспорт")
    docs = ws.documents()
    mode = st.radio("Записи", ["Подтверждённые", "Все", "Отфильтрованные", "Выбранные", "Пакет"])
    if mode == "Подтверждённые":
        docs = [d for d in docs if d["status"] == "Подтверждён"]
    elif mode == "Отфильтрованные":
        docs = filters(docs, "export")
    elif mode == "Выбранные":
        ids = st.multiselect("ID", [d["id"] for d in docs])
        docs = [d for d in docs if d["id"] in ids]
    elif mode == "Пакет":
        batches = ws.batches()
        if not batches:
            st.info("Пакетов нет.")
            return
        bid = st.selectbox("Пакет", [b["id"] for b in batches])
        ids = {r.get("id") for b in batches if b["id"] == bid for r in b["results"]}
        docs = [d for d in docs if d["id"] in ids]
    st.caption(f"Записей: {len(docs)}")
    fmt = st.selectbox("Формат", ["Excel", "CSV", "JSON"], index=["Excel", "CSV", "JSON"].index(ws.setting("export_format", "Excel")))
    if fmt == "Excel":
        data, ext = excel_bytes(docs), "xlsx"
    elif fmt == "JSON":
        data, ext = json_bytes(docs), "json"
    else:
        items = st.radio("Таблица", ["Счета", "Позиции"]) == "Позиции"
        delimiter = st.selectbox("Разделитель", [";", ",", "\t"])
        data, ext = csv_bytes(docs, items, delimiter), "csv"
    st.download_button("Скачать", data, file_name=f"invoices.{ext}")

def settings():
    st.title("Настройки")
    with st.form("settings"):
        mb = st.number_input("Максимальный размер PDF, МБ", 1, 500, ws.setting("max_mb", 20))
        pages = st.number_input("Максимальное число страниц", 1, 2000, ws.setting("max_pages", 100))
        batch = st.number_input("Максимум файлов в пакете", 1, 500, ws.setting("max_batch", 50))
        tolerance = st.text_input("Допустимое расхождение", ws.setting("tolerance", "0.01"))
        required = st.multiselect("Обязательные поля", list(FIELDS),
                    default=ws.setting("required", ["invoice_number", "invoice_date", "supplier_name", "currency", "total"]),
                    format_func=lambda k: LABELS[k])
        formats = ["Excel", "CSV", "JSON"]
        fmt = st.selectbox("Формат экспорта", formats, index=formats.index(ws.setting("export_format", "Excel")))
        if st.form_submit_button("Сохранить настройки"):
            try:
                if not Decimal(tolerance).is_finite() or Decimal(tolerance) < 0:
                    raise ValueError
                for key, val in {"max_mb": mb, "max_pages": pages, "max_batch": batch, "tolerance": tolerance,
                                 "required": required, "export_format": fmt}.items():
                    ws.set_setting(key, val)
                st.success("Настройки сохранены.")
            except Exception:
                st.error("Укажите неотрицательное числовое расхождение.")
    st.caption(f"Хранилище: {ws.home}")
    st.info("OCR не подключён. Для сканов доступен ручной ввод в карточке.")

if "pending_page" in st.session_state:
    st.session_state["page"] = st.session_state.pop("pending_page")
page = st.sidebar.radio("Навигация", PAGES, key="page")
st.sidebar.caption("Локальная обработка счетов")
if page == "Главная панель":
    st.title("Панель счетов")
    docs = filters(ws.documents(), "dash")
    stats(docs)
    charts(docs)
    st.subheader("Последние документы")
    st.dataframe(frame(docs[:10]), use_container_width=True)
    if st.button("Проверить документы"):
        go("Проверка документов")
elif page == "Загрузка документов":
    upload_page()
elif page == "Пакетная обработка":
    upload_page(True)
elif page == "Реестр счетов":
    registry()
elif page == "Проверка документов":
    review()
elif page in ("Поставщики", "Правила извлечения"):
    suppliers(page == "Правила извлечения")
elif page == "Отчёты":
    st.title("Отчёты")
    docs = filters(ws.documents(), "reports")
    stats(docs)
    charts(docs)
    st.metric("Доля документов с ручной проверкой", f"{100*sum(d['status'] != 'Ошибка' for d in docs)/len(docs):.1f}%" if docs else "—")
    st.write("Частые позиции")
    st.dataframe(Counter(i.get("description") or "Без названия" for d in docs for i in d["data"].get("items", [])).most_common(20))
elif page == "Экспорт":
    export_page()
else:
    settings()
