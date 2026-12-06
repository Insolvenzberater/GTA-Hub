; ==============================================================================
; GTA-Einstellungen – deine settings.xml, verewigt im Hub + bearbeiten
; ==============================================================================
; Daten\GTA-Einstellungen.xml = DEINE Einstellungen (komplette Kopie der settings.xml).
;   - Nach einem GTA-Start durch den Hub wird genau diese Datei zurückgeschrieben.
;   - Auf der Seite "Einstellungen" bearbeitest du diese Datei. Ist GTA zu, landet
;     sie beim Speichern sofort in der echten settings.xml, sonst sobald GTA zu ist.
;   - Änderst du etwas direkt im Spiel (GTA selbst gestartet), übernimmt der Hub das
;     beim nächsten Abgleich automatisch (settings.xml neuer als die Kopie).
; Echte Datei: Dokumente\Rockstar Games\GTAV Enhanced\settings.xml
; ==============================================================================

class GtaEinstellungen {
    static DATEI := A_ScriptDir "\Daten\GTA-Einstellungen.xml"
    static Zeilen := []                      ; Textzeilen der Datei
    static Eintraege := []                   ; {Bereich, Name, Wert, Zeile}
    static Bom := false
    static NL := "`r`n"
    static Geaendert := false

    ; Alles, was auf "Grundlegend" steht: [Bereich, Name]
    static GRUND := Map(
        "Breite", ["video", "ScreenWidth"], "Hoehe", ["video", "ScreenHeight"],
        "Hz", ["video", "RefreshRate"], "Fps", ["video", "FrameLimit"],
        "Modus", ["video", "Windowed"], "VSync", ["video", "VSync"],
        "Pause", ["video", "PauseOnFocusLoss"], "RT", ["graphics", "Raytracing_Enabled"]
    )

    ; Kopie anlegen bzw. mit der echten settings.xml abgleichen.
    ; Nicht abgleichen, solange der Hub noch etwas zurückschreiben muss (Marker) –
    ; dann stehen in der settings.xml evtl. die 1920er-Start-Werte.
    static Abgleichen() {
        if this.Geaendert || FileExist(GtaStart.MARKER)
            return false
        echt := GtaStart.SETTINGS
        if !FileExist(echt)
            return false
        if FileExist(this.DATEI) && FileGetTime(echt, "M") <= FileGetTime(this.DATEI, "M")
            return false
        try {
            DirCreate(A_ScriptDir "\Daten")
            FileCopy(echt, this.DATEI, true)
            Protokoll("GTA-Einstellungen: aus settings.xml übernommen")
            return true
        }
        return false
    }

    ; Beim Hub-Start: gibt es noch keine Kopie, jetzt anlegen (bei offenem Marker aus
    ; der Sicherung von vor dem Hub-Start, sonst aus der echten settings.xml)
    static Sicherstellen() {
        if !FileExist(this.DATEI) && FileExist(GtaStart.MARKER) && FileExist(GtaStart.SETTINGS_VORHER) {
            DirCreate(A_ScriptDir "\Daten")
            FileCopy(GtaStart.SETTINGS_VORHER, this.DATEI, true)
            Protokoll("GTA-Einstellungen: aus der Sicherung vor dem Hub-Start angelegt")
        }
        this.Abgleichen()
        this.PauseAus()
        this.Laden()
    }

    static Laden() {
        this.Zeilen := [], this.Eintraege := [], this.Geaendert := false
        if !FileExist(this.DATEI)
            return false
        roh := FileRead(this.DATEI, "RAW")
        this.Bom := roh.Size >= 3 && NumGet(roh, 0, "UChar") = 0xEF
            && NumGet(roh, 1, "UChar") = 0xBB && NumGet(roh, 2, "UChar") = 0xBF
        text := FileRead(this.DATEI, "UTF-8")
        this.NL := InStr(text, "`r`n") ? "`r`n" : "`n"
        this.Zeilen := StrSplit(text, this.NL)
        bereich := ""
        for i, z in this.Zeilen {
            if RegExMatch(z, '^\s*<(\w+) value="([^"]*)"\s*/>', &m)
                this.Eintraege.Push({Bereich: bereich, Name: m[1], Wert: m[2], Zeile: i})
            else if RegExMatch(z, '^\s*<(\w+)>\s*$', &m) && m[1] != "Settings"
                bereich := m[1]
            else if RegExMatch(z, '^\s*</(\w+)>', &m) && m[1] = bereich
                bereich := ""
        }
        return true
    }

    static Finde(bereich, name) {
        for e in this.Eintraege
            if e.Bereich = bereich && e.Name = name
                return e
        return ""
    }

    static Wert(bereich, name) => (e := this.Finde(bereich, name)) ? e.Wert : ""

    ; Nur einfache Werte (Zahlen, true/false) – nichts, was das XML kaputt macht
    static Gueltig(wert) => RegExMatch(wert, "^[A-Za-z0-9.\-]+$")

    static Setzen(bereich, name, wert) {
        if !(e := this.Finde(bereich, name)) || e.Wert == wert || !this.Gueltig(wert)
            return false
        if name = "PauseOnFocusLoss" && wert != "0"      ; bleibt immer aus (siehe PauseAus)
            return false
        e.Wert := wert
        this.Zeilen[e.Zeile] := RegExReplace(this.Zeilen[e.Zeile], 'value="[^"]*"', 'value="' wert '"', , 1)
        this.Geaendert := true
        return true
    }

    ; Kopie speichern und an GTA weitergeben.
    ; -> "geschrieben" (GTA zu, settings.xml aktualisiert) oder "vorgemerkt" (GTA läuft)
    static Speichern() {
        text := ""
        for i, z in this.Zeilen
            text .= (i > 1 ? this.NL : "") z
        f := FileOpen(this.DATEI, "w", this.Bom ? "UTF-8" : "UTF-8-RAW")
        f.Write(text)
        f.Close()
        this.Geaendert := false
        if GtaStart.GtaDa {
            ; GTA liest die Datei nur beim Start und schreibt evtl. beim Beenden ->
            ; erst übernehmen, wenn GTA zu ist (GtaStart.NachGtaEnde)
            try FileDelete(GtaStart.MARKER)
            FileAppend("Einstellungen im Hub geändert, GTA lief: " A_Now, GtaStart.MARKER, "UTF-8")
            Protokoll("GTA-Einstellungen gespeichert – werden geschrieben, sobald GTA zu ist")
            return "vorgemerkt"
        }
        FileCopy(this.DATEI, GtaStart.SETTINGS, true)
        Protokoll("GTA-Einstellungen gespeichert und in settings.xml geschrieben")
        return "geschrieben"
    }

    static Verwerfen() => this.Laden()

    ; "Pause im Hintergrund" immer aus (Wunsch 05.12.): Mit Pause nimmt GTA im
    ; Hintergrund keine Controller-Eingaben an -> Cashflow/Anti-AFK tun nichts.
    ; Im Hintergrund geht stattdessen nur der Ton aus (GtaTon).
    ; Nur bei geschlossenem GTA (GTA liest die Datei beim Start). Erst im Spiel
    ; Geändertes übernehmen, dann settings.xml und zuletzt die Kopie (bleibt die neuere).
    static PauseAus() {
        if GtaStart.GtaDa || GtaStart.Laeuft || FileExist(GtaStart.MARKER)
            return
        this.Abgleichen()
        n := this.PauseNull(GtaStart.SETTINGS) + this.PauseNull(this.DATEI)
        if !n
            return
        if !this.Geaendert
            this.Laden()
        Protokoll("Pause im Hintergrund in settings.xml ausgeschaltet (im Hintergrund geht nur der Ton aus)")
    }

    static PauseNull(datei) {
        an := '<PauseOnFocusLoss value="1" />'
        try xml := FileRead(datei, "CP0")
        catch
            return 0
        if !InStr(xml, an)
            return 0
        try {
            FileDelete(datei)
            FileAppend(StrReplace(xml, an, '<PauseOnFocusLoss value="0" />'), datei, "CP0")
            return 1
        }
        return 0
    }
}
