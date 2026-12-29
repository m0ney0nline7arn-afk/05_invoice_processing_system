from pathlib import Path

from streamlit.testing.v1 import AppTest

from workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]

def test_navigation_and_review(tmp_path, monkeypatch):
    monkeypatch.setenv("INVOICE_WORKSPACE", str(tmp_path))
    ws = Workspace(tmp_path)
    ws.upload("demo.pdf", (ROOT / "docs/demo/invoice-011.pdf").read_bytes())
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception
    for page in ["Загрузка документов", "Реестр счетов", "Проверка документов",
                 "Пакетная обработка", "Поставщики", "Правила извлечения",
                 "Отчёты", "Экспорт", "Настройки"]:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
