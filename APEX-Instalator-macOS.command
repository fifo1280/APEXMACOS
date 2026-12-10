#!/bin/bash
# APEX simulátor – instalace/aktualizace pro macOS: stáhne program z GitHubu, nainstaluje Python a knihovny, vytvoří aplikaci.
REPO="fifo1280/APEXSIMULACE"
DEST="$HOME/APEX-Simulator"
PYV="3.12.7"
PYFW="/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
ZIP_URL="${APEX_ZIP_URL:-https://api.github.com/repos/$REPO/zipball}"
HERE="$(cd "$(dirname "$0")" && pwd)"
fail() { echo; echo "CHYBA: $1"; osascript -e "display dialog \"$1\" buttons {\"OK\"} with icon stop" >/dev/null 2>&1; read -n1 -p "Stiskněte klávesu…"; exit 1; }
echo "APEX simulátor – instalace (okno Terminálu nezavírejte, ukáže se hlášení o dokončení)"
dlg() { [ -n "$APEX_NOGUI" ] && return 0; osascript -e "$1" 2>/dev/null; }
note() { echo "$1"; [ -n "$APEX_NOGUI" ] || osascript -e "display notification \"$1\" with title \"APEX simulátor\"" >/dev/null 2>&1; }
if [ -z "$APEX_NOGUI" ]; then
  R=$(osascript -e 'button returned of (display dialog "Vítejte v instalaci APEX simulátoru.\n\nInstalátor stáhne program z GitHubu, nainstaluje Python a potřebné knihovny a vytvoří aplikaci „APEX simulátor“. Potřebuje internet, trvá asi 1–3 minuty." with title "APEX simulátor" buttons {"Zrušit","Instalovat"} default button "Instalovat" with icon note)' 2>/dev/null)
  [ "$R" = "Instalovat" ] || exit 0
fi

# přístupový token (soukromý repozitář): token.txt vedle instalátoru, proměnná APEX_TOKEN, nebo dotaz
TOKEN="${APEX_TOKEN:-}"
[ -z "$TOKEN" ] && [ -f "$HERE/token.txt" ] && TOKEN="$(tr -d ' \r\n' < "$HERE/token.txt")"
[ -z "$TOKEN" ] && [ -f "$HOME/.apex-token" ] && TOKEN="$(tr -d ' \r\n' < "$HOME/.apex-token")"
if [ -z "$TOKEN" ] && [ -z "$APEX_NOGUI" ]; then
  TOKEN=$(osascript -e 'text returned of (display dialog "Vložte přístupový token, který jste dostali od autora:" default answer "" with hidden answer with title "APEX simulátor" buttons {"Zrušit","Pokračovat"} default button "Pokračovat")' 2>/dev/null)
fi
[ -z "$TOKEN" ] && [ -n "$APEX_NOGUI" ] && read -r -s -p "Token: " TOKEN
[ -n "$TOKEN" ] || fail "Chybí přístupový token."

# 1) Python (oficiální univerzální instalátor z python.org)
if [ ! -x "$PYFW" ]; then
  note "Krok 1/4: instaluji Python (zeptá se na heslo Macu)"; echo "[1/4] Stahuji a instaluji Python $PYV – chvíli to potrvá…"
  PKG="/tmp/python-$PYV.pkg"
  curl -fL --progress-bar -o "$PKG" "https://www.python.org/ftp/python/$PYV/python-$PYV-macos11.pkg" || fail "Python se nepodařilo stáhnout (bez internetu?)."
  osascript -e "do shell script \"/usr/sbin/installer -pkg $PKG -target /\" with administrator privileges" || fail "Instalace Pythonu byla zrušena nebo selhala."
  rm -f "$PKG"
  [ -x "$PYFW" ] || fail "Python se nepodařilo nainstalovat."
else
  echo "[1/4] Python už je nainstalován."
fi

# 2) program z GitHubu
note "Krok 2/4: stahuji program z GitHubu"
TMP="$(mktemp -d)"
curl -fL --silent --show-error -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" -o "$TMP/apex.zip" "$ZIP_URL" \
  || fail "Stažení z GitHubu selhalo – zkontrolujte internet a platnost tokenu."
unzip -q "$TMP/apex.zip" -d "$TMP/x" || fail "Stažený soubor nelze rozbalit (špatný token?)."
APP_PY="$(find "$TMP/x" -maxdepth 3 -name app.py | head -1)"
[ -n "$APP_PY" ] || fail "V repozitáři nebyl nalezen app.py."
mkdir -p "$DEST"
cp -R "$(dirname "$APP_PY")/." "$DEST/" || fail "Kopírování selhalo."
rm -rf "$TMP" "$DEST/.git"
xattr -cr "$DEST" 2>/dev/null

# 3) knihovny
note "Krok 3/4: instaluji knihovny"
[ -x "$DEST/.venv/bin/python" ] || "$PYFW" -m venv "$DEST/.venv" || fail "Vytvoření prostředí selhalo."
"$DEST/.venv/bin/pip" install --quiet --upgrade pip
"$DEST/.venv/bin/pip" install --quiet pygame numpy Pillow reportlab segno certifi || fail "Instalace knihoven selhala (zkontrolujte připojení k internetu)."

# 4) aplikace
note "Krok 4/4: vytvářím aplikaci"
APP="$HOME/Applications/APEX simulátor.app"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>APEX simulátor</string>
<key>CFBundleExecutable</key><string>APEX</string>
<key>CFBundleIdentifier</key><string>cz.fifo1280.apexsim.launcher</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PL
cat > "$APP/Contents/MacOS/APEX" <<LA
#!/bin/bash
cd "$DEST"
exec "$DEST/.venv/bin/python" app.py
LA
chmod +x "$APP/Contents/MacOS/APEX"
xattr -cr "$APP" 2>/dev/null
codesign --force --deep --sign - "$APP" >/dev/null 2>&1
ln -sf "$APP" "$HOME/Desktop/APEX simulátor.app" 2>/dev/null
echo "Hotovo."
if [ -n "$APEX_NOGUI" ]; then open "$APP"; exit 0; fi
R=$(osascript -e 'button returned of (display dialog "Instalace je hotová ✓\n\nAplikaci „APEX simulátor“ najdete ve složce Aplikace (~/Applications) a na ploše.\nAktualizace: spusťte instalátor znovu." with title "APEX simulátor" buttons {"Zavřít","Spustit APEX"} default button "Spustit APEX" with icon note)' 2>/dev/null)
[ "$R" = "Spustit APEX" ] && open "$APP"
