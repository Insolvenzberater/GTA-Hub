# Hintergrundsteuerung einrichten: ViGEmBus und HidHide, immer beide zusammen (1.5.14).
# Gemeinsam benutzt vom Setup (Lib\setup.ps1) und vom Hub (Lib\background.py). Braucht Adminrechte.
#
# ViGEmBus liegt beim Hub. HidHide kommt direkt von GitHub (nefarius/HidHide) und wird nur gestartet, wenn Prüfsumme und
# Signatur stimmen. Was schon da ist, bleibt unberührt.
#
# Sauber (1.5.15): Installiert werden nur die Treiber, ohne Verknüpfungen, ohne den Updater von HidHide (Datei liegt da, wird
# aber nicht eingerichtet) und ohne die Kopie des Installers in C:\ProgramData. Dazu wird er ausgepackt und das Paket darin
# mit einer Anpassung (Transform) installiert; das Paket selbst bleibt unverändert und signiert. Entfernen geht ganz normal
# über Windows → Installierte Apps. Darum liegen die Treiber auch nicht im Hub-Ordner: Wäre der weg, ginge das nicht mehr.
#
# Ausnahme: Gibt es am PC das Gerät „XBOX Synthetic Gamepad Bus“, legt HidHide es lahm (github.com/nefarius/HidHide, Issue 223).
# Dann bleibt HidHide weg.
#
# Stand für das Fenster: eine Zeile in -Stand: vigem | laden | pruefen | hidhide | fertig | neustart | fehler:<Grund>
param([string]$Stand = "", [string]$Protokoll = "", [switch]$NurLaden)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Url = "https://github.com/nefarius/HidHide/releases/download/v1.5.230.0/HidHide_1.5.230_x64.exe"
$Summe = "F4BBBCB82E6258641B887C74BC81C4C5F66E4AA811808DFC304347687B7605F6"
$Msi = Join-Path $PSScriptRoot "ViGEmBusSetup_x64.msi"

function Melde($t) {
    if ($Protokoll) { try { Add-Content -Path $Protokoll -Value ("[{0:HH:mm:ss}] Hintergrundsteuerung: {1}" -f (Get-Date), $t) -Encoding UTF8 } catch { } }
    if ($Stand) { try { [IO.File]::WriteAllText($Stand, $t, (New-Object Text.UTF8Encoding $false)) } catch { } } else { $t }
}
function Da($dienst) { Test-Path "HKLM:\SYSTEM\CurrentControlSet\Services\$dienst" }
function HidHide-Fehlt { -not (Da "HidHide") -and -not (Test-Path "HKLM:\SYSTEM\CurrentControlSet\Enum\SWD\SYNTHETICGAMEPADENUM") }
function Starte($exe, $argumente) {
    $p = Start-Process -FilePath $exe -ArgumentList $argumente -Wait -PassThru -WindowStyle Hidden
    if ($p.ExitCode -notin 0, 1641, 3010) { throw "$(Split-Path -Leaf $exe): $($p.ExitCode)" }
}

function Ruf($ding, $name, $werte, $art = "InvokeMethod") { $ding.GetType().InvokeMember($name, $art, $null, $ding, $werte) }
function Anpassung($msi, $mst) {
    # Unterschied zwischen dem Original und einer Kopie ohne Verknüpfungen und Updater
    $kopie = "$mst.msi"
    Copy-Item $msi $kopie
    $w = New-Object -ComObject WindowsInstaller.Installer
    $alt = Ruf $w "OpenDatabase" @($msi, 0)
    $neu = Ruf $w "OpenDatabase" @($kopie, 1)
    foreach ($sql in 'DELETE FROM `Shortcut`', "DELETE FROM ``InstallExecuteSequence`` WHERE ``Action``='RegisterUpdater'") {
        $v = Ruf $neu "OpenView" @($sql)
        [void](Ruf $v "Execute" $null)
        [void](Ruf $v "Close" $null)
    }
    [void](Ruf $neu "Commit" $null)
    if (-not (Ruf $neu "GenerateTransform" @($alt, $mst))) { throw "HidHide: Transform" }
    [void](Ruf $neu "CreateTransformSummaryInfo" @($alt, $mst, 0, 0))
    foreach ($x in $v, $neu, $alt, $w) { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($x) }
}

$ordner = $null
try {
    $neu = $false
    if (-not $NurLaden -and -not (Da "ViGEmBus")) {
        Melde "vigem"
        Starte "msiexec.exe" "/i `"$Msi`" /qn /norestart"
        $neu = $true
    }
    if ($NurLaden -or (HidHide-Fehlt)) {
        Melde "laden"
        $ordner = Join-Path $(if ($NurLaden) { $env:TEMP } else { Join-Path $env:SystemRoot "Temp" }) ("gta-hub-" + [guid]::NewGuid().ToString("N"))
        New-Item -ItemType Directory -Path $ordner | Out-Null
        $exe = Join-Path $ordner "HidHide_1.5.230_x64.exe"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $Url -OutFile $exe -UseBasicParsing
        Melde "pruefen"
        if ((Get-FileHash $exe -Algorithm SHA256).Hash -ne $Summe) { throw "HidHide: SHA256" }
        $s = Get-AuthenticodeSignature $exe
        if ($s.Status -ne "Valid" -or $s.SignerCertificate.Subject -notlike "CN=Nefarius Software Solutions*") { throw "HidHide: Signature" }
        New-Item -ItemType Directory -Path "$ordner\paket" | Out-Null      # muss es schon geben, sonst packt er nichts aus
        Starte $exe "/extract:`"$ordner\paket`" /exenoui"
        $paket = (Get-ChildItem "$ordner\paket" -Recurse -Filter "HidHide.msi" | Select-Object -First 1).FullName
        if (-not $paket) { throw "HidHide: MSI" }
        Anpassung $paket "$ordner\hub.mst"
        if (-not $NurLaden) {
            Melde "hidhide"
            Starte "msiexec.exe" "/i `"$paket`" TRANSFORMS=`"$ordner\hub.mst`" /qn /norestart"
            $neu = $true
        }
    }
    if (-not $NurLaden -and (-not (Da "ViGEmBus") -or (HidHide-Fehlt))) { throw "ViGEmBus / HidHide" }
    Melde $(if ($neu) { "neustart" } else { "fertig" })
    $code = 0
} catch {
    Melde ("fehler:" + $_.Exception.Message)
    $code = 1
} finally {
    if ($ordner) { Remove-Item -Recurse -Force $ordner -ErrorAction SilentlyContinue }
}
exit $code
