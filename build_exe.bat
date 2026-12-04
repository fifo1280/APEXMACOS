@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === APEX: balení do EXE (PyInstaller) ===
python -m pip install --upgrade pip pyinstaller -r requirements.txt || goto err
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
python -m PyInstaller --noconfirm --clean --windowed --name APEX ^
  --collect-all reportlab ^
  --collect-submodules pygame ^
  --hidden-import PIL.ImageDraw --hidden-import PIL.ImageFont ^
  --add-data "apexsim;apexsim" ^
  --add-data "tools;tools" ^
  --add-data "web;web" ^
  --add-data "assets;assets" ^
  --add-data "data;data" ^
  app.py || goto err
echo.
echo Hotovo: dist\APEX\APEX.exe  (celou složku dist\APEX lze zkopírovat / zazipovat)
pause
exit /b 0
:err
echo CHYBA pri balení.
pause
exit /b 1
