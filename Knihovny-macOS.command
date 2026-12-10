#!/bin/bash
cd "$(dirname "$0")"
echo "Instaluji knihovny pro APEX..."
python3 -m pip install --upgrade pip
python3 -m pip install pygame numpy Pillow reportlab segno certifi || { echo "CHYBA: instalace selhala"; read -n1 -p "Enter…"; exit 1; }
echo "Hotovo. Spust: python3 app.py"
read -n1 -p "Enter…"
