@echo off
set "BATDIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "$s=[IO.File]::ReadAllText('%~f0',[Text.Encoding]::UTF8); $m=[string][char]10+'#PS'+'BEGIN'; $i=$s.LastIndexOf($m,[StringComparison]::Ordinal); Invoke-Expression $s.Substring($i+1)"
exit /b
#PSBEGIN
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
$ErrorActionPreference = 'Stop'
$Repo = 'fifo1280/APEXSIMULACE'
$Dest = Join-Path $env:LOCALAPPDATA 'APEX-Simulator'
$PyVer = '3.12.7'
$Tmp = Join-Path $env:TEMP 'apex-install'
$tokFile = Join-Path $env:BATDIR 'token.txt'
$script:token = ''
if (Test-Path $tokFile) { $script:token = (Get-Content $tokFile -Raw).Trim() }

function C($hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }
function P($x, $y) { New-Object System.Drawing.Point($x, $y) }
function Sz($w, $h) { New-Object System.Drawing.Size($w, $h) }
function Fnt($size, $bold) { if ($bold) { New-Object System.Drawing.Font('Segoe UI', $size, [System.Drawing.FontStyle]::Bold) } else { New-Object System.Drawing.Font('Segoe UI', $size) } }
function Round($c, $r) {
  $w = $c.Width; $h = $c.Height; $d = $r * 2
  $p = New-Object System.Drawing.Drawing2D.GraphicsPath
  $p.AddArc(0, 0, $d, $d, 180, 90); $p.AddArc($w - $d, 0, $d, $d, 270, 90)
  $p.AddArc($w - $d, $h - $d, $d, $d, 0, 90); $p.AddArc(0, $h - $d, $d, $d, 90, 90)
  $p.CloseFigure(); $c.Region = New-Object System.Drawing.Region($p)
}
function Lbl($text, $x, $y, $w, $h, $size, $color, $bold) {
  $l = New-Object System.Windows.Forms.Label
  $l.Text = $text; $l.Location = P $x $y; $l.Size = Sz $w $h; $l.ForeColor = C $color; $l.Font = Fnt $size $bold
  $l.BackColor = [System.Drawing.Color]::Transparent
  return $l
}

$BG = '#202225'; $ORANGE = '#FF9900'; $TXT = '#e8e8e8'; $MUT = '#9aa0a6'; $FIELD = '#34373b'
$f = New-Object System.Windows.Forms.Form
$f.Text = 'APEX simulátor – instalace'
$f.ClientSize = Sz 600 480
$f.StartPosition = 'CenterScreen'
$f.FormBorderStyle = 'FixedDialog'
$f.MaximizeBox = $false
$f.BackColor = C $BG
$f.Font = Fnt 10 $false

$head = New-Object System.Windows.Forms.Panel
$head.Location = P 0 0; $head.Size = Sz 600 108; $head.BackColor = C '#17181a'
$f.Controls.Add($head)
$logo = New-Object System.Windows.Forms.Panel
$logo.Location = P 32 28; $logo.Size = Sz 52 52; $logo.BackColor = C $ORANGE
$head.Controls.Add($logo); Round $logo 12
$lg = Lbl 'A' 0 0 52 52 24 '#17181a' $true
$lg.TextAlign = 'MiddleCenter'; $logo.Controls.Add($lg)
$head.Controls.Add((Lbl 'APEX simulátor' 100 22 480 40 22 '#ffffff' $true))
$head.Controls.Add((Lbl 'Palubní počítač DPMLJ · instalace a aktualizace' 102 64 480 24 10 $MUT $false))
$line = New-Object System.Windows.Forms.Panel
$line.Location = P 0 108; $line.Size = Sz 600 3; $line.BackColor = C $ORANGE
$f.Controls.Add($line)

$f.Controls.Add((Lbl 'Instalátor stáhne program z GitHubu, nainstaluje Python a potřebné knihovny a vytvoří ikonu na ploše. Potřebuje internet, trvá 1–3 minuty.' 32 128 536 48 10 $MUT $false))

# token
$tl = Lbl 'Přístupový token (dostanete od autora)' 32 186 536 22 9.5 $TXT $true
$tbWrap = New-Object System.Windows.Forms.Panel
$tbWrap.Location = P 32 212; $tbWrap.Size = Sz 536 38; $tbWrap.BackColor = C $FIELD
$tb = New-Object System.Windows.Forms.TextBox
$tb.BorderStyle = 'None'; $tb.Location = P 12 9; $tb.Size = Sz 512 22; $tb.BackColor = C $FIELD; $tb.ForeColor = C $TXT
$tb.Font = Fnt 11 $false; $tb.UseSystemPasswordChar = $true
$tbWrap.Controls.Add($tb)
if ($script:token -eq '') {
  $f.Controls.Add($tl); $f.Controls.Add($tbWrap); Round $tbWrap 8
} else {
  $f.Controls.Add((Lbl '✓  Přístupový token nalezen (token.txt)' 32 190 536 24 10 '#57c27d' $false))
}

# kroky
$names = @('Python', 'Stažení programu z GitHubu', 'Knihovny (pygame, numpy, Pillow…)', 'Ikona na ploše')
$script:ico = @(); $script:nm = @()
for ($i = 0; $i -lt 4; $i++) {
  $y = 268 + $i * 28
  $ic = Lbl '○' 32 $y 28 26 12 $MUT $false
  $nl = Lbl $names[$i] 62 ($y + 2) 500 24 10.5 $MUT $false
  $f.Controls.Add($ic); $f.Controls.Add($nl)
  $script:ico += $ic; $script:nm += $nl
}
function Steps($active) {
  for ($i = 0; $i -lt 4; $i++) {
    if ($i -lt $active) { $script:ico[$i].Text = '✓'; $script:ico[$i].ForeColor = C '#57c27d'; $script:nm[$i].ForeColor = C $TXT }
    elseif ($i -eq $active) { $script:ico[$i].Text = '●'; $script:ico[$i].ForeColor = C $ORANGE; $script:nm[$i].ForeColor = C '#ffffff' }
    else { $script:ico[$i].Text = '○'; $script:ico[$i].ForeColor = C $MUT; $script:nm[$i].ForeColor = C $MUT }
  }
}

# ukazatel postupu
$track = New-Object System.Windows.Forms.Panel
$track.Location = P 32 392; $track.Size = Sz 536 8; $track.BackColor = C $FIELD
$f.Controls.Add($track); Round $track 4
$fill = New-Object System.Windows.Forms.Panel
$fill.Location = P 0 0; $fill.Size = Sz 8 8; $fill.BackColor = C $ORANGE
$track.Controls.Add($fill)
$st = Lbl 'Připraveno k instalaci.' 32 420 380 40 9.5 $MUT $false
$f.Controls.Add($st)

$btn = New-Object System.Windows.Forms.Button
$btn.Text = 'Instalovat'; $btn.Size = Sz 150 42; $btn.Location = P 418 418
$btn.BackColor = C $ORANGE; $btn.ForeColor = C '#17181a'; $btn.FlatStyle = 'Flat'
$btn.FlatAppearance.BorderSize = 0; $btn.FlatAppearance.MouseOverBackColor = C '#ffb52e'
$btn.Font = Fnt 11 $true; $btn.Cursor = 'Hand'
$f.Controls.Add($btn); Round $btn 10
$f.AcceptButton = $btn

function Step($pct, $text, $active) {
  $w = [int](536 * $pct / 100); if ($w -lt 8) { $w = 8 }
  $fill.Width = $w; $fill.Region = $null
  if ($w -gt 12) { Round $fill 4 }
  $st.ForeColor = C $MUT; $st.Text = $text
  if ($active -ge 0) { Steps $active }
  [System.Windows.Forms.Application]::DoEvents()
}
function Run($file, $arguments) {
  $p = Start-Process -FilePath $file -ArgumentList $arguments -WindowStyle Hidden -PassThru
  while (-not $p.HasExited) { [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 80 }
  return $p.ExitCode
}
function FindPython {
  $k = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
  if (Test-Path $k) { return $k }
  try {
    $o = & py -3 -c "import sys;print(sys.executable if sys.version_info>=(3,9) else '')" 2>$null
    if ($o -and (Test-Path $o)) { return $o }
  } catch {}
  return $null
}

function Install {
  if ($script:token -eq '') { $script:token = $tb.Text.Trim() }
  if ($script:token -eq '') { throw 'Vložte prosím přístupový token.' }
  New-Item -ItemType Directory -Force -Path $Tmp | Out-Null

  Step 4 'Kontroluji Python…' 0
  $py = FindPython
  if (-not $py) {
    Step 8 "Stahuji Python $PyVer (asi 25 MB)…" 0
    $exe = Join-Path $Tmp 'python-setup.exe'
    $rc = Run 'curl.exe' "-fL --silent --show-error -o `"$exe`" https://www.python.org/ftp/python/$PyVer/python-$PyVer-amd64.exe"
    if ($rc -ne 0 -or -not (Test-Path $exe)) { throw 'Python se nepodařilo stáhnout. Zkontrolujte připojení k internetu.' }
    Step 16 'Instaluji Python…' 0
    Run $exe '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0 Shortcuts=0' | Out-Null
    $py = FindPython
    if (-not $py) { throw 'Python se nepodařilo nainstalovat. Nainstalujte jej ručně z python.org a spusťte instalátor znovu.' }
  }

  Step 28 'Stahuji program z GitHubu…' 1
  $zip = Join-Path $Tmp 'apex.zip'
  if (Test-Path $zip) { Remove-Item $zip -Force }
  $rc = Run 'curl.exe' "-fL --silent --show-error -H `"Authorization: Bearer $($script:token)`" -H `"Accept: application/vnd.github+json`" -o `"$zip`" https://api.github.com/repos/$Repo/zipball"
  if ($rc -ne 0 -or -not (Test-Path $zip)) { throw 'Stažení z GitHubu selhalo. Zkontrolujte internet a platnost tokenu.' }
  Step 42 'Rozbaluji program…' 1
  $x = Join-Path $Tmp 'x'
  if (Test-Path $x) { Remove-Item $x -Recurse -Force }
  Expand-Archive -Force $zip $x
  $a = Get-ChildItem $x -Recurse -Filter app.py | Select-Object -First 1
  if (-not $a) { throw 'V repozitáři nebyl nalezen soubor app.py.' }
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  Copy-Item (Join-Path $a.DirectoryName '*') $Dest -Recurse -Force
  Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue

  Step 55 'Připravuji prostředí…' 2
  $vp = Join-Path $Dest '.venv\Scripts\python.exe'
  if (-not (Test-Path $vp)) {
    if ((Run $py "-m venv `"$Dest\.venv`"") -ne 0) { throw 'Vytvoření prostředí selhalo.' }
  }
  Step 65 'Instaluji knihovny – chvíli to potrvá…' 2
  Run $vp '-m pip install --quiet --disable-pip-version-check --upgrade pip' | Out-Null
  if ((Run $vp '-m pip install --quiet --disable-pip-version-check pygame numpy Pillow reportlab segno certifi') -ne 0) { throw 'Instalace knihoven selhala. Zkontrolujte připojení k internetu.' }

  Step 92 'Vytvářím ikonu na ploše…' 3
  $w = New-Object -ComObject WScript.Shell
  $pw = Join-Path $Dest '.venv\Scripts\pythonw.exe'
  foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    $s = $w.CreateShortcut((Join-Path $d 'APEX simulátor.lnk'))
    $s.TargetPath = $pw; $s.Arguments = 'app.py'; $s.WorkingDirectory = $Dest; $s.Description = 'APEX simulátor'; $s.Save()
  }
  Step 100 'Hotovo! Na ploše je ikona „APEX simulátor“.' 4
}

$script:done = $false
$btn.Add_Click({
  if ($script:done) {
    Start-Process -FilePath (Join-Path $Dest '.venv\Scripts\pythonw.exe') -ArgumentList 'app.py' -WorkingDirectory $Dest
    $f.Close(); return
  }
  $btn.Enabled = $false; $tb.Enabled = $false
  try {
    Install
    $script:done = $true
    $st.ForeColor = C '#57c27d'
    $btn.Text = 'Spustit APEX'; $btn.Enabled = $true
  } catch {
    $st.ForeColor = C '#ff6b6b'
    $st.Text = $_.Exception.Message
    $btn.Text = 'Zkusit znovu'; $btn.Enabled = $true; $tb.Enabled = $true
    if (-not (Test-Path $tokFile)) { $script:token = '' }
  }
})
[void]$f.ShowDialog()
