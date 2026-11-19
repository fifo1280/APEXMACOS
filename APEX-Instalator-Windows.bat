@echo off
set "BATDIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "$s=[IO.File]::ReadAllText('%~f0',[Text.Encoding]::UTF8); Invoke-Expression $s.Substring($s.IndexOf('#PSBEGIN'))"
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
$f = New-Object System.Windows.Forms.Form
$f.Text = 'APEX simulátor – instalace'
$f.ClientSize = New-Object System.Drawing.Size(560, 400)
$f.StartPosition = 'CenterScreen'
$f.FormBorderStyle = 'FixedDialog'
$f.MaximizeBox = $false
$f.BackColor = [System.Drawing.Color]::White
$f.Font = New-Object System.Drawing.Font('Segoe UI', 10)

$head = New-Object System.Windows.Forms.Panel
$head.Location = New-Object System.Drawing.Point(0, 0); $head.Size = New-Object System.Drawing.Size(560, 96); $head.BackColor = C '#353535'
$f.Controls.Add($head)
$t1 = New-Object System.Windows.Forms.Label
$t1.Text = 'APEX simulátor'; $t1.ForeColor = [System.Drawing.Color]::White
$t1.Font = New-Object System.Drawing.Font('Segoe UI', 24, [System.Drawing.FontStyle]::Bold)
$t1.AutoSize = $true; $t1.Location = New-Object System.Drawing.Point(24, 12)
$head.Controls.Add($t1)
$t2 = New-Object System.Windows.Forms.Label
$t2.Text = 'Palubní počítač DPMLJ – instalace a aktualizace'; $t2.ForeColor = C '#cfcfcf'
$t2.AutoSize = $true; $t2.Location = New-Object System.Drawing.Point(28, 62)
$head.Controls.Add($t2)
$bar = New-Object System.Windows.Forms.Panel
$bar.Location = New-Object System.Drawing.Point(0, 96); $bar.Size = New-Object System.Drawing.Size(560, 5); $bar.BackColor = C '#FF9900'
$f.Controls.Add($bar)

$info = New-Object System.Windows.Forms.Label
$info.Text = "Instalátor stáhne program z GitHubu, nainstaluje Python a potřebné knihovny a vytvoří ikonu na ploše. Potřebuje internet, trvá asi 1–3 minuty."
$info.Location = New-Object System.Drawing.Point(24, 122); $info.Size = New-Object System.Drawing.Size(512, 60)
$f.Controls.Add($info)

$tl = New-Object System.Windows.Forms.Label
$tl.Text = 'Přístupový token (dostanete od autora):'
$tl.Location = New-Object System.Drawing.Point(24, 190); $tl.AutoSize = $true
$tb = New-Object System.Windows.Forms.TextBox
$tb.Location = New-Object System.Drawing.Point(24, 216); $tb.Size = New-Object System.Drawing.Size(512, 27)
$tb.UseSystemPasswordChar = $true
if ($script:token -eq '') { $f.Controls.Add($tl); $f.Controls.Add($tb) }

$pb = New-Object System.Windows.Forms.ProgressBar
$pb.Location = New-Object System.Drawing.Point(24, 266); $pb.Size = New-Object System.Drawing.Size(512, 22)
$pb.Minimum = 0; $pb.Maximum = 100; $pb.Style = 'Continuous'
$f.Controls.Add($pb)
$st = New-Object System.Windows.Forms.Label
$st.Text = 'Připraveno k instalaci.'; $st.ForeColor = C '#555555'
$st.Location = New-Object System.Drawing.Point(24, 296); $st.Size = New-Object System.Drawing.Size(512, 44)
$f.Controls.Add($st)

$btn = New-Object System.Windows.Forms.Button
$btn.Text = 'Instalovat'; $btn.Size = New-Object System.Drawing.Size(150, 38)
$btn.Location = New-Object System.Drawing.Point(386, 348)
$btn.BackColor = C '#FF9900'; $btn.FlatStyle = 'Flat'; $btn.FlatAppearance.BorderSize = 0
$btn.Font = New-Object System.Drawing.Font('Segoe UI', 10, [System.Drawing.FontStyle]::Bold)
$f.Controls.Add($btn)
$f.AcceptButton = $btn

function Step($pct, $text) {
  $pb.Value = [int]$pct
  $st.ForeColor = C '#555555'
  $st.Text = $text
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

  Step 5 'Krok 1/4: kontroluji Python…'
  $py = FindPython
  if (-not $py) {
    Step 8 "Krok 1/4: stahuji Python $PyVer (asi 25 MB)…"
    $exe = Join-Path $Tmp 'python-setup.exe'
    $rc = Run 'curl.exe' "-fL --silent --show-error -o `"$exe`" https://www.python.org/ftp/python/$PyVer/python-$PyVer-amd64.exe"
    if ($rc -ne 0 -or -not (Test-Path $exe)) { throw 'Python se nepodařilo stáhnout. Zkontrolujte připojení k internetu.' }
    Step 18 'Krok 1/4: instaluji Python…'
    Run $exe '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0 Shortcuts=0' | Out-Null
    $py = FindPython
    if (-not $py) { throw 'Python se nepodařilo nainstalovat. Nainstalujte jej ručně z python.org a spusťte instalátor znovu.' }
  }

  Step 30 'Krok 2/4: stahuji program z GitHubu…'
  $zip = Join-Path $Tmp 'apex.zip'
  if (Test-Path $zip) { Remove-Item $zip -Force }
  $rc = Run 'curl.exe' "-fL --silent --show-error -H `"Authorization: Bearer $($script:token)`" -H `"Accept: application/vnd.github+json`" -o `"$zip`" https://api.github.com/repos/$Repo/zipball"
  if ($rc -ne 0 -or -not (Test-Path $zip)) { throw 'Stažení z GitHubu selhalo. Zkontrolujte internet a platnost tokenu.' }
  Step 42 'Krok 2/4: rozbaluji…'
  $x = Join-Path $Tmp 'x'
  if (Test-Path $x) { Remove-Item $x -Recurse -Force }
  Expand-Archive -Force $zip $x
  $a = Get-ChildItem $x -Recurse -Filter app.py | Select-Object -First 1
  if (-not $a) { throw 'V repozitáři nebyl nalezen soubor app.py.' }
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  Copy-Item (Join-Path $a.DirectoryName '*') $Dest -Recurse -Force
  Remove-Item $Tmp -Recurse -Force -ErrorAction SilentlyContinue

  Step 55 'Krok 3/4: připravuji prostředí…'
  $vp = Join-Path $Dest '.venv\Scripts\python.exe'
  if (-not (Test-Path $vp)) {
    if ((Run $py "-m venv `"$Dest\.venv`"") -ne 0) { throw 'Vytvoření prostředí selhalo.' }
  }
  Step 65 'Krok 3/4: instaluji knihovny (pygame, numpy, Pillow…)…'
  Run $vp '-m pip install --quiet --disable-pip-version-check --upgrade pip' | Out-Null
  if ((Run $vp '-m pip install --quiet --disable-pip-version-check pygame numpy Pillow reportlab certifi') -ne 0) { throw 'Instalace knihoven selhala. Zkontrolujte připojení k internetu.' }

  Step 92 'Krok 4/4: vytvářím ikonu na ploše…'
  $w = New-Object -ComObject WScript.Shell
  $pw = Join-Path $Dest '.venv\Scripts\pythonw.exe'
  foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    $s = $w.CreateShortcut((Join-Path $d 'APEX simulátor.lnk'))
    $s.TargetPath = $pw; $s.Arguments = 'app.py'; $s.WorkingDirectory = $Dest; $s.Description = 'APEX simulátor'; $s.Save()
  }
  Step 100 'Hotovo! Na ploše je ikona „APEX simulátor“.'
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
    $st.ForeColor = C '#1a7f37'
    $btn.Text = 'Spustit APEX'; $btn.Enabled = $true
  } catch {
    $st.ForeColor = C '#c62828'
    $st.Text = $_.Exception.Message
    $pb.Value = 0
    $btn.Text = 'Zkusit znovu'; $btn.Enabled = $true; $tb.Enabled = $true
    if ($script:token -ne '' -and -not (Test-Path $tokFile)) { $script:token = '' }
  }
})
[void]$f.ShowDialog()
