# Texterkennung für den GTA Hub (Lib\ocr.py): die in Windows eingebaute OCR (Windows.Media.Ocr).
# Läuft unsichtbar im Hintergrund: liest je Zeile einen Bildpfad von stdin und antwortet mit
# "OK <Text>" (Zeilen mit " | " getrennt) bzw. "FEHLER <Grund>". "ENDE" beendet.
# "POS <Pfad>" antwortet mit "OK <JSON>": je Zeile Text + Rechteck [x, y, b, h] in Bildpixeln.
[Console]::InputEncoding = [Text.Encoding]::UTF8
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Sag([string]$t) { [Console]::Out.WriteLine($t); [Console]::Out.Flush() }
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
    $null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
    $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
    function Warte($op, [Type]$typ) {
        $t = $asTask.MakeGenericMethod($typ).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
    # Deutsch zuerst (liest auch Englisch und kennt Umlaute), sonst Englisch, sonst was da ist: Fuer ein englisches GTA reicht das
    $engine = $null
    foreach ($l in "de-DE", "en-US", "en-GB") {
        if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($l)) }
    }
    if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
    if ($null -eq $engine) { Sag "FEHLER keine OCR-Sprache installiert"; exit 1 }
} catch { Sag ("FEHLER " + $_.Exception.Message); exit 1 }
Sag "BEREIT"
while ($true) {
    $z = [Console]::In.ReadLine()
    if ($null -eq $z -or $z -eq "ENDE") { break }
    $s = $null
    $pos = $z.StartsWith("POS ")
    if ($pos) { $z = $z.Substring(4) }
    try {
        # Bild erst in den Speicher lesen – die Datei ist danach sofort wieder frei (StorageFile hielt sie offen)
        $s = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream(
            [System.IO.MemoryStream]::new([System.IO.File]::ReadAllBytes($z)))
        $d = Warte ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bmp = Warte ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $r = Warte ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
        if ($pos) {
            $zeilen = @(foreach ($l in $r.Lines) {
                $x1 = 1e9; $y1 = 1e9; $x2 = 0; $y2 = 0
                foreach ($w in $l.Words) { $b = $w.BoundingRect
                    $x1 = [Math]::Min($x1, $b.X); $y1 = [Math]::Min($y1, $b.Y)
                    $x2 = [Math]::Max($x2, $b.X + $b.Width); $y2 = [Math]::Max($y2, $b.Y + $b.Height) }
                @{ t = $l.Text; r = @([int]$x1, [int]$y1, [int]($x2 - $x1), [int]($y2 - $y1)) } })
            Sag ("OK " + (ConvertTo-Json -InputObject $zeilen -Compress -Depth 4))
        } else {
            Sag ("OK " + (($r.Lines | ForEach-Object { $_.Text }) -join " | "))
        }
    } catch {
        Sag ("FEHLER " + ($_.Exception.Message -replace "[\r\n]+", " "))
    } finally {
        if ($null -ne $s) { $s.Dispose() }
    }
}
