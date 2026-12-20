# GTA Hub – Einrichtung per Doppelklick (Setup.cmd startet dieses Fenster)
#
# 1. Python 3.12 finden (sonst per winget für deinen Benutzer installieren)
# 2. eigene Umgebung .venv im Hub-Ordner anlegen, Pakete aus requirements.txt installieren
# 3. Sprache in Daten\hub.ini, Verknüpfungen mit Logo (Startmenü, optional Desktop)
# 4. optional Autostart: Aufgabe „GTA Hub“ bei der Anmeldung (fragt einmal nach Adminrechten,
#    danach startet der Hub ohne Rückfrage unsichtbar im Tray)
#
# Nichts außerhalb des Hub-Ordners wird angefasst – außer Python (winget), den Verknüpfungen und der Aufgabe.

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$Root   = Split-Path -Parent $PSScriptRoot
$Ico    = Join-Path $PSScriptRoot "GTA-Hub-Icon.ico"
$Pyw    = Join-Path $Root "GTA-Hub.pyw"
$Venv   = Join-Path $Root ".venv"
$VPy    = Join-Path $Venv "Scripts\python.exe"
$VPyw   = Join-Path $Venv "Scripts\pythonw.exe"
$Daten  = Join-Path $Root "Daten"
$Log    = Join-Path $Daten "setup-protokoll.txt"
New-Item -ItemType Directory -Force -Path $Daten | Out-Null
# Aus dem Internet geladene Dateien entsperren (sonst fragt Windows bei jedem Start nach)
Get-ChildItem -Path $Root -Recurse -File -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notlike "$Venv*" } | Unblock-File -ErrorAction SilentlyContinue

$T = @{
  de = @{
    Untertitel = 'Einrichtung – dauert ein paar Minuten'
    Sprache    = 'Sprache des Hubs'
    Desktop    = 'Verknüpfung auf dem Desktop'
    Autostart  = 'Mit Windows starten (unsichtbar im Tray, fragt einmal nach Adminrechten)'
    Los        = 'Installieren'
    Starten    = 'GTA Hub starten'
    Schliessen = 'Schließen'
    Bereit     = 'Klick auf „Installieren“. Die Pakete landen nur im Hub-Ordner (.venv). Fehlt Python 3.12, wird es für deinen Benutzer installiert.'
    SuchePy    = 'Suche Python 3.12 …'
    LadePy     = 'Installiere Python 3.12 (winget) – kann 1–2 Minuten dauern …'
    KeinWinget = 'Python 3.12 fehlt und winget ist nicht da. Installiere Python 3.12 von python.org (Haken bei „Add to PATH“) und starte Setup.cmd erneut.'
    Venv       = 'Lege die Umgebung .venv an …'
    Pakete     = 'Installiere Pakete (PySide6, OpenCV, …) – das dauert am längsten …'
    Pruefe     = 'Prüfe die Installation …'
    Spracheint = 'Speichere die Sprache …'
    Links      = 'Lege Verknüpfungen mit Logo an …'
    Auto       = 'Richte den Autostart ein …'
    AutoAus    = 'Autostart abgelehnt – stattdessen Verknüpfung im Autostart-Ordner (fragt bei jedem Start nach Adminrechten).'
    Fertig     = 'Fertig! Starte den Hub ab jetzt über das Startmenü oder die Desktop-Verknüpfung „GTA Hub“ (nicht über GTA-Hub.pyw). Er fragt beim Start nach Adminrechten – die braucht er für die Tastensperre.'
    Fehler     = 'Fehler: {0} – Details: Daten\setup-protokoll.txt'
  }
  en = @{
    Untertitel = 'Setup – takes a few minutes'
    Sprache    = 'Hub language'
    Desktop    = 'Shortcut on the desktop'
    Autostart  = 'Start with Windows (hidden in the tray, asks for admin rights once)'
    Los        = 'Install'
    Starten    = 'Start GTA Hub'
    Schliessen = 'Close'
    Bereit     = 'Click “Install”. Packages only go into the hub folder (.venv). If Python 3.12 is missing, it gets installed for your user.'
    SuchePy    = 'Looking for Python 3.12 …'
    LadePy     = 'Installing Python 3.12 (winget) – may take 1–2 minutes …'
    KeinWinget = 'Python 3.12 is missing and winget isn''t available. Install Python 3.12 from python.org (tick “Add to PATH”) and run Setup.cmd again.'
    Venv       = 'Creating the .venv environment …'
    Pakete     = 'Installing packages (PySide6, OpenCV, …) – this takes longest …'
    Pruefe     = 'Checking the installation …'
    Spracheint = 'Saving the language …'
    Links      = 'Creating shortcuts with the logo …'
    Auto       = 'Setting up autostart …'
    AutoAus    = 'Autostart declined – using a shortcut in the Startup folder instead (asks for admin rights on every start).'
    Fertig     = 'Done! From now on start the hub from the Start menu or the desktop shortcut “GTA Hub” (not GTA-Hub.pyw). It asks for admin rights on start – it needs them for the input lock.'
    Fehler     = 'Error: {0} – Details: Daten\setup-protokoll.txt'
  }
}
$script:L = if ((Get-UICulture).TwoLetterISOLanguageName -eq "de") { "de" } else { "en" }
$hubIni = Join-Path $Daten "hub.ini"
if (Test-Path $hubIni) {
    $m = Select-String -Path $hubIni -Pattern "^\s*Sprache\s*=\s*(de|en)" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($m) { $script:L = $m.Matches[0].Groups[1].Value }
}
function tx($k) { $T[$script:L][$k] }

function Protokoll($text) { Add-Content -Path $Log -Value ("[{0:HH:mm:ss}] {1}" -f (Get-Date), $text) -Encoding UTF8 }

# --- Fenster -------------------------------------------------------------------------------------------------------
$BG = [System.Drawing.Color]::FromArgb(20, 20, 28); $BG2 = [System.Drawing.Color]::FromArgb(32, 32, 44)
$TXT = [System.Drawing.Color]::FromArgb(235, 235, 245); $DIM = [System.Drawing.Color]::FromArgb(150, 150, 170)
$CYAN = [System.Drawing.Color]::FromArgb(34, 211, 238)
$f = New-Object System.Windows.Forms.Form
$f.Text = "GTA Hub Setup"; $f.ClientSize = New-Object System.Drawing.Size(560, 430)
$f.FormBorderStyle = "FixedSingle"; $f.MaximizeBox = $false; $f.StartPosition = "CenterScreen"
$f.BackColor = $BG; $f.ForeColor = $TXT; $f.Font = New-Object System.Drawing.Font("Segoe UI", 10)
if (Test-Path $Ico) { $f.Icon = New-Object System.Drawing.Icon($Ico) }

$logo = New-Object System.Windows.Forms.PictureBox
$logo.SetBounds(24, 22, 64, 64); $logo.SizeMode = "Zoom"
$Png = Join-Path $PSScriptRoot "GTA-Hub.png"
if (Test-Path $Png) { $logo.Image = [System.Drawing.Image]::FromStream((New-Object System.IO.MemoryStream(, [System.IO.File]::ReadAllBytes($Png)))) }
$f.Controls.Add($logo)
$titel = New-Object System.Windows.Forms.Label
$titel.Text = "GTA Hub"; $titel.Font = New-Object System.Drawing.Font("Segoe UI", 20, [System.Drawing.FontStyle]::Bold)
$titel.SetBounds(100, 20, 420, 40); $f.Controls.Add($titel)
$unter = New-Object System.Windows.Forms.Label
$unter.ForeColor = $DIM; $unter.SetBounds(102, 60, 420, 24); $f.Controls.Add($unter)

$lSprache = New-Object System.Windows.Forms.Label
$lSprache.ForeColor = $DIM; $lSprache.SetBounds(24, 108, 500, 22); $f.Controls.Add($lSprache)
$rDe = New-Object System.Windows.Forms.RadioButton; $rDe.Text = "Deutsch"; $rDe.SetBounds(28, 132, 120, 26)
$rEn = New-Object System.Windows.Forms.RadioButton; $rEn.Text = "English"; $rEn.SetBounds(160, 132, 120, 26)
$rDe.Checked = ($script:L -eq "de"); $rEn.Checked = ($script:L -eq "en")
$f.Controls.AddRange(@($rDe, $rEn))

$cDesk = New-Object System.Windows.Forms.CheckBox; $cDesk.SetBounds(28, 176, 510, 26); $cDesk.Checked = $true
$cAuto = New-Object System.Windows.Forms.CheckBox; $cAuto.SetBounds(28, 206, 510, 26)
$f.Controls.AddRange(@($cDesk, $cAuto))

$bar = New-Object System.Windows.Forms.ProgressBar
$bar.SetBounds(24, 252, 512, 10); $bar.Minimum = 0; $bar.Maximum = 100; $f.Controls.Add($bar)
$status = New-Object System.Windows.Forms.Label
$status.SetBounds(24, 272, 512, 86); $status.ForeColor = $TXT; $f.Controls.Add($status)

$knopf = New-Object System.Windows.Forms.Button
$knopf.SetBounds(336, 370, 200, 40); $knopf.FlatStyle = "Flat"; $knopf.BackColor = [System.Drawing.Color]::FromArgb(14, 116, 144)
$knopf.ForeColor = [System.Drawing.Color]::White; $knopf.FlatAppearance.BorderSize = 0
$knopf.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold)
$f.Controls.Add($knopf); $f.AcceptButton = $knopf

function Texte {
    $unter.Text = tx "Untertitel"; $lSprache.Text = tx "Sprache"
    $cDesk.Text = tx "Desktop"; $cAuto.Text = tx "Autostart"
    if ($script:Phase -eq "bereit") { $knopf.Text = tx "Los"; $status.Text = tx "Bereit" }
    elseif ($script:Phase -eq "fertig") { $knopf.Text = tx "Starten"; $status.Text = tx "Fertig" }
}
$rDe.Add_CheckedChanged({ if ($rDe.Checked) { $script:L = "de"; Texte } })
$rEn.Add_CheckedChanged({ if ($rEn.Checked) { $script:L = "en"; Texte } })

function Schritt($text, $prozent) {
    $status.ForeColor = $TXT; $status.Text = $text; $bar.Value = [Math]::Min(100, $prozent)
    Protokoll $text; [System.Windows.Forms.Application]::DoEvents()
}

# Programm starten, Ausgabe ins Protokoll, Fenster bleibt dabei bedienbar
function Ausfuehren($exe, [string[]]$argumente) {
    Protokoll ("> " + $exe + " " + ($argumente -join " "))
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe; $psi.Arguments = ($argumente | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join " "
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true; $psi.WorkingDirectory = $Root
    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    $out = $p.StandardOutput.ReadToEndAsync(); $err = $p.StandardError.ReadToEndAsync()
    while (-not $p.HasExited) { [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50 }
    $p.WaitForExit()
    Protokoll $out.Result; if ($err.Result) { Protokoll $err.Result }
    return $p.ExitCode
}

function Python-Pruefen($exe) {
    try {
        if (-not (Test-Path $exe)) { return $false }
        $v = & $exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        return ($v -eq "3.12")
    } catch { return $false }
}

function Python-Finden {
    $kandidaten = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
        (Join-Path $env:ProgramFiles "Python312\python.exe")
    )
    foreach ($k in $kandidaten) { if (Python-Pruefen $k) { return $k } }
    try {
        $p = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
        if ($p -and (Python-Pruefen $p.Trim())) { return $p.Trim() }
    } catch { }
    return $null
}

function Verknuepfung($datei, $argumente) {
    $sh = New-Object -ComObject WScript.Shell
    $l = $sh.CreateShortcut($datei)
    $l.TargetPath = $VPyw; $l.Arguments = $argumente; $l.WorkingDirectory = $Root
    $l.IconLocation = "$Ico,0"; $l.Description = "GTA Hub"; $l.Save()
}

function Installieren {
    $script:Phase = "laeuft"; $knopf.Enabled = $false; $rDe.Enabled = $false; $rEn.Enabled = $false
    $cDesk.Enabled = $false; $cAuto.Enabled = $false
    Protokoll "=== Setup $(Get-Date -Format 'yyyy-MM-dd HH:mm') ($script:L) ==="

    # 1. Python
    Schritt (tx "SuchePy") 5
    $py = $null
    if (-not (Python-Pruefen $VPy)) {
        $py = Python-Finden
        if (-not $py) {
            if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw (tx "KeinWinget") }
            Schritt (tx "LadePy") 10
            $null = Ausfuehren "winget" @("install", "-e", "--id", "Python.Python.3.12", "--scope", "user", "--silent",
                                          "--accept-package-agreements", "--accept-source-agreements")
            $py = Python-Finden
            if (-not $py) { throw (tx "KeinWinget") }
        }
        # 2. Umgebung
        Schritt (tx "Venv") 25
        if (Test-Path $Venv) { Remove-Item -Recurse -Force $Venv }     # kaputte/alte Umgebung ersetzen
        if ((Ausfuehren $py @("-m", "venv", $Venv)) -ne 0) { throw "venv" }
    }
    Schritt (tx "Pakete") 35
    $null = Ausfuehren $VPy @("-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip")
    Schritt (tx "Pakete") 45
    if ((Ausfuehren $VPy @("-m", "pip", "install", "--disable-pip-version-check", "-r", (Join-Path $Root "requirements.txt"))) -ne 0) {
        throw "pip install"
    }
    Schritt (tx "Pruefe") 85
    if ((Ausfuehren $VPy @("-c", "import PySide6.QtWidgets, numpy, cv2, psutil, pycaw, comtypes")) -ne 0) { throw "import" }

    # 3. Sprache + Verknüpfungen
    Schritt (tx "Spracheint") 88
    $code = "import sys; sys.path.insert(0, r'$Root'); from Lib import sprache; sprache.setzen('$script:L')"
    if ((Ausfuehren $VPy @("-c", $code)) -ne 0) { throw "hub.ini" }
    Schritt (tx "Links") 92
    $start = Join-Path ([Environment]::GetFolderPath("Programs")) "GTA Hub.lnk"
    if (-not $script:Test) {
        Verknuepfung $start "`"$Pyw`""
        if ($cDesk.Checked) { Verknuepfung (Join-Path ([Environment]::GetFolderPath("Desktop")) "GTA Hub.lnk") "`"$Pyw`"" }
    }

    # 4. Autostart: Aufgabe mit höchsten Rechten -> keine UAC-Rückfrage bei jeder Anmeldung
    if ($cAuto.Checked) {
        Schritt (tx "Auto") 96
        $tr = "`"$VPyw`" `"$Pyw`" /hintergrund"
        $ru = "$env:USERDOMAIN\$env:USERNAME"
        $sargs = "/create /f /tn `"GTA Hub`" /sc onlogon /rl highest /it /ru `"$ru`" /tr `"$($tr -replace '"', '\"')`""
        $ok = $false
        try {
            $p = Start-Process -FilePath "schtasks.exe" -ArgumentList $sargs -Verb RunAs -WindowStyle Hidden -Wait -PassThru
            $ok = ($p.ExitCode -eq 0)
        } catch { $ok = $false }
        Protokoll "Autostart-Aufgabe: $ok"
        if (-not $ok) {
            Verknuepfung (Join-Path ([Environment]::GetFolderPath("Startup")) "GTA Hub.lnk") "`"$Pyw`" /hintergrund"
            [System.Windows.Forms.MessageBox]::Show((tx "AutoAus"), "GTA Hub") | Out-Null
        }
    }

    $bar.Value = 100
    $script:Phase = "fertig"; Texte
    $status.ForeColor = $CYAN
    $knopf.Enabled = $true
    Protokoll "fertig"
}

$script:Phase = "bereit"
Texte
# Nur für Tests: ohne Verknüpfungen/Autostart sofort installieren und schließen
if ($env:GTAHUB_SETUP_BILD) {        # README-Bild: Fenster zeichnen und gleich wieder zu
    if ($env:GTAHUB_SETUP_SPRACHE -eq "en") { $rEn.Checked = $true } else { $rDe.Checked = $true }
    $cAuto.Checked = $true
    $f.Add_Shown({ $b = New-Object System.Drawing.Bitmap($f.Width, $f.Height); $f.DrawToBitmap($b, (New-Object System.Drawing.Rectangle(0, 0, $f.Width, $f.Height)))
                   $b.Save($env:GTAHUB_SETUP_BILD, [System.Drawing.Imaging.ImageFormat]::Png); $f.Close() })
}
if ($env:GTAHUB_SETUP_TEST -eq "1") { $script:Test = $true; $cDesk.Checked = $false
    $f.Add_Shown({ try { Installieren; Protokoll "TEST OK" } catch { Protokoll ("TEST FEHLER: " + $_) }; $f.Close() }) }
$knopf.Add_Click({
    if ($script:Phase -eq "fertig") {
        Start-Process -FilePath $VPyw -ArgumentList "`"$Pyw`"" -WorkingDirectory $Root
        $f.Close(); return
    }
    if ($script:Phase -eq "fehler") { $f.Close(); return }
    try { Installieren }
    catch {
        Protokoll ("FEHLER: " + $_)
        $script:Phase = "fehler"
        $status.ForeColor = [System.Drawing.Color]::FromArgb(248, 113, 113)
        $status.Text = (tx "Fehler") -f $_.Exception.Message
        $knopf.Text = tx "Schliessen"; $knopf.Enabled = $true
    }
})
[void]$f.ShowDialog()
