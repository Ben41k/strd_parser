import sys
from pathlib import Path

from parser import export_to_excel, load_config, scrape_all


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def main() -> int:
    app_dir = get_app_dir()
    config_path = app_dir / "config.json"
    if not config_path.exists():
        print(f"[ERR] Не найден файл {config_path}")
        input("Нажмите Enter для выхода...")
        return 1

    config = load_config(config_path)
    print("Запуск парсера strd.ru...")
    products = scrape_all(config)
    if not products:
        print("[WARN] Товары не найдены.")
        input("Нажмите Enter для выхода...")
        return 1

    excel_path = app_dir / config.get("excel_output", "strd_prices.xlsx")
    export_to_excel(products, excel_path)
    print(f"Готово! Таблица обновлена: {excel_path.name}")
    input("Нажмите Enter для выхода...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
