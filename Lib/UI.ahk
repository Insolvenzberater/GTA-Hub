; ==============================================================================
; UI-Helfer: Farben, Dark-Mode, kleine Tools
; ==============================================================================

class Farbe {
    static BG        := "18181B"
    static BG2       := "1F1F23"
    static AKTIV     := "2E2E36"
    static LINIE     := "27272A"
    static TEXT      := "E4E4E7"
    static GEDIMMT   := "8A8A93"
    static LEISE     := "71717A"
    static AUS       := "52525B"
    static GRUEN     := "4ADE80"
    static GELB      := "FBBF24"
    static ROT       := "F87171"
    static BTN_START := "15803D"
    static BTN_STOPP := "7F1D1D"
    static BTN_NORM  := "3F3F46"
    ; Akzentfarbe je Modul (Text/Linie) + dunkle Tönung für aktive Schalter
    static BLAU      := "60A5FA",  BLAU_BG    := "1E3A5F",  BLAU_HELL    := "BFDBFE"
    static VIOLETT   := "A78BFA",  VIOLETT_BG := "33295A",  VIOLETT_HELL := "DDD6FE"
    static ORANGE    := "FB923C",  ORANGE_BG  := "4A2A12",  ORANGE_HELL  := "FED7AA"
    static BTN_BLAU  := "1D4ED8"
}

; Windows 11: dunkle Titelleiste + runde Ecken (+ dezenter Rahmen)
DarkWindow(hwnd, rund := true) {
    an := 1
    DllCall("dwmapi\DwmSetWindowAttribute", "ptr", hwnd, "int", 20, "int*", an, "int", 4)
    if rund {
        pref := 2                                   ; DWMWCP_ROUND
        hr := DllCall("dwmapi\DwmSetWindowAttribute", "ptr", hwnd, "int", 33, "int*", pref, "int", 4)
        if hr != 0 {                                ; Windows 10: rund ausschneiden
            WinGetPos(, , &w, &h, hwnd)
            WinSetRegion("0-0 w" w " h" h " R18-18", hwnd)
            return
        }
    }
    rahmen := 0x3F3F46                              ; COLORREF (BGR)
    DllCall("dwmapi\DwmSetWindowAttribute", "ptr", hwnd, "int", 34, "int*", rahmen, "int", 4)
}

; Text nur setzen, wenn er sich geändert hat (verhindert Flackern)
Setze(ctrl, wert) {
    if ctrl.Value != wert
        ctrl.Value := wert
}

; Vorder-/Hintergrundfarbe eines Text-Controls nur bei Änderung setzen
global _FarbCache := Map()
Faerbe(ctrl, fg, bg := "") {
    key := fg "|" bg
    if _FarbCache.Has(ctrl.Hwnd) && _FarbCache[ctrl.Hwnd] = key
        return
    _FarbCache[ctrl.Hwnd] := key
    ctrl.SetFont("c" fg)
    if bg != ""
        ctrl.Opt("Background" bg)
    ctrl.Redraw()
}

Dauer(ms) {
    s := ms // 1000
    h := s // 3600, m := Mod(s, 3600) // 60, s := Mod(s, 60)
    return h ? Format("{}:{:02}:{:02}", h, m, s) : Format("{}:{:02}", m, s)
}

Info(text, ms := 2000) {
    ToolTip(text)
    SetTimer(() => ToolTip(), -ms)
}

; Protokoll: GTA-Hub\Daten\hub-protokoll.txt – eine Zeile pro Ereignis.
; Wird die Datei größer als 1 MB, wird sie beim nächsten Hub-Start zu .alt.txt.
Protokoll(text) {
    static datei := A_ScriptDir "\Daten\hub-protokoll.txt", geprueft := false
    try {
        if !geprueft {
            geprueft := true
            DirCreate(A_ScriptDir "\Daten")
            if FileExist(datei) && FileGetSize(datei) > 1000000
                FileMove(datei, A_ScriptDir "\Daten\hub-protokoll.alt.txt", true)
        }
        FileAppend(FormatTime(, "dd.MM. HH:mm:ss") "  " text "`n", datei, "UTF-8")
    }
}
