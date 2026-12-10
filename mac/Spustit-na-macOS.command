#!/bin/bash
# Dvojklik v Finderu: připraví prostředí (jen poprvé) a spustí simulátor.
cd "$(dirname "$0")/.."
if ! command -v python3 >/dev/null 2>&1; then
  osascript -e 'display dialog "Chybí Python 3. Nainstalujte jej z python.org (nebo: xcode-select --install) a spusťte znovu." buttons {"OK"}'
  exit 1
fi
if [ ! -d .venv ]; then
  echo "První spuštění – instaluji závislosti…"
  python3 -m venv .venv
  .venv/bin/pip install --quiet --upgrade pip
  .venv/bin/pip install --quiet -r requirements.txt reportlab segno
fi
.venv/bin/python app.py "$@"
