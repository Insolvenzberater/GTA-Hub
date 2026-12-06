; ==============================================================================
; Modul: Makros – F-Tasten fürs Interaktionsmenü
; ==============================================================================
; F1–F3: 1:1 aus GTAHotkeys.ahk – Tasten-Codes, Halte- und Wartezeiten unverändert.
; F5/F6: Sparrow bestellen / einlagern (F4 bleibt frei für Alt+F4) (deine Tastenfolgen, Timings wie F3).
; WICHTIG: Im Hub kein SetKeyDelay ändern – sonst stimmen die Timings nicht mehr.
;
; Neu gegenüber der Einzel-Datei:
;   - pausiert automatisch, solange Arena War läuft (das hat eigene F2-Taste)
;   - wird übersprungen, solange Cashflow gerade kassiert
; ==============================================================================

class Makros {
    static Aktiv := true
    static Abbruch := false
    static Laeuft := false

    ; Hotkeys nur aktiv, wenn eingeschaltet, GTA läuft, Arena War nicht läuft und GTA nicht
    ; gerade hochfährt. Ohne GTA bleiben die F-Tasten für andere Programme frei (Hub läuft ja immer mit).
    ; Wird nur beim Drücken der Makro-Tasten abgefragt -> ignorierte Tasten landen im Protokoll.
    static Bereit {
        get {
            static zuletzt := 0
            b := this.Aktiv && WinExist(GTA) && !ArenaGrind.Laeuft && !Cashflow.Hochfahren
            if !b && A_TickCount - zuletzt > 1500 {
                zuletzt := A_TickCount
                Protokoll(Format("Makro: F-Taste nicht abgefangen (an={} GTA={} ArenaWar={} GTA-Start={})",
                    this.Aktiv, WinExist(GTA) ? 1 : 0, ArenaGrind.Laeuft, Cashflow.Hochfahren))
            }
            return b
        }
    }

    static Liste := [
        ["F1", "Snack-Menü"],
        ["F2", "Panzerungs-Menü"],
        ["F3", "Auto einlagern"],
        ["F5", "Sparrow bestellen"],
        ["F6", "Sparrow einlagern"]
    ]

    static Makro(nr) {
        Protokoll("Makro: " this.Liste[nr][1] " gedrückt (" this.Liste[nr][2] ")  [GTA "
            . (WinActive(GTA) ? "aktiv" : "NICHT aktiv") "]")
        if Cashflow.SequenzAktiv {
            Info(Ue("Cashflow kassiert gerade – Makro übersprungen"))
            Protokoll("Makro: übersprungen – Cashflow kassiert gerade")
            return
        }
        if this.Laeuft
            return
        this.Laeuft := true
        this.Abbruch := false
        ; Hub-Timer dürfen das Makro nicht unterbrechen (sonst werden aus 1 ms Haltezeit
        ; plötzlich 30 ms).
        Thread("NoTimers", true)
        try {
            switch nr {
                case 1: this.Snack()
                case 2: this.Makro2()
                case 3: this.Einlagern()
                case 4: this.SparrowBestellen()
                case 5: this.SparrowEinlagern()
            }
        } finally {
            BlockInput(false)
            this.Laeuft := false
        }
    }

    static Stopp() {
        this.Abbruch := true
        BlockInput(false)
    }

    ; --- F1: Snack Menu ---
    static Snack() {
        if WinExist(GTA)
        {
            this.ResetAllKeys()
            BlockInput(true)
            WinActivate(GTA)
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 50) ;back
            this.TapKey("vk4Dsc032", 100, 1) ;m
            Loop 7
                this.TapKey("vk26sc148", 1, 1) ;up
            this.TapKey("vk0Dsc01C", 1, 1) ;enter
            this.TapKey("vk28sc150", 1, 1) ;down
            this.TapKey("vk28sc150", 1, 1) ;down
            this.TapKey("vk0Dsc01C", 1, 1) ;enter
            BlockInput(false)
        }
    }

    ; --- F2: Panzerungs-Menü ---
    ; (Original hat BlockInput schon VOR der GTA-Prüfung eingeschaltet –
    ;  ohne laufendes GTA blieb die Tastatur dann gesperrt. Jetzt erst innen.)
    static Makro2() {
        if WinExist(GTA)
        {
            BlockInput(true)
            this.ResetAllKeys()
            WinActivate(GTA)
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 50) ;back
            this.TapKey("vk4Dsc032", 30, 1) ;m
            Loop 7
                this.TapKey("vk26sc148", 1, 1) ;up
            this.TapKey("vk0Dsc01C", 1, 1) ;enter
            this.TapKey("vk28sc150", 1, 1) ;down
            this.TapKey("vk0Dsc01C", 1, 1) ;enter
            this.TapKey("vk26sc148", 1, 1) ;up
            this.TapKey("vk26sc148", 1, 1) ;up
            this.TapKey("vk26sc148", 1, 1) ;up
            BlockInput(false)
        }
    }

    ; --- F3: Auto einlagern ---
    static Einlagern() {
        if WinExist(GTA)
        {
            BlockInput(true)
            this.ResetAllKeys()
            WinActivate(GTA)

            ; 3x Rücktaste zum Schließen offener Menüs
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 1) ;back

            ; Menü öffnen & navigieren
            this.TapKey("vk4Dsc032", 30, 1) ; M
            Loop 9
                this.TapKey("vk26sc148", 1, 1) ;up
            this.TapKey("vk0Dsc01C", 1, 1)      ; Enter
            this.TapKey("vk26sc148", 1, 1)      ; Hoch
            this.TapKey("vk26sc148", 1, 1)      ; Hoch
            this.TapKey("vk26sc148", 1, 1)      ; Hoch
            this.TapKey("vk0Dsc01C", 1, 1)      ; Enter

            ; 3x Rücktaste zum Schließen offener Menüs
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 1) ;back
            this.TapKey("vk08sc00E", 1, 1) ;back

            BlockInput(false)
        }
    }

    ; --- F5 / F6: Sparrow bestellen bzw. einlagern (getrennt – nach dem Einlagern hat
    ; GTA einen Cooldown, direkt neu bestellen geht nicht) ---
    ; Tastenfolgen von dir. Haltezeiten wie F3: M 30 ms, alles andere 1 ms.
    ; Davor 3x Rücktaste wie bei F1–F3, damit kein Menü mehr offen ist, wenn M kommt.

    ; F5 – Bestellen: M, 8x hoch, Enter, 2x hoch, Enter, 1x runter, Enter
    static SparrowBestellen() {
        if !this.SparrowStart()
            return
        this.MenueBisKosatka()
        this.TapKey("vk28sc150", 1, 1)          ; runter
        this.TapKey("vk0Dsc01C", 1, 1)          ; Enter
        BlockInput(false)
    }

    ; F6 – Einlagern: M, 8x hoch, Enter, 2x hoch, Enter, 3x runter, Enter, 2x hoch, Enter,
    ; 4x Rechtsklick
    static SparrowEinlagern() {
        if !this.SparrowStart()
            return
        this.MenueBisKosatka()
        loop 3
            this.TapKey("vk28sc150", 1, 1)      ; runter
        this.TapKey("vk0Dsc01C", 1, 1)          ; Enter
        loop 2
            this.TapKey("vk26sc148", 1, 1)      ; hoch
        this.TapKey("vk0Dsc01C", 1, 1)          ; Enter
        loop 4
            this.TapKey("RButton", 1, 1)        ; Rechtsklick
        BlockInput(false)
    }

    static SparrowStart() {
        if !WinExist(GTA)
            return false
        BlockInput(true)
        this.ResetAllKeys()
        WinActivate(GTA)
        loop 3
            this.TapKey("vk08sc00E", 1, 1)      ; back – offene Menüs zu
        return true
    }

    ; Gemeinsamer Anfang beider Sparrow-Folgen: M, 8x hoch, Enter, 2x hoch, Enter
    static MenueBisKosatka() {
        this.TapKey("vk4Dsc032", 30, 1)         ; M
        loop 8
            this.TapKey("vk26sc148", 1, 1)      ; hoch
        this.TapKey("vk0Dsc01C", 1, 1)          ; Enter
        loop 2
            this.TapKey("vk26sc148", 1, 1)      ; hoch
        this.TapKey("vk0Dsc01C", 1, 1)          ; Enter
    }

    ; Identisch zu GTAHotkeys.ahk – nur mit Abbruch-Prüfung davor
    static TapKey(Taste, halteZeit := 70, warteZeit := 200) {
        if this.Abbruch
            return
        SendEvent "{" Taste " Down}"
        Sleep halteZeit
        SendEvent "{" Taste " Up}"
        Sleep warteZeit
    }

    static ResetAllKeys() {
        loop 255 {
            k := Format("vk{:x}", A_Index)
            if (GetKeyState(k))
                SendEvent("{" k " up}")
        }
        SendEvent("{Shift up}{Ctrl up}{Alt up}{LButton up}{RButton up}")
    }
}
