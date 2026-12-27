# GTA Hub – Einrichtung per Doppelklick (Setup.cmd startet dieses Fenster)
#
# 1. Python 3.12 finden (sonst per winget für deinen Benutzer installieren)
# 2. eigene Umgebung .venv im Hub-Ordner anlegen, Pakete aus requirements.txt installieren
# 3. Sprache in data\hub.ini, Verknüpfungen mit Logo (Startmenü, optional Desktop)
# 4. optional Autostart: Aufgabe „GTA Hub“ bei der Anmeldung (fragt einmal nach Adminrechten,
#    danach startet der Hub ohne Rückfrage unsichtbar im Tray)
#
# 5. optional Hintergrundsteuerung fürs AFK: ViGEmBus und HidHide, immer beide (Lib\background_setup.ps1)
#
# Das Fenster zeigt vorher jedes Programm, das dazukommt. Nichts außerhalb des Hub-Ordners wird angefasst – außer Python
# (winget), den Verknüpfungen, der Aufgabe und, wenn gewählt, den beiden Programmen aus 5.

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$Root   = Split-Path -Parent $PSScriptRoot
$Ico    = Join-Path $PSScriptRoot "GTA-Hub-Triangle.ico"
$Pyw    = Join-Path $Root "GTA-Hub.pyw"
$Venv   = Join-Path $Root ".venv"
$VPy    = Join-Path $Venv "Scripts\python.exe"
$VPyw   = Join-Path $Venv "Scripts\pythonw.exe"
$Daten  = Join-Path $Root "data"
if ((Test-Path (Join-Path $Root "Daten\hub.ini")) -and -not (Test-Path (Join-Path $Daten "hub.ini"))) {
    $Daten = Join-Path $Root "Daten"      # bis 1.4.9 - der Hub benennt den Ordner beim naechsten Start um
}
$Log    = Join-Path $Daten "setup-log.txt"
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
    Bereit     = 'Klick auf „Installieren“. Oben siehst du alles, was dazukommt.'
    Liste      = 'Das wird installiert'
    Hinten     = 'Hintergrundsteuerung für AFK (optional)'
    HintenInfo = 'GTA läuft beim AFK unsichtbar weiter, du machst nebenbei etwas anderes. Dafür braucht es beide Programme.'
    ZPython    = 'Damit läuft der Hub'
    Pakete2    = 'Pakete für Python'
    ZPakete    = 'Oberfläche und Bilderkennung, nur im Hub-Ordner'
    ZVigem     = 'Virtueller Controller, mit dem der Hub GTA steuert'
    ZHid       = 'Versteckt ihn vor allen anderen Spielen'
    Da         = 'schon da'
    Neu        = 'kommt dazu'
    Nicht      = 'nicht dabei'
    HVigem     = 'Installiere ViGEmBus … (Windows fragt einmal nach)'
    HLaden     = 'Lade HidHide von GitHub …'
    HHid       = 'Installiere HidHide …'
    HNeustart  = 'Starte den PC vor dem ersten AFK im Hintergrund einmal neu.'
    HFehler    = 'Die Hintergrundsteuerung ließ sich nicht installieren. Der Hub bietet sie beim ersten AFK nochmal an.'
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
    Fehler     = 'Fehler: {0} – Details: data\setup-log.txt'
  }
  en = @{
    Untertitel = 'Setup – takes a few minutes'
    Sprache    = 'Hub language'
    Desktop    = 'Shortcut on the desktop'
    Autostart  = 'Start with Windows (hidden in the tray, asks for admin rights once)'
    Los        = 'Install'
    Starten    = 'Start GTA Hub'
    Schliessen = 'Close'
    Bereit     = 'Click “Install”. Everything that gets added is listed above.'
    Liste      = 'This gets installed'
    Hinten     = 'Background control for AFK (optional)'
    HintenInfo = 'GTA keeps running invisibly during AFK while you do something else. This needs both programs.'
    ZPython    = 'Runs the hub'
    Pakete2    = 'Python packages'
    ZPakete    = 'Interface and image recognition, hub folder only'
    ZVigem     = 'Virtual controller the hub uses to control GTA'
    ZHid       = 'Hides it from all other games'
    Da         = 'already there'
    Neu        = 'gets added'
    Nicht      = 'not included'
    HVigem     = 'Installing ViGEmBus … (Windows asks once)'
    HLaden     = 'Downloading HidHide from GitHub …'
    HHid       = 'Installing HidHide …'
    HNeustart  = 'Restart the PC once before your first AFK in the background.'
    HFehler    = 'Background control could not be installed. The hub offers it again on your first AFK.'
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
    Fehler     = 'Error: {0} – Details: data\setup-log.txt'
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

# --- Fenster (1.1.23: Nachtgrün wie der Hub, ohne Windows-Rahmen) -------------------------------------------------
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public static class HubFenster {
    [DllImport("user32.dll")] public static extern bool ReleaseCapture();
    [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l);
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
    public static void Ziehen(IntPtr h) { ReleaseCapture(); SendMessage(h, 0xA1, (IntPtr)2, IntPtr.Zero); }
    public static void Rund(IntPtr h) { int v = 2; try { DwmSetWindowAttribute(h, 33, ref v, 4); } catch { } }
}
public class GlattesPanel : System.Windows.Forms.Panel {
    public GlattesPanel() { DoubleBuffered = true; ResizeRedraw = true; }
}
"@
function Farbe($r, $g, $b, $a = 255) { [System.Drawing.Color]::FromArgb($a, $r, $g, $b) }
$BG = Farbe 0 0 0; $BG2 = Farbe 7 11 10; $TXT = Farbe 230 236 233; $DIM = Farbe 142 156 150
$CYAN = Farbe 110 231 160; $GRUEN = Farbe 110 231 160; $TUERKIS = Farbe 34 211 238
$KARTE1 = Farbe 26 38 35; $KARTE2 = Farbe 14 18 23; $GEW = Farbe 10 40 29; $GEWH = Farbe 14 52 38
$f = New-Object System.Windows.Forms.Form
$f.Text = "GTA Hub Setup"; $f.ClientSize = New-Object System.Drawing.Size(560, 716)
$f.FormBorderStyle = "None"; $f.StartPosition = "CenterScreen"; $f.ShowInTaskbar = $true
$f.BackColor = $BG; $f.ForeColor = $TXT; $f.Font = New-Object System.Drawing.Font("Segoe UI", 10)
if (Test-Path $Ico) { $f.Icon = New-Object System.Drawing.Icon($Ico) }
$f.Add_HandleCreated({ [HubFenster]::Rund($f.Handle) })
$f.GetType().GetProperty("DoubleBuffered", [Reflection.BindingFlags]"NonPublic,Instance").SetValue($f, $true, $null)

function Gerundet([System.Drawing.RectangleF]$r, [single]$rad) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath; $d = $rad * 2
    $p.AddArc($r.X, $r.Y, $d, $d, 180, 90); $p.AddArc($r.Right - $d, $r.Y, $d, $d, 270, 90)
    $p.AddArc($r.Right - $d, $r.Bottom - $d, $d, $d, 0, 90); $p.AddArc($r.X, $r.Bottom - $d, $d, $d, 90, 90)
    $p.CloseFigure(); return $p
}
# Fensterrand: feiner Verlauf Grün -> Türkis; Karte: dunkles Nachtgrün-Glas
$f.Add_Paint({ param($s, $e)
    $g = $e.Graphics; $g.SmoothingMode = "AntiAlias"
    $r = New-Object System.Drawing.RectangleF(0.5, 0.5, ($f.ClientSize.Width - 1.5), ($f.ClientSize.Height - 1.5))
    foreach ($o in @(@(100, 176), @(288, 270))) {
        $karte = New-Object System.Drawing.RectangleF(16, $o[0], ($f.ClientSize.Width - 32), $o[1])
        $kp = Gerundet $karte 14
        $kb = New-Object System.Drawing.Drawing2D.LinearGradientBrush($karte, $KARTE1, $KARTE2, 45)
        $g.FillPath($kb, $kp)
        $g.DrawPath((New-Object System.Drawing.Pen((Farbe 110 231 160 120), 1.3)), $kp)
    }
    Liste-Malen $g
    $rb = New-Object System.Drawing.Drawing2D.LinearGradientBrush($r, (Farbe 110 231 160 235), (Farbe 34 211 238 190), 90)
    $g.DrawPath((New-Object System.Drawing.Pen($rb, 1.6)), (Gerundet $r 8))
})

# Titelleiste zum Ziehen, mit – und ✕
$leiste = New-Object GlattesPanel; $leiste.SetBounds(1, 1, 558, 28); $leiste.BackColor = [System.Drawing.Color]::Transparent
$leiste.Add_MouseDown({ if ($_.Button -eq "Left") { [HubFenster]::Ziehen($f.Handle) } })
$f.Controls.Add($leiste)
function Titelknopf($text, $x, $hoverFarbe, $aktion) {
    $k = New-Object System.Windows.Forms.Label; $k.Text = $text; $k.SetBounds($x, 0, 44, 28)
    $k.TextAlign = "MiddleCenter"; $k.ForeColor = $DIM; $k.Font = New-Object System.Drawing.Font("Segoe UI", 11)
    $k.Cursor = "Hand"; $k.BackColor = [System.Drawing.Color]::Transparent
    $k.Add_MouseEnter({ $this.BackColor = $hoverFarbe; $this.ForeColor = $TXT }.GetNewClosure())
    $k.Add_MouseLeave({ $this.BackColor = [System.Drawing.Color]::Transparent; $this.ForeColor = $DIM })
    $k.Add_Click($aktion); $leiste.Controls.Add($k)
}
Titelknopf "✕" 514 (Farbe 159 43 51) { $f.Close() }
Titelknopf "–" 470 (Farbe 23 33 29) { $f.WindowState = "Minimized" }

$logo = New-Object System.Windows.Forms.PictureBox
$logo.SetBounds(24, 30, 56, 56); $logo.SizeMode = "Zoom"; $logo.BackColor = [System.Drawing.Color]::Transparent
$Png = Join-Path $PSScriptRoot "GTA-Hub.png"
if (Test-Path $Png) { $logo.Image = [System.Drawing.Image]::FromStream((New-Object System.IO.MemoryStream(, [System.IO.File]::ReadAllBytes($Png)))) }
$logo.Add_MouseDown({ [HubFenster]::Ziehen($f.Handle) }); $f.Controls.Add($logo)
$titel = New-Object System.Windows.Forms.Label
$titel.Text = "GTA HUB"; $titel.Font = New-Object System.Drawing.Font("Segoe UI", 19, [System.Drawing.FontStyle]::Bold)
$titel.ForeColor = $TXT; $titel.BackColor = [System.Drawing.Color]::Transparent
$titel.SetBounds(94, 28, 360, 38); $titel.Add_MouseDown({ [HubFenster]::Ziehen($f.Handle) }); $f.Controls.Add($titel)
$unter = New-Object System.Windows.Forms.Label
$unter.ForeColor = $DIM; $unter.BackColor = [System.Drawing.Color]::Transparent
$unter.SetBounds(96, 64, 420, 22); $f.Controls.Add($unter)
# Die Ziehleiste oben ist durchsichtig, malt aber Schwarz – sie darf nie über Logo und Titel liegen (sonst fehlt
# deren Oberkante). In WinForms liegt das zuerst Hinzugefügte oben, darum Logo und Titel ausdrücklich nach vorne.
$logo.BringToFront(); $titel.BringToFront(); $unter.BringToFront()

# Auswahl-Knöpfe im Hub-Stil: gewählt = tiefes Smaragd mit grünem Rand
function Stil($k) {
    $k.FlatStyle = "Flat"; $k.Appearance = "Button"; $k.TextAlign = "MiddleCenter"
    $k.FlatAppearance.BorderSize = 1; $k.BackColor = $BG2; $k.ForeColor = $DIM
    $k.FlatAppearance.BorderColor = (Farbe 34 50 44); $k.FlatAppearance.CheckedBackColor = $GEW
    $k.FlatAppearance.MouseOverBackColor = (Farbe 14 24 20); $k.FlatAppearance.MouseDownBackColor = $GEWH
    $k.Font = New-Object System.Drawing.Font("Segoe UI Semibold", 9.5); $k.Cursor = "Hand"
    $k.Add_CheckedChanged({ if ($this.Checked) { $this.ForeColor = $GRUEN; $this.FlatAppearance.BorderColor = $GRUEN }
                            else { $this.ForeColor = $DIM; $this.FlatAppearance.BorderColor = (Farbe 34 50 44) } })
}
$lSprache = New-Object System.Windows.Forms.Label
$lSprache.ForeColor = $DIM; $lSprache.BackColor = [System.Drawing.Color]::Transparent; $lSprache.SetBounds(32, 112, 300, 20)
$lSprache.Font = New-Object System.Drawing.Font("Segoe UI Semibold", 8.5); $f.Controls.Add($lSprache)
$rDe = New-Object System.Windows.Forms.RadioButton; $rDe.Text = "Deutsch"; $rDe.SetBounds(32, 136, 120, 32)
$rEn = New-Object System.Windows.Forms.RadioButton; $rEn.Text = "English"; $rEn.SetBounds(160, 136, 120, 32)
Stil $rDe; Stil $rEn
$rDe.Checked = ($script:L -eq "de"); $rEn.Checked = ($script:L -eq "en")
$f.Controls.AddRange(@($rDe, $rEn))

$cDesk = New-Object System.Windows.Forms.CheckBox; $cDesk.SetBounds(32, 182, 496, 34)
$cAuto = New-Object System.Windows.Forms.CheckBox; $cAuto.SetBounds(32, 224, 496, 34)
foreach ($c in @($cDesk, $cAuto)) { Stil $c; $c.TextAlign = "MiddleLeft"; $c.Padding = New-Object System.Windows.Forms.Padding(10, 0, 0, 0)
                                   $c.Add_CheckedChanged({ if ($script:Phase) { Texte } }) }
$cDesk.Checked = $true
$f.Controls.AddRange(@($cDesk, $cAuto))

# Zweite Karte: jedes Programm mit Zweck und Stand. Die beiden unteren gibt es nur zusammen, darum ein Schalter für beide.
function Dienst-Da($n) { Test-Path "HKLM:\SYSTEM\CurrentControlSet\Services\$n" }
$script:HatVigem = Dienst-Da "ViGEmBus"; $script:HatHid = Dienst-Da "HidHide"
$script:HidGeht = $script:HatHid -or -not (Test-Path "HKLM:\SYSTEM\CurrentControlSet\Enum\SWD\SYNTHETICGAMEPADENUM")
$script:HatHinten = $script:HatVigem -and ($script:HatHid -or -not $script:HidGeht)
$cHinten = New-Object System.Windows.Forms.CheckBox; $cHinten.SetBounds(32, 400, 496, 34)
Stil $cHinten; $cHinten.TextAlign = "MiddleLeft"; $cHinten.Padding = New-Object System.Windows.Forms.Padding(10, 0, 0, 0)
$cHinten.Checked = $script:HatHinten; $cHinten.AutoCheck = -not $script:HatHinten      # schon eingerichtet: nichts zu wählen
$cHinten.Add_CheckedChanged({ if ($script:Phase) { Texte }; $f.Invalidate() })
$f.Controls.Add($cHinten)

$FName = New-Object System.Drawing.Font("Segoe UI Semibold", 9.5); $FKlein = New-Object System.Drawing.Font("Segoe UI", 8.5)
$FTitel = New-Object System.Drawing.Font("Segoe UI Semibold", 8.5)
function Schreiben($g, $text, $schrift, $farbe, $x, $y, $w, $h, $rechts = $false) {
    $fl = [System.Windows.Forms.TextFormatFlags]"NoPadding, WordBreak, NoPrefix"
    if ($rechts) { $fl = $fl -bor [System.Windows.Forms.TextFormatFlags]::Right }
    [System.Windows.Forms.TextRenderer]::DrawText($g, $text, $schrift, (New-Object System.Drawing.Rectangle($x, $y, $w, $h)), $farbe, $fl)
}
function Zeile($g, $y, $name, $zweck, $da, $dabei) {
    Schreiben $g $name $FName $(if ($da -or $dabei) { $TXT } else { $DIM }) 32 $y 300 18
    Schreiben $g $zweck $FKlein $DIM 32 ($y + 18) 400 16
    $stand = if ($da) { tx "Da" } elseif ($dabei) { tx "Neu" } else { tx "Nicht" }
    Schreiben $g $stand $FTitel $(if ($dabei -and -not $da) { $TUERKIS } elseif ($da) { $GRUEN } else { $DIM }) 408 ($y + 8) 120 18 $true
}
function Liste-Malen($g) {
    Schreiben $g (tx "Liste") $FTitel $DIM 32 298 300 18
    Zeile $g 318 "Python 3.12" (tx "ZPython") $script:HatPython $true
    Zeile $g 357 (tx "Pakete2") (tx "ZPakete") $false $true
    Schreiben $g (tx "HintenInfo") $FKlein $DIM 32 440 496 34
    Zeile $g 475 "ViGEmBus" (tx "ZVigem") $script:HatVigem $cHinten.Checked
    if ($script:HidGeht) { Zeile $g 514 "HidHide" (tx "ZHid") $script:HatHid $cHinten.Checked }
}

# Fortschritt: schmaler Balken mit Verlauf statt Windows-Balken
$bar = New-Object GlattesPanel; $bar.SetBounds(24, 576, 512, 8); $bar.BackColor = $BG
$bar | Add-Member -NotePropertyName Value -NotePropertyValue 0
$bar.Add_Paint({ param($s, $e)
    $g = $e.Graphics; $g.SmoothingMode = "AntiAlias"
    $g.FillPath((New-Object System.Drawing.SolidBrush((Farbe 18 28 24))), (Gerundet (New-Object System.Drawing.RectangleF(0, 0, ($s.Width - 1), ($s.Height - 1))) 3.5))
    $w = [single](($s.Width - 1) * [Math]::Max(0, [Math]::Min(100, $s.Value)) / 100)
    if ($w -ge 8) {
        $rr = New-Object System.Drawing.RectangleF(0, 0, $w, ($s.Height - 1))
        $g.FillPath((New-Object System.Drawing.Drawing2D.LinearGradientBrush($rr, $GRUEN, $TUERKIS, 0)), (Gerundet $rr 3.5))
    }
})
$f.Controls.Add($bar)
$status = New-Object System.Windows.Forms.Label
$status.SetBounds(24, 594, 512, 64); $status.ForeColor = $TXT; $status.BackColor = $BG; $f.Controls.Add($status)

$knopf = New-Object System.Windows.Forms.Button
$knopf.SetBounds(336, 660, 200, 40); $knopf.FlatStyle = "Flat"; $knopf.BackColor = $GEW; $knopf.ForeColor = $GRUEN
$knopf.FlatAppearance.BorderSize = 1; $knopf.FlatAppearance.BorderColor = $GRUEN
$knopf.FlatAppearance.MouseOverBackColor = $GEWH; $knopf.FlatAppearance.MouseDownBackColor = (Farbe 18 66 48)
$knopf.Font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold); $knopf.Cursor = "Hand"
$f.Controls.Add($knopf); $f.AcceptButton = $knopf

function Haken($c) { if ($c.Checked) { [char]0x2713 + "   " } else { [char]0x25CB + "   " } }
function Texte {
    $unter.Text = tx "Untertitel"; $lSprache.Text = tx "Sprache"
    $cDesk.Text = (Haken $cDesk) + (tx "Desktop"); $cAuto.Text = (Haken $cAuto) + (tx "Autostart")
    $cHinten.Text = (Haken $cHinten) + (tx "Hinten"); $f.Invalidate()
    if ($script:Phase -eq "bereit") { $knopf.Text = tx "Los"; $status.Text = tx "Bereit" }
    elseif ($script:Phase -eq "fertig") {
        $knopf.Text = tx "Starten"; $status.Text = (tx "Fertig") + $(if ($script:Nachsatz) { "`n" + (tx $script:Nachsatz) } else { "" })
    }
}
$rDe.Add_CheckedChanged({ if ($rDe.Checked) { $script:L = "de"; Texte } })
$rEn.Add_CheckedChanged({ if ($rEn.Checked) { $script:L = "en"; Texte } })

function Schritt($text, $prozent) {
    $status.ForeColor = $TXT; $status.Text = $text; $bar.Value = [Math]::Min(100, $prozent); $bar.Invalidate()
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

function Hintergrund-Einrichten {
    Schritt (tx "HVigem") 97
    $datei = Join-Path $env:TEMP ("gta-hub-" + [guid]::NewGuid().ToString("N") + ".txt")
    $stand = ""
    try {
        $p = Start-Process -FilePath "powershell.exe" -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList (
            "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\background_setup.ps1`" -Stand `"$datei`" -Protokoll `"$Log`"")
        do {
            $aus = $p.HasExited
            $neu = try { [IO.File]::ReadAllText($datei) } catch { "" }
            if ($neu -and $neu -ne $stand) {
                $stand = $neu
                if ($stand -eq "laden") { Schritt (tx "HLaden") 98 } elseif ($stand -eq "hidhide") { Schritt (tx "HHid") 99 }
            }
            [System.Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 50
        } while (-not $aus)
    } catch { Protokoll ("Hintergrundsteuerung: " + $_) }          # Rückfrage von Windows abgelehnt
    finally { Remove-Item $datei -Force -ErrorAction SilentlyContinue }
    $script:HatVigem = Dienst-Da "ViGEmBus"; $script:HatHid = Dienst-Da "HidHide"
    $script:Nachsatz = if ($stand -in "neustart", "fertig") { "HNeustart" } else { "HFehler" }
}

function Installieren {
    $script:Phase = "laeuft"; $knopf.Enabled = $false; $rDe.Enabled = $false; $rEn.Enabled = $false
    foreach ($c in @($cDesk, $cAuto, $cHinten)) { $c.AutoCheck = $false }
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
    $code = "import sys; sys.path.insert(0, r'$Root'); from Lib import language; language.setzen('$script:L')"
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

    # 5. Hintergrundsteuerung: klappt sie nicht, ist der Hub trotzdem fertig eingerichtet
    if ($cHinten.Checked -and -not $script:HatHinten -and -not $script:Test) { Hintergrund-Einrichten }

    $bar.Value = 100; $bar.Invalidate()
    $script:Phase = "fertig"; Texte
    $status.ForeColor = $CYAN
    $knopf.Enabled = $true
    Protokoll "fertig"
}

$script:Phase = "bereit"
$script:Nachsatz = ""
$script:HatPython = [bool]((Python-Pruefen $VPy) -or (Python-Finden))
Texte
# Nur für Tests: ohne Verknüpfungen/Autostart sofort installieren und schließen
if ($env:GTAHUB_SETUP_BILD) {        # README-Bild: Fenster zeichnen und gleich wieder zu
    if ($env:GTAHUB_SETUP_SPRACHE -eq "en") { $rEn.Checked = $true } else { $rDe.Checked = $true }
    $cAuto.Checked = $true
    # Immer dasselbe Bild, egal was an diesem PC schon da ist
    $script:HatPython = $script:HatVigem = $script:HatHid = $script:HatHinten = $false; $script:HidGeht = $true
    $cHinten.AutoCheck = $true; $cHinten.Checked = ($env:GTAHUB_SETUP_HINTEN -ne "0"); Texte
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
