"""Create an independent demonstration workspace from the bundled PDFs."""
import argparse
import json
from pathlib import Path

from generate_demo_data import SUPPLIERS
from workspace import Workspace

ROOT = Path(__file__).resolve().parent

def seed(home, folder=ROOT / "docs" / "demo"):
    if (home / "workspace.sqlite3").exists():
        raise FileExistsError("База уже существует. Укажите новый каталог.")
    ws = Workspace(home)
    for name in SUPPLIERS:
        ws.save_supplier(name, {}, {"aliases": {"invoice_number": ["Номер документа"]}})
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    results = []
    for entry in manifest:
        path = folder / entry["pdf"]
        result = ws.upload(path.name, path.read_bytes())
        results.append(result)
        if not entry["duplicate"] and not entry["intentional_error"]:
            doc = ws.document(result["id"])
            ws.save_review(doc["id"], doc["data"], "Демонстрационное подтверждение", True, "Демо")
    ws.save_batch(results)
    return len(results)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", type=Path, default=ROOT / "data" / "demo_workspace")
    args = parser.parse_args()
    try:
        print(f"Обработано файлов: {seed(args.home)}. Хранилище: {args.home}")
    except FileExistsError as exc:
        parser.error(str(exc))
