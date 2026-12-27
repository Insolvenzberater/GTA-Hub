# Hintergrundsteuerung einrichten: ViGEmBus und HidHide, immer beide zusammen (1.5.14).
# Gemeinsam benutzt vom Setup (Lib\setup.ps1) und vom Hub (Lib\background.py). Braucht Adminrechte.
#
# ViGEmBus liegt beim Hub. HidHide kommt direkt von GitHub (nefarius/HidHide) und wird nur gestartet, wenn Prüfsumme und
# Signatur stimmen. Was schon da ist, bleibt unberührt.
#
# Ausnahme: Gibt es am PC das Gerät „XBOX Synthetic Gamepad Bus“, legt HidHide es lahm (github.com/nefarius/HidHide, Issue 223).
# Dann bleibt HidHide weg.
#
# Stand für das Fenster: eine Zeile in -Stand: vigem | laden | hidhide | fertig | neustart | fehler:<Grund>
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
        if ((Get-FileHash $exe -Algorithm SHA256).Hash -ne $Summe) { throw "HidHide: SHA256" }
        $s = Get-AuthenticodeSignature $exe
        if ($s.Status -ne "Valid" -or $s.SignerCertificate.Subject -notlike "CN=Nefarius Software Solutions*") { throw "HidHide: Signature" }
        if (-not $NurLaden) {
            Melde "hidhide"
            Starte $exe "/exenoui /qn /norestart"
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
