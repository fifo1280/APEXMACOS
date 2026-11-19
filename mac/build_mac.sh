#!/bin/bash
# Sestaví samostatnou aplikaci APEX.app (+ APEX-macOS.dmg). Spustit na Macu:  bash mac/build_mac.sh
set -e
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
$PY -m venv .buildenv
source .buildenv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt reportlab pyinstaller
rm -rf build dist APEX.spec
pyinstaller --noconfirm --windowed --exclude-module pkg_resources --name APEX --osx-bundle-identifier cz.fifo1280.apexsim \
  --add-data "assets:assets" --add-data "data:data" --add-data "web:web" \
  --hidden-import tools.make_pdf --hidden-import reportlab.graphics.barcode.code128 \
  --collect-submodules apexsim --collect-submodules tools \
  app.py
# bez podpisu: odstranit karanténu, aby šla aplikace otevřít dvojklikem
xattr -cr dist/APEX.app 2>/dev/null || true
codesign --force --deep --sign - dist/APEX.app 2>/dev/null || true
rm -rf dist/dmg && mkdir -p dist/dmg && cp -R dist/APEX.app dist/dmg/ && ln -s /Applications dist/dmg/Applications
hdiutil create -volname "APEX simulátor" -srcfolder dist/dmg -ov -format UDZO dist/APEX-macOS.dmg
echo "Hotovo: dist/APEX.app a dist/APEX-macOS.dmg"
