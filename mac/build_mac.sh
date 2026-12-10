#!/bin/bash
# Sestaví samostatnou aplikaci APEX.app (+ APEX-macOS.zip, APEX-macOS.dmg) pro macOS 12+.  Spustit na Macu:  bash mac/build_mac.sh
set -e
cd "$(dirname "$0")/.."
export MACOSX_DEPLOYMENT_TARGET=12.0
PY=${PYTHON:-python3}
$PY -m venv .buildenv
source .buildenv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet "numpy<2" Pillow "pygame>=2.5" reportlab segno pyinstaller
rm -rf build dist APEX.spec
pyinstaller --noconfirm --clean --windowed --exclude-module pkg_resources --exclude-module tkinter --exclude-module matplotlib --exclude-module scipy --exclude-module pandas --exclude-module IPython --exclude-module pytest --exclude-module setuptools --exclude-module wheel --name APEX --osx-bundle-identifier cz.fifo1280.apexsim \
  --add-data "assets:assets" --add-data "data:data" --add-data "web:web" \
  --collect-all reportlab \
  --hidden-import tools.make_pdf \
  --collect-submodules apexsim --collect-submodules tools \
  app.py
echo "--- velikost (co zabírá místo) ---"
du -sh dist/APEX.app
du -sh dist/APEX.app/Contents/Resources/* dist/APEX.app/Contents/Frameworks/* 2>/dev/null | sort -h | tail -15
# bez podpisu: odstranit karanténu a podepsat ad-hoc, aby šla aplikace otevřít
xattr -cr dist/APEX.app 2>/dev/null || true
codesign --force --deep --sign - dist/APEX.app
codesign --verify --deep dist/APEX.app && echo "podpis OK"
ditto -c -k --sequesterRsrc --keepParent dist/APEX.app dist/APEX-macOS.zip
rm -rf dist/dmg && mkdir -p dist/dmg && cp -R dist/APEX.app dist/dmg/ && ln -s /Applications dist/dmg/Applications
hdiutil create -volname "APEX simulátor" -srcfolder dist/dmg -ov -format UDZO dist/APEX-macOS.dmg
echo "Hotovo: dist/APEX.app, dist/APEX-macOS.zip, dist/APEX-macOS.dmg"
