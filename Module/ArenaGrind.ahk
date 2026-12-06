; ==============================================================================
; Modul: Arena-Grind – Einstellungen + Start deines Arena-War-Skripts (v1)
; ==============================================================================
; Der Hub ersetzt die Setup-GUI von Arena War:
;   - liest/schreibt dieselbe INI (Daten\ARENA_AFK_<PC-Name>.ini)
;   - startet das Skript mit "/hubstart" -> es übernimmt die INI-Werte und
;     legt direkt los (gleicher Ablauf wie "Save and Start Script")
; Das Skript selbst (Timings, Bilderkennung, Auto-Resume, F2-Panik) bleibt
; unverändert und läuft als eigener Prozess mit AutoHotkey v1.
; ==============================================================================

class ArenaGrind {
    static Laeuft := false
    static Pid := 0
    static SeitZeit := ""

    ; Formular-Zustand im Hub: Segmente + welche gespeicherten Spieler eingeladen werden
    static Form := {Launcher: 0, Rolle: "winner", Spieler: 2, H1Name: "", H1String: "", H2Name: "", H2String: ""}
    static Geaendert := false

    static __New() {
        ; Wo das Arena-War-Skript liegt: im Hub gewählt (Daten\hub.ini), sonst Module\ArenaWar.ahk
        ; (FindText in Lib\FindTextV1.ahk, ARENA_AFK_<PC>.ini in Daten\)
        this.HUB_INI := A_ScriptDir "\Daten\hub.ini"
        standard := A_ScriptDir "\Module\ArenaWar.ahk"
        this.SkriptSetzen(IniRead(this.HUB_INI, "ArenaWar", "Skript", standard))
        this.SPIELER_INI := A_ScriptDir "\Daten\ArenaWar-Spieler.ini"
        ; AutoHotkey v1 (für das Arena-War-Skript): v1-Unterordner oder klassische Installation
        this.AHK_V1 := ""
        Loop Files, "C:\Program Files\AutoHotkey\v1*", "D"
            if FileExist(A_LoopFileFullPath "\AutoHotkeyU64.exe")
                this.AHK_V1 := A_LoopFileFullPath "\AutoHotkeyU64.exe"
        if this.AHK_V1 = "" && FileExist("C:\Program Files\AutoHotkey\AutoHotkeyU64.exe")
            this.AHK_V1 := "C:\Program Files\AutoHotkey\AutoHotkeyU64.exe"
    }

    ; Skript-Pfad setzen -> Ordner, INI und Dateiname folgen
    ; (Hub-Skript: INI in Daten\, ein anderes gewähltes Skript: INI daneben)
    static SkriptSetzen(pfad) {
        this.SKRIPT := pfad
        SplitPath(pfad, &name, &ordner)
        this.NAME := name
        this.ORDNER := ordner
        this.INI := (ordner = A_ScriptDir "\Module" ? A_ScriptDir "\Daten" : ordner) "\ARENA_AFK_" A_ComputerName ".ini"
    }

    ; Im Hub ein anderes Arena-War-Skript wählen (z. B. das von GitHub) und merken
    static SkriptWaehlen(owner := 0) {
        pfad := FileSelect(3, this.ORDNER, "Arena-War-Skript wählen", "AutoHotkey-Skript (*.ahk)")
        if pfad = ""
            return false
        DirCreate(A_ScriptDir "\Daten")
        IniWrite(pfad, this.HUB_INI, "ArenaWar", "Skript")
        this.SkriptSetzen(pfad)
        this.Pruefen()
        return true
    }

    ; ==========================================================================
    ; PROZESS
    ; ==========================================================================

    ; Läuft das Skript? (auch nach einem Reload mit neuer Prozess-ID)
    static Pruefen() {
        pid := 0
        try {
            for p in ComObjGet("winmgmts:").ExecQuery("SELECT ProcessId, CommandLine FROM Win32_Process WHERE Name LIKE 'AutoHotkey%'")
                if InStr(p.CommandLine, this.NAME) {
                    pid := p.ProcessId
                    break
                }
        }
        if pid && !this.Laeuft
            this.SeitZeit := A_Now
        this.Laeuft := pid != 0
        this.Pid := pid
    }

    static Start() {
        if this.Laeuft
            return true
        if !FileExist(this.SKRIPT) {
            MsgBox(Ue("Arena-War-Skript nicht gefunden:`n{1}", this.SKRIPT), "GTA Hub", "Icon!")
            return false
        }
        if this.AHK_V1 = "" {
            MsgBox(Ue("AutoHotkey v1 wurde nicht gefunden (C:\Program Files\AutoHotkey\v1...)."), "GTA Hub", "Icon!")
            return false
        }
        ; Hub läuft als Admin -> Arena War startet direkt als Admin (kein zweites UAC)
        Run('"' this.AHK_V1 '" "' this.SKRIPT '" /hubstart', this.ORDNER)
        SetTimer(ObjBindMethod(this, "Pruefen"), -1500)
        return true
    }

    ; Sauber beenden (wie Rechtsklick -> Exit im Tray). GTA bleibt offen.
    static Beenden() {
        if !this.Pid
            return
        dhw := A_DetectHiddenWindows
        DetectHiddenWindows(true)
        try WinClose("ahk_pid " this.Pid " ahk_class AutoHotkey")
        if ProcessWaitClose(this.Pid, 3)
            ProcessClose(this.Pid)              ; hängt -> hart beenden
        DetectHiddenWindows(dhw)
        this.Pruefen()
    }

    static OrdnerOeffnen() => Run('explorer.exe "' this.ORDNER '"')

    static FindTextOeffnen() {
        ft := A_ScriptDir "\Lib\FindTextV1.ahk"
        if !FileExist(ft) || this.AHK_V1 = "" {
            MsgBox(Ue("FindText nicht gefunden:`n{1}", ft), "GTA Hub", "Icon!")
            return
        }
        Run('"' this.AHK_V1 '" "' ft '"', this.ORDNER)
    }

    ; ==========================================================================
    ; EINSTELLUNGEN (gleiche Schlüssel wie die Setup-GUI von Arena War)
    ;   Launcher: 0 Steam, 1 Epic
    ;   Rolle:    Helper = Mode 0 / WinnerVariant 0
    ;             Winner = Mode 1 / WinnerVariant 1
    ;             Winner2 = Mode 1 / WinnerVariant 2
    ;   PlayerMode: 0 = 2 Spieler, 1 = 3 Spieler
    ; ==========================================================================

    static Laden() {
        f := this.INI, s := A_ComputerName
        e := {}
        e.Launcher := IniRead(f, s, "Launcher", 0) = 1 ? 1 : 0
        mode := IniRead(f, s, "Mode", 0), wv := IniRead(f, s, "WinnerVariant", 1)
        e.Rolle := mode = 0 ? "helper" : (wv = 2 ? "winner2" : "winner")
        e.Spieler := IniRead(f, s, "PlayerMode", 0) = 1 ? 3 : 2
        e.H1Name := IniRead(f, s, "HelperName", "")
        e.H1String := IniRead(f, s, "HelperString", "")
        e.H2Name := IniRead(f, s, "Helper2Name", "")
        e.H2String := IniRead(f, s, "Helper2String", "")
        return e
    }

    static Speichern(e) {
        f := this.INI, s := A_ComputerName
        IniWrite(e.H1Name, f, s, "HelperName")
        IniWrite(e.H1String, f, s, "HelperString")
        IniWrite(e.H2Name, f, s, "Helper2Name")
        IniWrite(e.H2String, f, s, "Helper2String")
        IniWrite(e.Launcher, f, s, "Launcher")
        IniWrite(e.Rolle = "helper" ? 0 : 1, f, s, "Mode")
        IniWrite(e.Rolle = "helper" ? 0 : (e.Rolle = "winner2" ? 2 : 1), f, s, "WinnerVariant")
        IniWrite(e.Spieler = 3 ? 1 : 0, f, s, "PlayerMode")
        ; Namen + Strings für später in der Spieler-Liste merken
        this.SpielerMerken(e.H1Name, e.H1String)
        this.SpielerMerken(e.H2Name, e.H2String)
        this.Geaendert := false
    }

    ; Gleiche Pflichtfelder wie in der Setup-GUI -> "" = alles ok
    static Pruefe(e) {
        if e.Rolle != "winner"
            return ""
        if e.H1Name = ""
            return "Bitte den Rockstar-Namen des Helpers eintragen."
        if e.H1String = ""
            return "Bitte den FindText-String des Helpers eintragen."
        if e.Spieler = 3 {
            if e.H2Name = ""
                return "Bitte den Rockstar-Namen von Winner 2 eintragen (3 Spieler)."
            if e.H2String = ""
                return "Bitte den FindText-String von Winner 2 eintragen (3 Spieler)."
        }
        return ""
    }

    ; ==========================================================================
    ; SPIELER-LISTE (Daten\ArenaWar-Spieler.ini: Name=FindText-String)
    ; ==========================================================================

    static SpielerListe() {
        liste := Map()
        if !FileExist(this.SPIELER_INI)
            return liste
        try abschnitt := IniRead(this.SPIELER_INI, "Spieler")
        catch
            return liste
        Loop Parse, abschnitt, "`n", "`r" {
            if (p := InStr(A_LoopField, "="))
                liste[SubStr(A_LoopField, 1, p - 1)] := SubStr(A_LoopField, p + 1)
        }
        return liste
    }

    static SpielerMerken(name, str) {
        if name = "" || str = ""
            return
        DirCreate(A_ScriptDir "\Daten")
        IniWrite(str, this.SPIELER_INI, "Spieler", name)
    }

    static SpielerLoeschen(name) {
        if name != ""
            try IniDelete(this.SPIELER_INI, "Spieler", name)
    }

    ; Rockstar-Namen dürfen nichts enthalten, was die INI zerlegt
    static NameGueltig(name) => name != "" && !RegExMatch(name, "[=\[\]\r\n]")

    static VORAUSSETZUNGEN := "
    (
    1. GTA läuft in 1920x1080 – Vollbild auf Full-HD-Monitoren oder randloses Fenster bei höherer Auflösung.
       (Das Skript stellt Auflösung/Fenstermodus beim Start selbst in der settings.xml ein.)
    2. FindTextV1.ahk liegt in GTA-Hub\Lib\.
    3. Spielsprache Deutsch oder Englisch.
    4. Cloud-Speicherung im Rockstar Launcher ausschalten.
    5. Job-Lobby auf "Geschlossen".
    6. Alle PCs benutzen denselben Zielmodus.
    7. Richtige Rockstar-Namen + FindText-Strings (nur auf dem Winner/Host-PC).
    8. Spawnpunkt: Villa, Bett rechts. (Bett links -> im Skript 'D' gegen 'A' tauschen.)

    FindText-String erstellen:
    GTA randlos 1920x1080 -> Social Club (POS1) -> Namen suchen -> "FindText öffnen" ->
    nur den sichtbaren Namen erfassen, eng zuschneiden (ggf. Gray/GrayDiff) ->
    OK -> kompletten String kopieren und ohne Anführungszeichen einfügen.
    )"

    static VORAUSSETZUNGEN_EN := "
    (
    1. GTA runs at 1920x1080 – fullscreen on Full HD monitors or borderless window at higher resolutions.
       (The script sets resolution/window mode in settings.xml by itself on start.)
    2. FindTextV1.ahk is in GTA-Hub\Lib\.
    3. Game language German or English.
    4. Turn off cloud saves in the Rockstar Launcher.
    5. Job lobby set to "Closed".
    6. All PCs use the same target mode.
    7. Correct Rockstar names + FindText strings (only on the Winner/host PC).
    8. Spawn point: villa, bed on the right. (Bed on the left -> swap 'D' for 'A' in the script.)

    Creating a FindText string:
    GTA borderless 1920x1080 -> Social Club (Home) -> search the name -> "Open FindText" ->
    capture only the visible name, crop tightly (Gray/GrayDiff if needed) ->
    OK -> copy the complete string and paste it without quotes.
    )"
}
