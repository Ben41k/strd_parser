@echo off
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --name strd_parser run_local.py
copy config.json dist\config.json
echo Готово! Файл для запуска: dist\strd_parser.exe (рядом должен лежать config.json)
pause
