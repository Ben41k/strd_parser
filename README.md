# Парсер и мониторинг цен `strd.ru`

Инструмент для сбора цен и наличия товаров с сайта `https://www.strd.ru/` (штукатурка, декоративная штукатурка, гипсокартон, утеплители и др.) с выгрузкой в Excel и автоматическим мониторингом изменений через Telegram.

---

## Содержимое репозитория

- `config.json` — настройки: токен Telegram-бота, `chat_id`, список категорий и имена выходных файлов.
- `parser.py` — парсер каталога и экспорт в Excel (`strd_prices.xlsx`).
- `run_local.py` — локальный запуск для Windows (создаёт/обновляет `strd_prices.xlsx` рядом с собой).
- `build_windows.bat` — сборка автономного `.exe` для Windows (без установки Python у конечного пользователя).
- `monitor.py` — серверный скрипт: парсит сайт, сравнивает с базой `strd_state.db` и присылает сводку изменений в Telegram без спама и повторов.
- `requirements.txt` — список зависимостей Python.

---

## 1. Настройка `config.json`

Откройте `config.json` и вставьте свои данные для Telegram:

```json
{
  "telegram_bot_token": "ВАШ_ТОКЕН_ОТ_BOTFATHER",
  "telegram_chat_id": "ВАШ_CHAT_ID",
  "excel_output": "strd_prices.xlsx",
  "state_db": "strd_state.db",
  "request_delay_sec": 0.5,
  "categories": [ ... ]
}
```

- Токен бота создаётся через `@BotFather`.
- Свой `chat_id` можно узнать через `@userinfobot`.

---

## 2. Локальный запуск на Windows (двойным кликом)

Чтобы запускать парсер на компьютере без установленного Python:

1. Скачайте репозиторий и на машине с Python (Windows) запустите `build_windows.bat`.
2. В папке `dist/` появятся два файла: `strd_parser.exe` и `config.json`.
3. Передайте эти два файла пользователю в одну папку.
4. При двойном клике по `strd_parser.exe` таблица `strd_prices.xlsx` автоматически обновится рядом с программой.

---

## 3. Автоматический мониторинг на сервере (Linux VPS)

1. Клонируйте репозиторий и установите зависимости:
   ```bash
   git clone https://github.com/Ben41k/strd_parser.git
   cd strd_parser
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Заполните `telegram_bot_token` и `telegram_chat_id` в `config.json`.
3. Сделайте первый запуск (создастся база `strd_state.db`, уведомления при первом запуске не отправляются):
   ```bash
   .venv/bin/python monitor.py
   ```
4. Добавьте ежедневный запуск (например, в 09:00) в `crontab -e`:
   ```cron
   0 9 * * * cd /path/to/strd_parser && .venv/bin/python monitor.py >> parser.log 2>&1
   ```
