@echo off
chcp 65001 >nul
echo Instaluji knihovny pro APEX...
python -m pip install --upgrade pip
python -m pip install pygame numpy Pillow reportlab segno certifi
if errorlevel 1 (echo CHYBA: instalace selhala. Je nainstalovaný Python 3 a funguje internet? & pause & exit /b 1)
echo Hotovo. Spust: python app.py
pause
