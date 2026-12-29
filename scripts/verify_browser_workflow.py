"""Optional local browser smoke test. Requires Playwright and Chromium."""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

def main():
    with tempfile.TemporaryDirectory(prefix="invoice-browser-") as home:
        env = dict(os.environ, INVOICE_WORKSPACE=home)
        server = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless", "true",
             "--server.address", "127.0.0.1", "--server.port", "8502"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                if server.poll() is not None:
                    raise RuntimeError("Streamlit stopped before startup")
                try:
                    urllib.request.urlopen("http://127.0.0.1:8502/_stcore/health", timeout=1).close()
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                raise RuntimeError("Streamlit did not start")
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(accept_downloads=True)
                page.goto("http://127.0.0.1:8502")
                page.get_by_text("Загрузка документов", exact=True).first.click()
                page.locator('input[type="file"]').set_input_files(str(ROOT / "docs/demo/invoice-011.pdf"))
                page.get_by_role("button", name="Обработать выбранные файлы").click()
                page.get_by_text("Результат пакета", exact=True).wait_for(timeout=30000)
                page.get_by_text("Проверка документов", exact=True).first.click()
                page.get_by_role("heading", name="Проверка документов").wait_for(timeout=30000)
                page.get_by_role("button", name="Подтвердить", exact=True).click()
                page.get_by_text("Статус · Подтверждён", exact=True).wait_for(timeout=30000)
                page.get_by_text("Экспорт", exact=True).first.click()
                page.get_by_role("heading", name="Экспорт").wait_for(timeout=30000)
                with page.expect_download() as info:
                    page.get_by_role("button", name="Скачать", exact=True).click()
                assert info.value.suggested_filename == "invoices.xlsx"
                browser.close()
            print("Browser workflow passed: upload, review, confirmation, Excel.")
        finally:
            server.terminate()
            server.wait(timeout=15)

if __name__ == "__main__":
    main()
