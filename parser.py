import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
from urllib.parse import urljoin

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
import requests
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}


@dataclass
class Product:
    name: str
    article: str
    category: str
    price: Optional[float]
    unit: str
    in_stock: str
    url: str


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_price_and_unit(card: BeautifulSoup) -> tuple[Optional[float], str]:
    price_block = card.select_one(".price2")
    if not price_block:
        return None, ""
    raw = clean_text(price_block.get_text(" ", strip=True))
    # Example: "Цена: 352 ₽/лист" or "Цена: 1 250.50 ₽/уп"
    m = re.search(r"([\d\s]+(?:[.,]\d+)?)\s*(₽\s*/\s*\S+|₽)?", raw)
    if not m:
        return None, ""
    num_str = m.group(1).replace(" ", "").replace(",", ".")
    try:
        price = float(num_str)
        if price.is_integer():
            price = int(price)
    except ValueError:
        price = None
    unit = clean_text(m.group(2) or "")
    return price, unit


def parse_availability(card: BeautifulSoup) -> str:
    text = clean_text(card.get_text(" ", strip=True)).lower()
    if "нет в наличии" in text or "под заказ" in text:
        return "Нет в наличии"
    if card.select_one(".price2") and ("в наличии" in text or "купить" in text or "корзин" in text):
        return "В наличии"
    return "В наличии" if card.select_one(".price2") else "Нет в наличии"


def parse_card(card: BeautifulSoup, category_name: str, base_url: str) -> Optional[Product]:
    link_el = card.select_one("a[href]")
    if not link_el:
        return None
    href = urljoin(base_url, link_el["href"])

    img = card.select_one("img[alt], img[title]")
    name = ""
    if img:
        name = clean_text(img.get("title") or img.get("alt") or "")
    if not name:
        title_el = card.select_one(".catalog-item-title, .name, a[title]")
        if title_el:
            name = clean_text(title_el.get("title") or title_el.get_text())
    if not name:
        return None

    article = ""
    code_el = card.select_one(".cat-prop-black b")
    if code_el:
        article = clean_text(code_el.get_text()).replace(" ", "")

    price, unit = parse_price_and_unit(card)
    in_stock = parse_availability(card)

    return Product(
        name=name,
        article=article,
        category=category_name,
        price=price,
        unit=unit,
        in_stock=in_stock,
        url=href,
    )


def get_next_page_url(soup: BeautifulSoup, current_url: str) -> Optional[str]:
    next_link = soup.select_one("a.next, .pagination a[rel='next'], .bx-pagination-container li.bx-pag-next a")
    if next_link and next_link.get("href"):
        return urljoin(current_url, next_link["href"])
    return None


def scrape_category(
    session: requests.Session,
    category_name: str,
    start_url: str,
    delay_sec: float = 0.5,
    max_pages: int = 50,
) -> List[Product]:
    products: List[Product] = []
    seen_urls = set()
    url: Optional[str] = start_url
    page = 0

    while url and page < max_pages:
        page += 1
        resp = session.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        cards = soup.select("div.catalog-item")
        if not cards:
            break

        for card in cards:
            product = parse_card(card, category_name, url)
            if product and product.url not in seen_urls:
                seen_urls.add(product.url)
                products.append(product)

        next_url = get_next_page_url(soup, url)
        if not next_url or next_url == url:
            break
        url = next_url
        time.sleep(delay_sec)

    return products


def scrape_all(config: dict) -> List[Product]:
    session = requests.Session()
    delay = float(config.get("request_delay_sec", 0.5))
    all_products: List[Product] = []
    for cat in config.get("categories", []):
        name = cat["name"]
        url = cat["url"]
        try:
            items = scrape_category(session, name, url, delay_sec=delay)
            print(f"[OK] {name}: {len(items)} товаров")
            all_products.extend(items)
        except Exception as exc:
            print(f"[ERR] {name} ({url}): {exc}")
    return all_products


def export_to_excel(products: List[Product], output_path: Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Цены strd.ru"

    headers = [
        "Название",
        "Артикул",
        "Категория",
        "Цена",
        "За что цена",
        "Наличие",
        "Ссылка",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for p in products:
        ws.append([p.name, p.article, p.category, p.price, p.unit, p.in_stock, p.url])

    ws.freeze_panes = "A2"
    widths = [55, 14, 24, 12, 14, 16, 60]
    for idx, w in enumerate(widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = w

    wb.save(output_path)
    print(f"[SAVED] Excel: {output_path} ({len(products)} строк)")


def load_config(config_path: Path) -> dict:
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)
