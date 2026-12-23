import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import requests

from parser import Product, export_to_excel, load_config, scrape_all


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            url TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            article TEXT,
            category TEXT,
            price REAL,
            unit TEXT,
            in_stock TEXT
        )
        """
    )
    conn.commit()


def load_previous_state(conn: sqlite3.Connection) -> Dict[str, dict]:
    cur = conn.execute(
        "SELECT url, name, article, category, price, unit, in_stock FROM products"
    )
    rows = cur.fetchall()
    return {
        row[0]: {
            "url": row[0],
            "name": row[1],
            "article": row[2],
            "category": row[3],
            "price": row[4],
            "unit": row[5],
            "in_stock": row[6],
        }
        for row in rows
    }


def save_current_state(conn: sqlite3.Connection, products: List[Product]) -> None:
    conn.execute("DELETE FROM products")
    conn.executemany(
        """
        INSERT INTO products (url, name, article, category, price, unit, in_stock)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (p.url, p.name, p.article, p.category, p.price, p.unit, p.in_stock)
            for p in products
        ],
    )
    conn.commit()


def diff_products(
    prev: Dict[str, dict], current: List[Product]
) -> Tuple[List[str], List[str], List[str], List[str]]:
    new_items: List[str] = []
    price_changes: List[str] = []
    stock_changes: List[str] = []
    removed_items: List[str] = []

    curr_map = {p.url: p for p in current}

    for p in current:
        old = prev.get(p.url)
        if not old:
            price_str = f"{p.price} {p.unit}".strip() if p.price is not None else "—"
            new_items.append(f"• {p.name} ({p.category}) — {price_str}\n  {p.url}")
            continue

        if old["price"] != p.price:
            old_p = f"{old['price']}" if old["price"] is not None else "—"
            new_p = f"{p.price}" if p.price is not None else "—"
            price_changes.append(
                f"• {p.name}\n  Цена: {old_p} → {new_p} {p.unit}\n  {p.url}"
            )

        if old["in_stock"] != p.in_stock:
            stock_changes.append(
                f"• {p.name}\n  Наличие: {old['in_stock']} → {p.in_stock}\n  {p.url}"
            )

    for url, old in prev.items():
        if url not in curr_map:
            removed_items.append(f"• {old['name']} ({old['category']})\n  {url}")

    return new_items, price_changes, stock_changes, removed_items


def send_telegram_messages(token: str, chat_id: str, text: str) -> None:
    if not token or "PASTE_YOUR" in token or not chat_id or "PASTE_YOUR" in chat_id:
        print("[TG] Токен или chat_id не настроены, уведомление пропущено.")
        return

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    max_len = 3800
    chunks = [text[i : i + max_len] for i in range(0, len(text), max_len)]
    for chunk in chunks:
        resp = requests.post(
            api_url,
            json={
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
        if not resp.ok:
            print(f"[TG ERR] {resp.status_code}: {resp.text}")


def format_report(
    new_items: List[str],
    price_changes: List[str],
    stock_changes: List[str],
    removed_items: List[str],
) -> str:
    sections = []
    if price_changes:
        sections.append("💰 Изменение цены:\n" + "\n".join(price_changes))
    if stock_changes:
        sections.append("📦 Изменение наличия:\n" + "\n".join(stock_changes))
    if new_items:
        sections.append("🆕 Новые товары:\n" + "\n".join(new_items))
    if removed_items:
        sections.append("❌ Пропали с сайта:\n" + "\n".join(removed_items))
    return "\n\n".join(sections)


def main() -> int:
    base_dir = Path(__file__).resolve().parent
    config = load_config(base_dir / "config.json")

    products = scrape_all(config)
    if not products:
        print("[WARN] Не удалось собрать товары, база не обновлена.")
        return 1

    excel_path = base_dir / config.get("excel_output", "strd_prices.xlsx")
    export_to_excel(products, excel_path)

    db_path = base_dir / config.get("state_db", "strd_state.db")
    conn = sqlite3.connect(db_path)
    init_db(conn)
    prev = load_previous_state(conn)

    if not prev:
        save_current_state(conn, products)
        print("[INIT] Первый запуск: снимок сохранён, уведомления не отправляются.")
        conn.close()
        return 0

    new_items, price_changes, stock_changes, removed_items = diff_products(prev, products)
    report = format_report(new_items, price_changes, stock_changes, removed_items)

    if report:
        send_telegram_messages(
            config.get("telegram_bot_token", ""),
            str(config.get("telegram_chat_id", "")),
            f"🔔 Обновление по strd.ru:\n\n{report}",
        )
        print("[TG] Отчёт об изменениях отправлен.")
    else:
        print("[OK] Изменений нет.")

    save_current_state(conn, products)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
