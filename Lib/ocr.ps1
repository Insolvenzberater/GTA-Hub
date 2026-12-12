# Texterkennung für den GTA Hub (Lib\ocr.py): die in Windows eingebaute OCR (Windows.Media.Ocr).
# Läuft unsichtbar im Hintergrund: liest je Zeile einen Bildpfad von stdin und antwortet mit
# "OK <Text>" (Zeilen mit " | " getrennt) bzw. "FEHLER <Grund>". "ENDE" beendet.
[Console]::InputEncoding = [Text.Encoding]::UTF8
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Sag([string]$t) { [Console]::Out.WriteLine($t); [Console]::Out.Flush() }
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
    $null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
    $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
    function Warte($op, [Type]$typ) {
        $t = $asTask.MakeGenericMethod($typ).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new("de-DE"))
    if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
    if ($null -eq $engine) { Sag "FEHLER keine OCR-Sprache installiert"; exit 1 }
} catch { Sag ("FEHLER " + $_.Exception.Message); exit 1 }
Sag "BEREIT"
while ($true) {
    $z = [Console]::In.ReadLine()
    if ($null -eq $z -or $z -eq "ENDE") { break }
    $s = $null
    try {
        $f = Warte ([Windows.Storage.StorageFile]::GetFileFromPathAsync($z)) ([Windows.Storage.StorageFile])
        $s = Warte ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $d = Warte ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Warte ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $r = Warte ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        Sag ("OK " + (($r.Lines | ForEach-Object { $_.Text }) -join " | "))
    } catch {
        Sag ("FEHLER " + ($_.Exception.Message -replace "[\r\n]+", " "))
    } finally {
        if ($null -ne $s) { $s.Dispose() }
    }
}
