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
    Untertitel = 'Dauert nur ein paar Minuten'
    Desktop    = 'Desktop-Verknüpfung'
    Autostart  = 'Mit Windows starten'
    Los        = 'Installieren'
    Starten    = 'GTA Hub starten'
    Schliessen = 'Schließen'
    Bereit     = 'Ein Klick, den Rest macht das Setup.'
    Hinten     = 'AFK im Hintergrund'
    Vorteil1   = 'GTA arbeitet unsichtbar weiter, du spielst nebenbei etwas anderes'
    Vorteil2   = 'Mit Maus und Tastatur oder mit deinem eigenen Xbox-Controller'
    Ohne       = 'Ohne das geht AFK auch, dann bleibt GTA im Vordergrund.'
    Skripte    = 'Gehört zu den Skripten. Die schaltest du später im Hub frei: Einstellungen → Hub.'
    LinkFehlt  = 'Eine Verknüpfung ließ sich nicht anlegen. Der Hub startet auch über GTA-Hub.pyw im Ordner.'
    ZPython    = 'Damit läuft der Hub'
    Pakete2    = 'Pakete für Python'
    ZPakete    = 'Oberfläche und Bilderkennung, nur im Hub-Ordner'
    Da         = 'schon da'
    Neu        = 'kommt dazu'
    Nicht      = 'nicht dabei'
    HVigem     = 'Installiere ViGEmBus …'
    HLaden     = 'Lade HidHide von GitHub …'
    HHid       = 'Installiere HidHide …'
    HNeustart  = 'Starte den PC vor dem ersten AFK im Hintergrund einmal neu.'
    HFehler    = 'AFK im Hintergrund ließ sich nicht einrichten. Der Hub bietet es beim ersten AFK nochmal an.'
    SuchePy    = 'Suche Python 3.12 …'
    LadePy     = 'Installiere Python 3.12, das kann 1–2 Minuten dauern …'
    KeinWinget = 'Python 3.12 fehlt und winget ist nicht da. Installiere Python 3.12 von python.org (Haken bei „Add to PATH“) und starte Setup.cmd erneut.'
    Venv       = 'Bereite den Hub-Ordner vor …'
    Pakete     = 'Installiere die Pakete, das dauert am längsten …'
    Pruefe     = 'Sehe nach, ob alles da ist …'
    Spracheint = 'Speichere die Sprache …'
    Links      = 'Lege die Verknüpfungen an …'
    Auto       = 'Richte den Autostart ein …'
    AutoAus    = 'Mit Windows starten klappt, fragt aber jedes Mal nach Adminrechten.'
    Fertig     = 'Du findest den Hub im Startmenü. Er fragt beim Start nach Adminrechten, die braucht er für die Tastensperre.'
    Fehler     = 'Fehler: {0} – Details: data\setup-log.txt'
    Titel      = 'Einrichtung'
    AutoInfo   = 'Startet unsichtbar im Tray. Windows fragt dafür einmal nach Adminrechten.'
    ExtraInfo  = 'Im Startmenü findest du den Hub immer.'
    Extras     = 'Extras'
    Erledigt   = 'fertig'
    Laeuft     = 'läuft …'
    Offen      = 'Du kannst nebenbei etwas anderes machen.'
    FertigTitel = 'Fertig, viel Spaß!'
    Hub        = 'GTA Hub'
    Wahl       = 'Nur wenn du willst'
    Ablauf     = 'DAS PASSIERT SCHRITT FÜR SCHRITT'
    S1         = 'Windows fragt nach'
    S1b        = 'Einmal Ja klicken, ohne Adminrechte lassen sich Treiber nicht installieren'
    S2         = 'ViGEmBus installieren'
    S2b        = 'Virtueller Controller, mit dem der Hub GTA steuert. Liegt dem Hub bei'
    S3         = 'HidHide herunterladen'
    S3b        = 'Direkt von GitHub, vom selben Hersteller (Nefarius)'
    S4         = 'Download prüfen'
    S4b        = 'Prüfsumme und Signatur müssen stimmen, sonst wird nichts installiert'
    S5         = 'HidHide installieren'
    S5b        = 'Versteckt ihn vor anderen Spielen, ohne Verknüpfungen und Updater'
    S6         = 'PC neu starten'
    S6b        = 'Machst du selbst, irgendwann vor dem ersten AFK im Hintergrund'
    Weg        = 'Wieder loswerden: Windows-Einstellungen → Installierte Apps, dort stehen beide.'
    HFrage     = 'Klick bei der Windows-Abfrage auf Ja …'
    HPruefen   = 'Prüfe den Download …'
  }
  en = @{
    Untertitel = 'Takes just a few minutes'
    Desktop    = 'Desktop shortcut'
    Autostart  = 'Start with Windows'
    Los        = 'Install'
    Starten    = 'Start GTA Hub'
    Schliessen = 'Close'
    Bereit     = 'One click, the setup does the rest.'
    Hinten     = 'AFK in the background'
    Vorteil1   = 'GTA keeps working invisibly while you play something else'
    Vorteil2   = 'With mouse and keyboard or with your own Xbox controller'
    Ohne       = 'AFK works without this too, GTA just stays in front.'
    Skripte    = 'Belongs to the scripts. You unlock those later in the hub: Settings → Hub.'
    LinkFehlt  = 'A shortcut could not be created. You can also start the hub with GTA-Hub.pyw in its folder.'
    ZPython    = 'Runs the hub'
    Pakete2    = 'Python packages'
    ZPakete    = 'Interface and image recognition, hub folder only'
    Da         = 'already there'
    Neu        = 'gets added'
    Nicht      = 'not included'
    HVigem     = 'Installing ViGEmBus …'
    HLaden     = 'Downloading HidHide from GitHub …'
    HHid       = 'Installing HidHide …'
    HNeustart  = 'Restart the PC once before your first AFK in the background.'
    HFehler    = 'AFK in the background could not be set up. The hub offers it again on your first AFK.'
    SuchePy    = 'Looking for Python 3.12 …'
    LadePy     = 'Installing Python 3.12, may take 1–2 minutes …'
    KeinWinget = 'Python 3.12 is missing and winget isn''t available. Install Python 3.12 from python.org (tick “Add to PATH”) and run Setup.cmd again.'
    Venv       = 'Preparing the hub folder …'
    Pakete     = 'Installing the packages, this takes longest …'
    Pruefe     = 'Making sure everything is there …'
    Spracheint = 'Saving the language …'
    Links      = 'Creating the shortcuts …'
    Auto       = 'Setting up autostart …'
    AutoAus    = 'Starting with Windows works, but asks for admin rights every time.'
    Fertig     = 'You find the hub in the Start menu. It asks for admin rights on start, it needs them for the input lock.'
    Fehler     = 'Error: {0} – Details: data\setup-log.txt'
    Titel      = 'Setup'
    AutoInfo   = 'Starts hidden in the tray. Windows asks for admin rights once.'
    ExtraInfo  = 'You always find the hub in the Start menu.'
    Extras     = 'Extras'
    Erledigt   = 'done'
    Laeuft     = 'working …'
    Offen      = 'Feel free to do something else meanwhile.'
    FertigTitel = 'Done, have fun!'
    Hub        = 'GTA Hub'
    Wahl       = 'Only if you want'
    Ablauf     = 'WHAT HAPPENS, STEP BY STEP'
    S1         = 'Windows asks you'
    S1b        = 'Click Yes once, drivers can only be installed with admin rights'
    S2         = 'Install ViGEmBus'
    S2b        = 'Virtual controller the hub uses to control GTA. Comes with the hub'
    S3         = 'Download HidHide'
    S3b        = 'Straight from GitHub, by the same maker (Nefarius)'
    S4         = 'Verify the download'
    S4b        = 'Checksum and signature must match, otherwise nothing gets installed'
    S5         = 'Install HidHide'
    S5b        = 'Hides it from other games, no shortcuts, no updater'
    S6         = 'Restart the PC'
    S6b        = 'You do this yourself, any time before your first AFK in the background'
    Weg        = 'To remove them: Windows Settings → Installed apps, both are listed there.'
    HFrage     = 'Click Yes when Windows asks …'
    HPruefen   = 'Verifying the download …'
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

# --- Fenster (1.5.17: Kacheln, Auswahlkarten und Verlaufs-Knopf wie im Hub) ----------------------------------------
# Alles auf eine Fläche gemalt und mit $K auf die Bildschirm-Skalierung vergrößert, damit es überall scharf ist.
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public static class HubFenster {
    [DllImport("user32.dll")] public static extern bool ReleaseCapture();
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l);
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr h, int a, ref int v, int s);
    public static void Ziehen(IntPtr h) { ReleaseCapture(); SendMessage(h, 0xA1, (IntPtr)2, IntPtr.Zero); }
    public static void Rund(IntPtr h) { int v = 2; try { DwmSetWindowAttribute(h, 33, ref v, 4); } catch { } }
}
public class Flaeche : System.Windows.Forms.Panel {
    public Flaeche() { DoubleBuffered = true; ResizeRedraw = true; }
}
"@
[void][HubFenster]::SetProcessDPIAware()
# AFK im Hintergrund steht immer da, eingeschaltet wird es nur auf Wunsch (1.7.0). Die Skripte selbst bleiben bei neuen
# Nutzern ausgeblendet, bis sie sie im Hub freischalten (Lib/unlock.py) - darauf weist das Setup hin.
$iniDa = Join-Path $Daten "hub.ini"
$SkripteFrei = -not $env:GTAHUB_SETUP_BILD -and (Test-Path $iniDa) -and [bool](Select-String -Path $iniDa -Pattern "^\s*Frei\s*=\s*1" -ErrorAction SilentlyContinue)
$BREIT = 680; $HOCH = 704
$K = 1.0
if ($env:GTAHUB_SETUP_SKALA) { $K = [double]::Parse($env:GTAHUB_SETUP_SKALA, [Globalization.CultureInfo]::InvariantCulture) }
elseif (-not $env:GTAHUB_SETUP_BILD) {
    $g0 = [System.Drawing.Graphics]::FromHwnd([IntPtr]::Zero); $K = $g0.DpiX / 96.0; $g0.Dispose()
    $platz = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
    $K = [Math]::Max(0.75, [Math]::Min($K, [Math]::Min($platz.Width / ($BREIT + 20), $platz.Height / ($HOCH + 20))))
}
function Farbe($r, $g, $b, $a = 255) { [System.Drawing.Color]::FromArgb($a, $r, $g, $b) }
$MINT = Farbe 110 231 160; $TUERKIS = Farbe 34 211 238; $TXT = Farbe 236 241 239; $DIM = Farbe 150 164 158
$ROT = Farbe 252 165 165; $LEISE = Farbe 104 116 111
$f = New-Object System.Windows.Forms.Form
$f.AutoScaleMode = "None"; $f.Text = "GTA Hub Setup"
$f.ClientSize = New-Object System.Drawing.Size([int]($BREIT * $K), [int]($HOCH * $K))
$f.FormBorderStyle = "None"; $f.StartPosition = "CenterScreen"; $f.BackColor = [System.Drawing.Color]::Black; $f.KeyPreview = $true
if (Test-Path $Ico) { $f.Icon = New-Object System.Drawing.Icon($Ico) }
$f.Add_HandleCreated({ [HubFenster]::Rund($f.Handle) })
$bild = New-Object Flaeche; $bild.Dock = "Fill"; $bild.BackColor = [System.Drawing.Color]::Black; $f.Controls.Add($bild)
$Png = Join-Path $PSScriptRoot "GTA-Hub.png"
$LogoBild = if (Test-Path $Png) { [System.Drawing.Image]::FromStream((New-Object System.IO.MemoryStream(, [System.IO.File]::ReadAllBytes($Png)))) }

# Was gewählt ist und was schon da ist
function Dienst-Da($n) { Test-Path "HKLM:\SYSTEM\CurrentControlSet\Services\$n" }
$script:HatVigem = Dienst-Da "ViGEmBus"; $script:HatHid = Dienst-Da "HidHide"
$script:HidGeht = $script:HatHid -or -not (Test-Path "HKLM:\SYSTEM\CurrentControlSet\Enum\SWD\SYNTHETICGAMEPADENUM")
$script:HatHinten = $script:HatVigem -and ($script:HatHid -or -not $script:HidGeht)
$script:Hinten = $script:HatHinten; $script:Desktop = $true; $script:Autostart = $false
$script:Prozent = 0; $script:Status = ""; $script:Gerade = ""; $script:Erledigt = @(); $script:Nachsaetze = @()
$script:Maus = ""; $script:Fokus = ""; $script:Orte = [ordered]@{}; $script:Licht = 0.0

# --- Zeichnen ---
$Schriften = @{}
function Schrift($gr, $fett = 0) {
    $s = "$gr/$fett"
    if (-not $Schriften[$s]) {
        $name = if ($fett -eq 1) { "Segoe UI Semibold" } elseif ($fett -eq 3) { "Segoe MDL2 Assets" } else { "Segoe UI" }
        $art = if ($fett -eq 2) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
        $Schriften[$s] = New-Object System.Drawing.Font($name, [single]$gr, $art, [System.Drawing.GraphicsUnit]::Pixel)
    }
    $Schriften[$s]
}
function Feld($x, $y, $w, $h) { New-Object System.Drawing.RectangleF([single]$x, [single]$y, [single]$w, [single]$h) }
function Gerundet($r, $rad) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath; $d = [single]([Math]::Min($rad * 2, [Math]::Min($r.Width, $r.Height)))
    $p.AddArc($r.X, $r.Y, $d, $d, 180, 90); $p.AddArc($r.Right - $d, $r.Y, $d, $d, 270, 90)
    $p.AddArc($r.Right - $d, $r.Bottom - $d, $d, $d, 0, 90); $p.AddArc($r.X, $r.Bottom - $d, $d, $d, 90, 90)
    $p.CloseFigure(); return $p
}
function Verlauf($r, $a, $b, $winkel = 20) { New-Object System.Drawing.Drawing2D.LinearGradientBrush((Feld ($r.X - 1) ($r.Y - 1) ($r.Width + 2) ($r.Height + 2)), $a, $b, [single]$winkel) }
function Kachel($g, $r, $rad, $fuell, $rand, $dick = 1.2) {
    $p = Gerundet $r $rad
    if ($fuell) { $g.FillPath($fuell, $p) }
    if ($rand) { $s = New-Object System.Drawing.Pen($rand, [single]$dick); $g.DrawPath($s, $p); $s.Dispose() }
    $p.Dispose()
}
function Pinsel($farbe) { New-Object System.Drawing.SolidBrush($farbe) }
function Breite($g, $text, $schrift) { $g.MeasureString($text, $schrift, 2000, [System.Drawing.StringFormat]::GenericTypographic).Width }
function Schreib($g, $text, $schrift, $farbe, $x, $y, $w = 600, $h = 60, $lage = "Near") {
    $sf = New-Object System.Drawing.StringFormat([System.Drawing.StringFormat]::GenericTypographic); $sf.Alignment = $lage
    $b = if ($farbe -is [System.Drawing.Brush]) { $farbe } else { Pinsel $farbe }
    $g.DrawString($text, $schrift, $b, (Feld $x $y $w $h), $sf); $sf.Dispose()
}
function Ort($id, $r) { $script:Orte[$id] = $r; ($script:Maus -eq $id) -or ($script:Fokus -eq $id) }

function Schalter($g, $id, $x, $y, $an) {
    $r = Feld $x $y 46 24; $h = if (Frei) { Ort $id (Feld 24 290 632 104) } else { $false }      # die ganze Kopfzeile schaltet
    if ($an) { Kachel $g $r 12 (Verlauf $r $MINT $TUERKIS 0) $null } else { Kachel $g $r 12 (Pinsel (Farbe 255 255 255 $(if ($h) { 34 } else { 18 }))) (Pinsel (Farbe 255 255 255 70)) 1 }
    $g.FillEllipse((Pinsel $(if ($an) { Farbe 6 24 20 } else { $DIM })), (Feld $(if ($an) { $x + 25 } else { $x + 4 }) ($y + 4) 16 16))
}
# Was beim Hintergrundmodus nacheinander passiert. Kürzel = Stand aus background_setup.ps1, „da“ = schon erledigt
function Hintergrund-Schritte {
    $alle = @(@("frage", "S1", $script:HatHinten), @("vigem", "S2", $script:HatVigem))
    if ($script:HidGeht) { $alle += @(@("laden", "S3", $script:HatHid), @("pruefen", "S4", $script:HatHid), @("hidhide", "S5", $script:HatHid)) }
    $alle + , @("neustart", "S6", $script:HatHinten)
}
function Haekchen($g, $x, $y, $farbe) {
    $s = New-Object System.Drawing.Pen($farbe, 1.9); $s.StartCap = $s.EndCap = "Round"; $s.LineJoin = "Round"
    $g.DrawLines($s, [System.Drawing.PointF[]]@((New-Object System.Drawing.PointF($x, ($y + 3.1))), (New-Object System.Drawing.PointF(($x + 2.7), ($y + 5.8))), (New-Object System.Drawing.PointF(($x + 7.5), $y)))); $s.Dispose()
}
function Hintergrund-Malen($g) {
    $an = $script:Hinten; $r = Feld 24 290 632 304
    Kachel $g $r 14 (Verlauf $r (Farbe 20 34 46 $(if ($an) { 255 } else { 130 })) (Farbe 14 18 26) 35) $(if ($an) { Verlauf $r $TUERKIS (Farbe 59 130 246) 35 } else { Pinsel (Farbe 255 255 255 45) }) 1.4
    $i = Feld 44 305 38 38
    Kachel $g $i 9 (Pinsel (Farbe 34 211 238 $(if ($an) { 46 } else { 14 }))) (Pinsel (Farbe 34 211 238 $(if ($an) { 110 } else { 45 }))) 1
    Schreib $g ([string][char]0xE708) (Schrift 18 3) $(if ($an) { $TUERKIS } else { $DIM }) 44 315 38 24 "Center"
    Schreib $g (tx "Hinten") (Schrift 15 2) $TXT 94 302
    $x = 94 + (Breite $g (tx "Hinten") (Schrift 15 2)) + 12; $wort = tx $(if ($script:HatHinten) { "Da" } else { "Wahl" })
    $w = (Breite $g $wort (Schrift 11 1)) + 18; $m = Feld $x 303 $w 19
    Kachel $g $m 9.5 (Pinsel (Farbe 34 211 238 24)) (Pinsel (Farbe 34 211 238 110)) 1; Schreib $g $wort (Schrift 11 1) $TUERKIS $x 305 $w 16 "Center"
    $y = 327
    foreach ($s in "Vorteil1", "Vorteil2") { Haekchen $g 95 ($y + 5) $(if ($an) { $MINT } else { $DIM }); Schreib $g (tx $s) (Schrift 12.5) $(if ($an) { $TXT } else { $DIM }) 112 $y 470 18; $y += 20 }
    Schreib $g (tx $(if ($SkripteFrei) { "Ohne" } else { "Skripte" })) (Schrift 11.5) $DIM 112 ($y + 1) 470 18
    if (-not $script:HatHinten) { Schalter $g "hinten" 590 312 $an }
    Schreib $g (tx "Ablauf") (Schrift 11 1) $DIM 44 401
    $y = 422; $n = 0
    foreach ($s in (Hintergrund-Schritte)) {
        $n++; $fertig = $s[2] -or ($script:Erledigt -contains $s[0]); $jetzt = $script:Gerade -eq $s[0]
        $hell = $an -or $fertig; $kr = Feld 44 $y 20 20
        $g.FillEllipse((Pinsel (Farbe 34 211 238 $(if ($jetzt) { 90 } elseif ($hell) { 34 } else { 8 }))), $kr)
        $g.DrawEllipse((New-Object System.Drawing.Pen($(if ($fertig) { $MINT } elseif ($hell) { $TUERKIS } else { $LEISE }), 1.2)), $kr)
        if ($fertig) { Haekchen $g 50.2 ($y + 7) $MINT } else { Schreib $g "$n" (Schrift 11 2) $(if ($hell) { $TXT } else { $LEISE }) 44 ($y + 3) 20 16 "Center" }
        Schreib $g (tx $s[1]) (Schrift 12.5 1) $(if ($jetzt) { $TUERKIS } elseif ($hell) { $TXT } else { $LEISE }) 74 ($y + 1) 180 18
        Schreib $g (tx ($s[1] + "b")) (Schrift 11.5) $(if ($hell) { $DIM } else { $LEISE }) 236 ($y + 2) 404 18
        $y += 24
    }
    Schreib $g (tx "Weg") (Schrift 11.5) $LEISE 44 571 590 18
}
function Programm($g, $id, $x, $y, $name, $zweck, $da, $dabei) {
    $stand, $farbe = if ($script:Erledigt -contains $id) { "Erledigt", $MINT } elseif ($da) { "Da", $MINT } elseif ($script:Gerade -eq $id) { "Laeuft", $TUERKIS } `
                 elseif ($dabei) { "Neu", $TUERKIS } else { "Nicht", $LEISE }
    $hell = $stand -ne "Nicht"
    Schreib $g $name (Schrift 13 1) $(if ($hell) { $TXT } else { $LEISE }) $x $y 180 20
    Schreib $g $zweck (Schrift 11.5) $(if ($hell) { $DIM } else { $LEISE }) $x ($y + 19) 288 18
    $wort = tx $stand; $w = (Breite $g $wort (Schrift 11 1)) + 18; $r = Feld ($x + 288 - $w) ($y - 1) $w 19
    Kachel $g $r 9.5 (Pinsel ([System.Drawing.Color]::FromArgb($(if ($hell) { 28 } else { 8 }), $farbe))) (Pinsel ([System.Drawing.Color]::FromArgb($(if ($hell) { 120 } else { 45 }), $farbe))) 1
    Schreib $g $wort (Schrift 11 1) $farbe $r.X ($y + 1) $w 16 "Center"
}
function Pille($g, $id, $x, $y, $text, $an) {                # Ankreuzpille, so breit wie ihr Text
    $w = (Breite $g $text (Schrift 12.5 1)) + 48; $r = Feld $x $y $w 30; $h = if (Frei) { Ort $id $r } else { $false }
    if ($an) { Kachel $g $r 15 (Pinsel (Farbe 110 231 160 $(if ($h) { 46 } else { 30 }))) (Verlauf $r $MINT $TUERKIS) 1.2 }
    else { Kachel $g $r 15 (Pinsel (Farbe 255 255 255 $(if ($h) { 20 } else { 8 }))) (Pinsel (Farbe 255 255 255 $(if ($h) { 80 } else { 40 }))) 1 }
    $q = Feld ($x + 12) ($y + 8) 14 14
    if ($an) {
        Kachel $g $q 4 (Verlauf $q $MINT $TUERKIS) $null
        Haekchen $g ($x + 15.3) ($y + 12.2) (Farbe 6 24 20)
    } else { Kachel $g $q 4 $null (Pinsel $LEISE) 1.2 }
    Schreib $g $text (Schrift 12.5 1) $(if ($an) { $TXT } else { $DIM }) ($x + 34) ($y + 6) $w 20
    return $w
}
function Frei { $script:Phase -eq "bereit" }

function Malen($g) {
    $g.ScaleTransform([single]$K, [single]$K); $g.SmoothingMode = "AntiAlias"; $g.TextRenderingHint = "AntiAlias"      # ohne GridFit: gleichmäßige Abstände
    $g.InterpolationMode = "HighQualityBicubic"; $script:Orte.Clear()
    $alles = Feld 0.8 0.8 ($BREIT - 1.6) ($HOCH - 1.6)
    Kachel $g $alles 8 (Verlauf $alles (Farbe 4 9 8) (Farbe 0 0 0) 60) (Verlauf $alles (Farbe 110 231 160 200) (Farbe 34 211 238 160) 60) 1.4
    # – und ✕ wie im Hub
    foreach ($o in @(@("mini", ($BREIT - 92), [string][char]0xE921), @("zu", ($BREIT - 46), [string][char]0xE8BB))) {
        $h = Ort $o[0] (Feld $o[1] 1 45 30)
        if ($h) { $g.FillRectangle((Pinsel $(if ($o[0] -eq "zu") { Farbe 159 43 51 } else { Farbe 255 255 255 24 })), (Feld $o[1] 2 44 28)) }
        Schreib $g $o[2] (Schrift 10 3) $(if ($h) { $TXT } else { $DIM }) $o[1] 11 45 16 "Center"
    }
    # Banner, Überschrift, Sprache
    $r = Feld 24 26 160 52; Kachel $g $r 13 (Verlauf $r (Farbe 22 58 46) (Farbe 10 44 56) 15) (Verlauf $r $MINT $TUERKIS) 1.5
    if ($LogoBild) { $g.DrawImage($LogoBild, (Feld 32 33 38 38)) }
    Schreib $g "GTA" (Schrift 18 2) $TXT 82 40
    $gx = 82 + (Breite $g "GTA" (Schrift 18 2)) + 6; $hr = Feld $gx 40 42 24
    Schreib $g "HUB" (Schrift 18 2) (Verlauf $hr $MINT $TUERKIS 0) $gx 40
    $r = Feld 206 31 4 42; Kachel $g $r 2 (Verlauf $r $MINT $TUERKIS 90) $null
    Schreib $g (tx "Titel") (Schrift 21 2) $TXT 222 26
    Schreib $g (tx "Untertitel") (Schrift 12.5) $DIM 222 55
    $x = $BREIT - 24 - 84
    foreach ($s in "de", "en") {
        $r = Feld $x 46 38 26; $h = if ($script:Phase -ne "laeuft") { Ort $s $r } else { $false }; $an = $script:L -eq $s
        Kachel $g $r 9 (Pinsel (Farbe 110 231 160 $(if ($an) { 40 } elseif ($h) { 20 } else { 6 }))) $(if ($an) { Verlauf $r $MINT $TUERKIS } else { Pinsel (Farbe 255 255 255 40) }) 1.2
        Schreib $g $s.ToUpper() (Schrift 12 1) $(if ($an) { $MINT } else { $DIM }) $x 50 38 18 "Center"; $x += 46
    }
    # Oben der Hub selbst
    $r = Feld 24 96 632 180; Kachel $g $r 14 (Verlauf $r (Farbe 28 40 38) (Farbe 16 20 26) 35) (Verlauf $r (Farbe 110 231 160 210) (Farbe 34 211 238 190) 35) 1.4
    Schreib $g (tx "Hub") (Schrift 15 2) $TXT 44 110
    Programm $g "python" 44 142 "Python 3.12" (tx "ZPython") $script:HatPython $true
    Programm $g "pakete" 346 142 (tx "Pakete2") (tx "ZPakete") $false $true
    $g.DrawLine((New-Object System.Drawing.Pen((Farbe 255 255 255 22), 1)), [single]44, [single]192, [single]636, [single]192)
    Schreib $g (tx "Extras") (Schrift 13 1) $TXT 44 210
    $x = 104; $x += (Pille $g "desktop" $x 204 (tx "Desktop") $script:Desktop) + 8
    [void](Pille $g "auto" $x 204 (tx "Autostart") $script:Autostart)
    Schreib $g (tx $(if ($script:Autostart) { "AutoInfo" } else { "ExtraInfo" })) (Schrift 11.5) $DIM 104 243
    # Darunter, abgesetzt: der Hintergrundmodus
    Hintergrund-Malen $g
    # Unten: Knopf, beim Installieren der Fortschritt
    if ($script:Phase -eq "laeuft") {
        Schreib $g $script:Status (Schrift 13 1) $TXT 26 624 560 20
        Schreib $g "$($script:Prozent) %" (Schrift 13 1) $MINT 556 624 98 20 "Far"
        $r = Feld 24 652 632 10; Kachel $g $r 5 (Pinsel (Farbe 255 255 255 18)) $null
        $r = Feld 24 652 ([Math]::Max(10, 632 * $script:Prozent / 100)) 10; Kachel $g $r 5 (Verlauf (Feld 24 652 632 10) $MINT $TUERKIS 0) $null
        $lx = 24 + ($r.Width + 60) * $script:Licht - 60          # Licht läuft durch: man sieht, dass es arbeitet
        $c = $g.Clip; $p = Gerundet $r 5; $g.SetClip($p, "Intersect")
        $lr = Feld $lx 652 60 10; $lb = Verlauf $lr (Farbe 255 255 255 0) (Farbe 255 255 255 120) 0; $lb.SetBlendTriangularShape(0.5)
        $g.FillRectangle($lb, $lr); $g.Clip = $c
        Schreib $g (tx "Offen") (Schrift 11.5) $DIM 26 671
    } else {
        $wort = tx $(switch ($script:Phase) { "bereit" { "Los" } "fertig" { "Starten" } default { "Schliessen" } })
        $w = (Breite $g $wort (Schrift 15 2)) + 52; $r = Feld 24 626 $w 48; $h = Ort "haupt" $r
        if ($script:Phase -eq "fehler") { Kachel $g $r 11 (Pinsel (Farbe 255 255 255 $(if ($h) { 26 } else { 12 }))) (Pinsel (Farbe 255 255 255 80)) }
        else { Kachel $g $r 11 (Verlauf $r $(if ($h) { Farbe 140 243 184 } else { $MINT }) $(if ($h) { Farbe 80 224 246 } else { $TUERKIS }) 10) $null }
        Schreib $g $wort (Schrift 15 2) $(if ($script:Phase -eq "fehler") { $TXT } else { Farbe 5 22 18 }) 24 639 $w 24 "Center"
        $tx2 = 24 + $w + 18; $tw = $BREIT - 24 - $tx2
        if ($script:Phase -eq "bereit") { Schreib $g (tx "Bereit") (Schrift 12.5) $DIM $tx2 641 $tw 40 }
        elseif ($script:Phase -eq "fertig") {
            Schreib $g (tx "FertigTitel") (Schrift 14 2) $MINT $tx2 $(if ($script:Nachsaetze) { 614 } else { 628 }) $tw 20
            Schreib $g ((@("Fertig") + $script:Nachsaetze | ForEach-Object { tx $_ }) -join "`n") (Schrift 12) $DIM $tx2 $(if ($script:Nachsaetze) { 634 } else { 648 }) $tw 66
        } else { Schreib $g $script:Status (Schrift 12.5) $ROT $tx2 624 $tw 70 }
    }
}
$bild.Add_Paint({ param($s, $e) Malen $e.Graphics })

function Bei($e) {
    foreach ($id in $script:Orte.Keys) { if ($script:Orte[$id].Contains([single]($e.X / $K), [single]($e.Y / $K))) { return $id } }
    return ""
}
$bild.Add_MouseMove({ param($s, $e)
    $id = Bei $e
    if ($id -ne $script:Maus) { $script:Maus = $id; $script:Fokus = ""; $bild.Cursor = $(if ($id) { "Hand" } else { "Default" }); $bild.Invalidate() } })
$bild.Add_MouseLeave({ if ($script:Maus) { $script:Maus = ""; $bild.Invalidate() } })
$bild.Add_MouseDown({ param($s, $e) if ($e.Button -eq "Left" -and $e.Y / $K -lt 90 -and -not (Bei $e)) { [HubFenster]::Ziehen($f.Handle) } })
$bild.Add_MouseClick({ param($s, $e) if ($e.Button -eq "Left") { Klick (Bei $e) } })
$f.Add_KeyDown({ param($s, $e)                                # Tab wechselt, Leertaste wählt, Enter ist der große Knopf
    if ($e.KeyCode -eq "Enter") { Klick $(if ($script:Fokus) { $script:Fokus } else { "haupt" }) }
    elseif ($e.KeyCode -eq "Space" -and $script:Fokus) { Klick $script:Fokus }
})
$f.Add_PreviewKeyDown({ param($s, $e) if ($e.KeyCode -eq "Tab") { $e.IsInputKey = $true
    $ids = @($script:Orte.Keys | Where-Object { $_ -notin "mini", "zu" }); if ($ids) {
        $n = [array]::IndexOf($ids, $script:Fokus) + $(if ($e.Shift) { -1 } else { 1 }); $script:Fokus = $ids[($n + $ids.Count) % $ids.Count]; $bild.Invalidate() } } })

function Klick($id) {
    switch ($id) {
        "zu"      { $f.Close(); return }
        "mini"    { $f.WindowState = "Minimized"; return }
        "de"      { if ($script:Phase -ne "laeuft") { $script:L = "de" } }
        "en"      { if ($script:Phase -ne "laeuft") { $script:L = "en" } }
        "hinten"  { if (Frei) { $script:Hinten = -not $script:Hinten } }
        "desktop" { if (Frei) { $script:Desktop = -not $script:Desktop } }
        "auto"    { if (Frei) { $script:Autostart = -not $script:Autostart } }
        "haupt"   { if ($script:Phase -ne "laeuft") { Hauptknopf } }
    }
    $bild.Invalidate()
}

function Schritt($text, $prozent, $programm = "") {
    if ($script:Gerade -and $script:Gerade -ne $programm) { $script:Erledigt += $script:Gerade }
    $script:Gerade = $programm; $script:Status = $text; $script:Prozent = [Math]::Min(100, $prozent)
    Protokoll $text; Weiterlaufen
}
function Weiterlaufen {                                      # Fenster bleibt beim Installieren bedienbar, das Licht läuft
    $script:Licht = ([Environment]::TickCount % 1600) / 1600.0
    $bild.Invalidate((New-Object System.Drawing.Rectangle([int](20 * $K), [int](90 * $K), [int](640 * $K), [int](605 * $K))))
    [System.Windows.Forms.Application]::DoEvents()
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
    while (-not $p.HasExited) { Weiterlaufen; Start-Sleep -Milliseconds 40 }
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

function Verknuepfung($datei, $zusatz = "") {                # über den Hub: geht mit jedem Benutzernamen, danach nachgesehen
    $ok = (Ausfuehren $VPy (@("-m", "Lib.shortcut", $datei) + @($zusatz | Where-Object { $_ }))) -eq 0 -and (Test-Path -LiteralPath $datei)
    Protokoll "Verknüpfung ${datei}: $ok"
    if (-not $ok -and $script:Nachsaetze -notcontains "LinkFehlt") { $script:Nachsaetze += "LinkFehlt" }
}

function Hintergrund-Einrichten {
    Schritt (tx "HFrage") 92 "frage"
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
switch ($stand) {
                    "vigem"   { Schritt (tx "HVigem") 93 "vigem" }
                    "laden"   { Schritt (tx "HLaden") 95 "laden" }
                    "pruefen" { Schritt (tx "HPruefen") 97 "pruefen" }
                    "hidhide" { Schritt (tx "HHid") 98 "hidhide" }
                }
            }
            Weiterlaufen; Start-Sleep -Milliseconds 40
        } while (-not $aus)
    } catch { Protokoll ("Hintergrundsteuerung: " + $_) }          # Rückfrage von Windows abgelehnt
    finally { Remove-Item $datei -Force -ErrorAction SilentlyContinue }
    $script:HatVigem = Dienst-Da "ViGEmBus"; $script:HatHid = Dienst-Da "HidHide"
    if ($stand -in "neustart", "fertig" -and $script:Gerade) { $script:Erledigt += $script:Gerade }
    $script:Gerade = ""                      # ob sie da sind, steht jetzt fest – nicht einfach „fertig“ behaupten
    if ($stand -in "neustart", "fertig") { $script:Nachsaetze += "HNeustart" } else { $script:Nachsaetze += "HFehler" }
}

function Installieren {
    $script:Phase = "laeuft"; $script:Maus = $script:Fokus = ""; $bild.Cursor = "Default"; $bild.Invalidate()
    Protokoll "=== Setup $(Get-Date -Format 'yyyy-MM-dd HH:mm') ($script:L) ==="

    # 1. Python
    Schritt (tx "SuchePy") 5 "python"
    $py = $null
    if (-not (Python-Pruefen $VPy)) {
        $py = Python-Finden
        if (-not $py) {
            if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw (tx "KeinWinget") }
            Schritt (tx "LadePy") 10 "python"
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
    Schritt (tx "Pakete") 35 "pakete"
    $null = Ausfuehren $VPy @("-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip")
    Schritt (tx "Pakete") 45 "pakete"
    if ((Ausfuehren $VPy @("-m", "pip", "install", "--disable-pip-version-check", "-r", (Join-Path $Root "requirements.txt"))) -ne 0) {
        throw "pip install"
    }
    Schritt (tx "Pruefe") 80 "pakete"
    if ((Ausfuehren $VPy @("-c", "import PySide6.QtWidgets, numpy, cv2, psutil, pycaw, comtypes")) -ne 0) { throw "import" }

    # 3. Sprache + Verknüpfungen
    Schritt (tx "Spracheint") 86
    $code = "import sys; sys.path.insert(0, r'$Root'); from Lib import language; language.setzen('$script:L')"
    if ((Ausfuehren $VPy @("-c", $code)) -ne 0) { throw "hub.ini" }
    Schritt (tx "Links") 88
    $start = Join-Path ([Environment]::GetFolderPath("Programs")) "GTA Hub.lnk"
    Verknuepfung (Join-Path $Root "GTA Hub.lnk")                 # auch im Hub-Ordner, mit Logo
    if (-not $script:Test) {
        Verknuepfung $start
        if ($script:Desktop) { Verknuepfung (Join-Path ([Environment]::GetFolderPath("Desktop")) "GTA Hub.lnk") }
    }

    # 4. Autostart: Aufgabe mit höchsten Rechten -> keine UAC-Rückfrage bei jeder Anmeldung
    if ($script:Autostart) {
        Schritt (tx "Auto") 91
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
            Verknuepfung (Join-Path ([Environment]::GetFolderPath("Startup")) "GTA Hub.lnk") "/hintergrund"
            $script:Nachsaetze += "AutoAus"
        }
    }

    # 5. Hintergrundsteuerung: klappt sie nicht, ist der Hub trotzdem fertig eingerichtet
    if ($script:Hinten -and -not $script:HatHinten -and -not $script:Test) { Hintergrund-Einrichten }

    $script:Prozent = 100; $script:Phase = "fertig"; $bild.Invalidate()
    Protokoll "fertig"
}

function Hauptknopf {
    if ($script:Phase -eq "fertig") {
        Start-Process -FilePath $VPyw -ArgumentList "`"$Pyw`"" -WorkingDirectory $Root
        $f.Close(); return
    }
    if ($script:Phase -eq "fehler") { $f.Close(); return }
    try { Installieren }
    catch {
        Protokoll ("FEHLER: " + $_)
        $script:Status = (tx "Fehler") -f $_.Exception.Message
        $script:Phase = "fehler"; $script:Gerade = ""; $bild.Invalidate()
    }
}

$script:Phase = "bereit"
$script:HatPython = [bool]((Python-Pruefen $VPy) -or (Python-Finden))
if ($env:GTAHUB_SETUP_BILD) {        # README-Bild und Tests: Fenster zeichnen und gleich wieder zu, ohne es zu zeigen
    $script:L = $(if ($env:GTAHUB_SETUP_SPRACHE -eq "en") { "en" } else { "de" })
    # Immer dasselbe Bild, egal was an diesem PC schon da ist
    $script:HatPython = $script:HatVigem = $script:HatHid = $script:HatHinten = $false; $script:HidGeht = $true
    $script:Autostart = $true; $script:Hinten = ($env:GTAHUB_SETUP_HINTEN -ne "0")
    switch ($env:GTAHUB_SETUP_PHASE) {
        "laeuft" { $script:Phase = "laeuft"; $script:Erledigt = "python", "pakete", "frage", "vigem"; $script:Gerade = "laden"; $script:Status = tx "HLaden"; $script:Prozent = 95; $script:Licht = 0.6 }
        "fertig" { $script:Phase = "fertig"; $script:Erledigt = "python", "pakete", "frage", "vigem", "laden", "pruefen", "hidhide"; $script:Nachsaetze = @("HNeustart") }
        "fehler" { $script:Phase = "fehler"; $script:Status = tx "KeinWinget" }
        "da"     { $script:HatPython = $script:HatVigem = $script:HatHid = $script:HatHinten = $true; $script:Autostart = $false }
    }
    $b = New-Object System.Drawing.Bitmap($f.ClientSize.Width, $f.ClientSize.Height); $g = [System.Drawing.Graphics]::FromImage($b)
    Malen $g; $g.Dispose(); $b.Save($env:GTAHUB_SETUP_BILD, [System.Drawing.Imaging.ImageFormat]::Png); exit
}
# Nur für Tests: ohne Verknüpfungen/Autostart installieren, ohne das Fenster zu zeigen
if ($env:GTAHUB_SETUP_TEST -eq "1") { $script:Test = $true
    try { Installieren; Protokoll "TEST OK" } catch { Protokoll ("TEST FEHLER: " + $_) }; exit }
[void]$f.ShowDialog()
