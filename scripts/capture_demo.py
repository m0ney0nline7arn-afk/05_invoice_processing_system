"""Capture real local Streamlit screens with Playwright.

Start the app with the demo workspace before running this script.
"""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8501")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "docs/screenshots")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    screens = [
        ("Главная панель", "Панель счетов", "01-dashboard.png"),
        ("Загрузка документов", "Загрузка документов", "02-upload.png"),
        ("Проверка документов", "Проверка документов", "03-review.png"),
        ("Пакетная обработка", "Пакетная обработка", "04-batch.png"),
        ("Правила извлечения", "Правила извлечения", "05-rules.png"),
        ("Экспорт", "Экспорт", "06-export.png"),
    ]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.goto(args.url, wait_until="domcontentloaded")
        page.get_by_role("heading", name="Панель счетов").wait_for(timeout=60000)
        for nav, heading, filename in screens:
            if nav != "Главная панель":
                page.get_by_text(nav, exact=True).first.click()
            page.get_by_role("heading", name=heading, exact=True).wait_for(timeout=60000)
            if nav == "Главная панель":
                page.locator("canvas").first.wait_for(timeout=30000)
            if nav == "Проверка документов":
                page.locator('img').first.wait_for(timeout=30000)
            page.wait_for_timeout(3500)
            page.screenshot(path=str(args.output / filename))
        browser.close()

if __name__ == "__main__":
    main()
