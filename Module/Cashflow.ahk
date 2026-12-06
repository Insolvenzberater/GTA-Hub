; ==============================================================================
; Modul: Cashflow – Crew losschicken (Hangar, Lager, Agenten) & Safes abräumen
; (früher "DuWEISSTesSELBER")
; ==============================================================================
; Zwei Modi:
;   controller = virtueller Xbox-Controller, GTA bleibt im Hintergrund
;   tastatur   = wie Version 5: GTA wird kurz nach vorne geholt
;
; Tasten-Zuordnung Controller:
;   Up/Down/Right = Steuerkreuz, Enter = A, BackSpace = B, w = linker Stick vor
;
; Läuft GTA beim Start nicht, fährt GtaStart (Module\GtaStart.ahk) GTA erst
; komplett hoch bis GTA Online – danach geht es ganz normal los.
; ==============================================================================

class Cashflow {
    ; --- TIMINGS (hier zum Feintunen) ---
    static INTERVALL := 50 * 60 * 1000       ; alle 50 Minuten
    static SAFE_ALLE := 5                    ; jeden 5. Durchgang Safes leeren
    static AFK_MIN := 45000                  ; Anti-AFK frühestens nach 45 s
    static AFK_MAX := 75000                  ; ... spätestens nach 75 s
    ; Controller-Anti-AFK wie im Python-Skript des Kollegen (Modus 4):
    ; Stick 1 s vor, 1 s zurück, 2 s Pause, 1 s links, 1 s rechts.
    ; (Ein 0,1-s-Antippen hat GTA im Hintergrund nicht als Aktivität gezählt -> Kick.)
    static AFK_BEWEGUNG := 1000
    static AFK_PAUSE := 2000
    static WARTE_MENU := 1000                ; Pause nach normalen Menü-Tasten (ms)
    ; Pause nach "Personal beantragen" (05.12. von dir gemessen, vorher überall 12 s)
    static WARTE_HANGAR := 3000
    static WARTE_LAGER := 6000
    static WARTE_AGENT := 2000
    static WARTE_SAFE := 20000               ; Pause nach jedem Safe
    static PAD_HALTEN := 100                 ; Controller-Tasten mind. so lange halten
                                             ; (GTA im Hintergrund läuft oft mit weniger FPS)
    static NACH_LADEN := 10000               ; nach dem GTA-Start: erster Run erst 10 s nach
                                             ; "online", damit Einblendungen beim Spawnen
                                             ; das Handy nicht schlucken

    static KEY := Map(
        "Up", "vk26sc148", "Down", "vk28sc150", "Right", "vk27sc14D",
        "Enter", "vk0Dsc01C", "BackSpace", "vk08sc00E", "w", "vk57sc011"
    )
    static PADTASTE := Map(
        "Up", "Up", "Down", "Down", "Right", "Right",
        "Enter", "A", "BackSpace", "B", "w", "Stick_Vor"
    )

    ; --- ZUSTAND ---
    static Modus := "controller"
    static Gestartet := false
    static SequenzAktiv := false
    static AfkAktiv := false
    static Abbruch := false
    static Zaehler := 5                      ; = SAFE_ALLE -> erster Durchgang leert Safes
    static Status := "bereit"                ; bereit|laeuft|fertig|abgebrochen|gestoppt|kein_gta|pad_fehler
                                             ; |gta_start|start_fehler
    static Hochfahren := false               ; GTA wird gerade gestartet
    static MitGtaStart := false              ; letzter Start: true = mit GTA-Start, false = nur Cashflow
    static ErsterRunSkip := false            ; Crew schon selbst losgeschickt -> erst den Cooldown abwarten
    static SkipWartet := false               ; gerade in diesem übersprungenen ersten Cooldown
    static WarteDauer := 1                   ; Länge der aktuellen Wartezeit (für den Fortschrittsbalken)
    static StartBeginn := 0
    static StartFehler := ""
    static NaechsterLauf := 0
    static NaechsterAFK := 0
    static LetzterLauf := ""
    static LetzterMitSafe := false
    static Gesamt := 0
    static SchrittNr := 0
    static SchrittGesamt := 1
    static Pad := ""
    static PadFehler := ""

    static __New() {
        this.RunFn := ObjBindMethod(this, "Durchgang")
        this.AfkFn := ObjBindMethod(this, "AntiAFK")
        this.StartFn := ObjBindMethod(this, "GtaHochfahren")
    }

    static Aktiv => this.Gestartet || this.Hochfahren

    ; ==========================================================================
    ; STEUERUNG
    ; ==========================================================================

    ; Fall 1: GTA läuft -> nur Cashflow, GTA bleibt wie es ist.
    ; Fall 2: GTA ist komplett zu -> erst GTA bis in eine Lobby starten, dann Cashflow.
    static Start() {
        if this.Aktiv
            return true
        if !GtaStart.GtaDa {
            this.MitGtaStart := true
            return this.Kaltstart()
        }
        if !WinExist(GTA) {                   ; Prozess da, Fenster noch nicht -> nichts anfassen
            this.Status := "kein_gta"
            return false
        }
        this.MitGtaStart := false
        return this.Loslegen(1)               ; erster Run sofort
    }

    static Loslegen(ersterRunIn) {
        if this.Modus = "controller" && !this.PadVerbinden()
            return false
        ; Ersten Run überspringen: Crew wurde schon von Hand losgeschickt -> erst der normale
        ; Cooldown (INTERVALL), dann der erste Run. Anti-AFK läuft in der Zeit ganz normal.
        skip := this.ErsterRunSkip
        if skip
            ersterRunIn := this.INTERVALL
        this.SkipWartet := skip
        this.Gestartet := true
        this.Status := "bereit"
        this.PlanAntiAFK()
        this.NaechsterLauf := A_TickCount + ersterRunIn
        this.WarteDauer := ersterRunIn
        SetTimer(this.RunFn, -ersterRunIn)
        Protokoll("Cashflow gestartet (" this.Modus (this.MitGtaStart ? ", nach GTA-Start" : "")
            . (skip ? ", erster Run übersprungen" : "") "), erster Run in "
            . (ersterRunIn >= 60000 ? Round(ersterRunIn / 60000) " min" : Round(ersterRunIn / 1000) " s")
            . "  [GTA " (WinActive(GTA) ? "hat Fokus" : "im Hintergrund") "]")
        return true
    }

    static Kaltstart() {
        if GtaStart.Laeuft                    ; alter Start wird gerade noch beendet
            return false
        this.Hochfahren := true
        this.StartBeginn := A_TickCount
        this.StartFehler := ""
        GtaStart.StufenReset()                ; Stufen-Liste im Hub: alte Werte weg
        this.Status := "gta_start"
        SetTimer(this.StartFn, -1)
        return true
    }

    ; Eigener Timer-Thread: blockiert, bis GTA online ist (oder aufgibt)
    ; Controller-Modus: Controller VOR dem GTA-Start einstecken, dann läuft der
    ; ganze Start im Hintergrund. Tastatur-Modus: alter Weg mit BlockInput.
    static GtaHochfahren() {
        pad := ""
        if this.Modus = "controller" {
            if !this.PadVerbinden() {
                this.Hochfahren := false
                this.StartFehler := "Controller: " this.PadFehler
                this.Status := "start_fehler"
                return
            }
            pad := this.Pad
        }
        ok := GtaStart.Ausfuehren(ArenaGrind.Form.Launcher, pad)   ; Steam/Epic wie bei Arena-Grind
        if !this.Hochfahren {                 ; zwischendurch gestoppt
            if !this.Gestartet
                this.PadTrennen()
            return
        }
        this.Hochfahren := false
        if !ok || !WinExist(GTA) {
            this.StartFehler := GtaStart.Fehler != "" ? GtaStart.Fehler : "GTA nicht gefunden"
            this.Status := "start_fehler"
            this.PadTrennen()
            return
        }
        this.Loslegen(this.NACH_LADEN)        ; Controller steckt schon -> wird weiterbenutzt
    }

    ; Laufenden Run abbrechen, Timer laufen weiter (beim GTA-Start: Start abbrechen)
    static Abbrechen() {
        if this.Hochfahren
            return this.Stopp()
        if this.SequenzAktiv
            this.Abbruch := true
    }

    ; Alles anhalten
    static Stopp() {
        if this.Aktiv
            Protokoll("Cashflow gestoppt" (this.Hochfahren ? " (während GTA-Start)" : ""))
        if this.Hochfahren {
            this.Hochfahren := false
            GtaStart.Abbruch := true          ; Start-Thread bricht bei der nächsten Pause ab
            this.Status := "gestoppt"
            return
        }
        SetTimer(this.RunFn, 0)
        SetTimer(this.AfkFn, 0)
        this.Gestartet := false
        this.NaechsterLauf := 0
        this.NaechsterAFK := 0
        if this.SequenzAktiv {
            this.Abbruch := true              ; Rest erledigt der laufende Durchgang
        } else {
            this.Status := "gestoppt"
            if !this.AfkAktiv                 ; sonst trennt die Anti-AFK-Bewegung selbst
                this.PadTrennen()
        }
    }

    static SetModus(m) {
        if this.Aktiv
            return false
        this.Modus := m
        if m = "tastatur"
            this.PadTrennen()
        return true
    }

    ; ==========================================================================
    ; HAUPTSEQUENZ
    ; ==========================================================================

    static Durchgang() {
        ; Läuft gerade die Anti-AFK-Bewegung (Stick gehalten)? -> in 8 s nochmal
        if this.AfkAktiv {
            this.NaechsterLauf := A_TickCount + 8000
            this.WarteDauer := 8000
            SetTimer(this.RunFn, -8000)
            return
        }
        ; Nächsten Durchgang sofort einplanen (auch wenn dieser hier ausfällt)
        this.NaechsterLauf := A_TickCount + this.INTERVALL
        this.WarteDauer := this.INTERVALL
        this.SkipWartet := false
        SetTimer(this.RunFn, -this.INTERVALL)

        if this.SequenzAktiv
            return
        if !WinExist(GTA) {
            this.Status := "kein_gta"
            return
        }

        tastatur := this.Modus = "tastatur"
        M := this.WARTE_MENU, H := this.WARTE_HANGAR, L := this.WARTE_LAGER, A := this.WARTE_AGENT

        ; Jedes Enter, das wirklich etwas BESTELLT, bekommt seine eigene Pause (H/L/A).
        ; Das kurze "w" tippt Vorwärtslaufen an (gegen AFK).
        Schritte := [
            ; Handy -> Vinewood-Club-App -> Personal-Menü (Hangar / Lagerhaus / Kautionsbüro)
            ["Up", 20, M], ["Right", 20, M], ["Enter", 20, M], ["Up", 20, M], ["Enter", 20, M],
            ; Hangar bestellen (wenn grau: passiert nichts)
            ["Enter", 20, H],
            ; Lagerhaus öffnen + Lager 1 bestellen
            ["Down", 20, M], ["w", 50, 100], ["Enter", 20, M], ["Enter", 20, L]
        ]
        ; Lager 2 bis 5
        Loop 4
            Schritte.Push(["Down", 20, M], ["w", 50, 100], ["Enter", 20, L])
        Schritte.Push(
            ; zurück -> Kautionsbüro öffnen
            ["BackSpace", 20, M], ["Down", 20, M], ["w", 50, 100], ["Enter", 20, M],
            ; Agent 1 bestellen, runter, Agent 2 bestellen
            ["Enter", 20, A], ["Down", 20, M], ["w", 50, 100], ["Enter", 20, A],
            ; Menüs schließen
            ["BackSpace", 20, M], ["BackSpace", 20, M], ["BackSpace", 20, M], ["BackSpace", 20, 20]
        )
        safeDran := this.Zaehler >= this.SAFE_ALLE

        this.SequenzAktiv := true
        this.Abbruch := false
        this.Status := "laeuft"
        this.SchrittNr := 0
        this.SchrittGesamt := 5 + Schritte.Length + (safeDran ? 25 : 0)
        safeGeleert := false
        Protokoll("Cashflow: Run startet" (safeDran ? " (mit Safes)" : "") "  [GTA "
            . (WinActive(GTA) ? "hat Fokus" : "im Hintergrund") "]")

        try {
            if tastatur
                this.FocusGTA()

            Loop 5
                this.Taste("BackSpace", 20, 50)

            for s in Schritte
                this.Taste(s[1], s[2], s[3])

            ; --- SAFES LEEREN (jeder 5. Durchgang) ---
            ; Nachtclub, Spielhalle, Agentur, Schrotthandel, Kautionsbüro, Textilfabrik, Waschanlage
            if !this.Abbruch && safeDran {
                this.Warte(2000)
                this.Taste("Up", 20, M), this.Taste("Right", 20, M), this.Taste("Enter", 20, M)
                this.Taste("Enter", 20, M), this.Taste("Enter", 20, this.WARTE_SAFE)
                Loop 6
                    this.Taste("Down", 20, M), this.Taste("w", 50, 100), this.Taste("Enter", 20, this.WARTE_SAFE)
                this.Taste("BackSpace", 20, M), this.Taste("BackSpace", 20, 20)
                if !this.Abbruch {
                    this.Zaehler := 0
                    safeGeleert := true
                }
            }

            if !this.Abbruch && this.Zaehler < this.SAFE_ALLE
                this.Zaehler += 1

        } finally {
            if this.Abbruch {
                this.MenuesSchliessen(tastatur)
                if this.Status != "pad_fehler"
                    this.Status := this.Gestartet ? "abgebrochen" : "gestoppt"
            } else {
                this.Status := "fertig"
                this.LetzterLauf := A_Now
                this.LetzterMitSafe := safeGeleert
                this.Gesamt += 1
            }
            this.SequenzAktiv := false
            this.Abbruch := false
            ende := this.Status
            if this.Status = "pad_fehler"
                ende .= " – " this.PadFehler
            Protokoll("Cashflow: Run " ende)
            if tastatur {
                BlockInput(false)
                this.ZurueckZumDesktop()
            }
            if !this.Gestartet
                this.PadTrennen()
        }
    }

    ; Bei Abbruch offene Menüs verlassen
    static MenuesSchliessen(tastatur) {
        Loop 4 {
            if tastatur {
                if !WinActive(GTA)
                    break
                BlockInput(true)
                SendEvent("{" this.KEY["BackSpace"] " down}")
                Sleep(20)
                SendEvent("{" this.KEY["BackSpace"] " up}")
                BlockInput(false)
            } else {
                if !this.Pad
                    break
                try this.Pad.Tap("B", this.PAD_HALTEN)
                catch
                    break
            }
            Sleep(200)
        }
    }

    ; ==========================================================================
    ; ANTI-AFK (Abstand wird jedes Mal neu ausgewürfelt)
    ; ==========================================================================

    static PlanAntiAFK() {
        delay := Random(this.AFK_MIN, this.AFK_MAX)
        this.NaechsterAFK := A_TickCount + delay
        SetTimer(this.AfkFn, -delay)
    }

    static AntiAFK() {
        this.PlanAntiAFK()
        if this.SequenzAktiv || !WinExist(GTA)
            return
        if this.Modus = "controller" {
            if !this.Pad
                return
            this.AfkAktiv := true
            B := this.AFK_BEWEGUNG
            ; [x, y, Dauer] – vor, zurück, Pause, links, rechts (endet wieder am Startpunkt)
            ablauf := [[0, 32767, B], [0, -32768, B], [0, 0, this.AFK_PAUSE], [-32768, 0, B], [32767, 0, B]]
            Protokoll("Cashflow: Anti-AFK-Bewegung")
            try {
                for s in ablauf {
                    if !this.Gestartet || !this.Pad || this.SequenzAktiv
                        break
                    this.Pad.Stick(s[1], s[2], s[3])
                }
            } catch as e {
                this.PadFehler := e.Message
                Protokoll("Cashflow: Controller-Fehler bei Anti-AFK – " e.Message)
            } finally {
                try this.Pad.Reset()
                this.AfkAktiv := false
                if !this.Gestartet
                    this.PadTrennen()
            }
            return
        }
        if !this.FocusGTA()
            return
        this.Taste("w", 100, 100)
        BlockInput(false)
        this.ZurueckZumDesktop()
    }

    ; ==========================================================================
    ; HILFSFUNKTIONEN
    ; ==========================================================================

    static Taste(name, halten, warten) {
        if this.Abbruch
            return
        if this.Modus = "controller" {
            if !this.Pad || !WinExist(GTA) {
                this.Abbruch := true
                return
            }
            try this.Pad.Tap(this.PADTASTE[name], Max(halten, this.PAD_HALTEN))
            catch as e {
                this.PadFehler := e.Message
                this.Status := "pad_fehler"
                this.Abbruch := true
                return
            }
        } else {
            if !WinActive(GTA) && !this.FocusGTA() {
                this.Abbruch := true
                return
            }
            k := this.KEY[name]
            ; Eingaben nur WÄHREND des Drückens sperren, sonst kommt Strg+F3 nicht an
            BlockInput(true)
            SendEvent("{" k " down}")
            Sleep(halten)
            SendEvent("{" k " up}")
            BlockInput(false)
        }
        if this.SequenzAktiv
            this.SchrittNr += 1
        this.Warte(warten)
    }

    ; Wartet ms Millisekunden, prüft dabei alle 100 ms auf Abbruch
    static Warte(ms) {
        ende := A_TickCount + ms
        while A_TickCount < ende {
            if this.Abbruch
                return
            Sleep(Min(100, ende - A_TickCount))
        }
    }

    static FocusGTA() {
        if !WinExist(GTA)
            return false
        if !WinActive(GTA) {
            try WinActivate(GTA)
            if !WinWaitActive(GTA, , 5)
                return false
            Sleep(500)
        }
        this.ResetAllKeys()
        return true
    }

    static ZurueckZumDesktop() {
        if WinExist(GTA)
            WinMinimize(GTA)
    }

    static ResetAllKeys() {
        Loop 255 {
            k := Format("vk{:x}", A_Index)
            if GetKeyState(k)
                SendEvent("{" k " up}")
        }
        SendEvent("{Shift up}{Ctrl up}{Alt up}{LButton up}{RButton up}")
    }

    static PadVerbinden() {
        if this.Pad
            return true
        try {
            this.Pad := ViGEmPad(DLL_PFAD)
            this.PadFehler := ""
            Sleep(500)                        ; GTA kurz Zeit geben, den Controller zu sehen
            return true
        } catch as e {
            this.Pad := ""
            this.PadFehler := e.Message
            this.Status := "pad_fehler"
            return false
        }
    }

    static PadTrennen() {
        if this.Pad {
            try this.Pad.Close()
            this.Pad := ""
        }
    }

    ; ==========================================================================
    ; ANZEIGE (für Hub und Mini-Overlay)
    ; ==========================================================================

    ; -> [Text, Farbe, Prozent, (Kurztext fürs Mini-Overlay)]
    ; In der Wartezeit füllt sich der Balken (blau) bis zum nächsten Run.
    static StatusInfo() {
        wartet := this.Gestartet && !this.SequenzAktiv && this.NaechsterLauf
        rest := wartet ? Max(0, this.NaechsterLauf - A_TickCount) : 0
        pct := Max(0, Min(100, Round(100 - rest * 100 / Max(1, this.WarteDauer))))
        switch this.Status {
            case "laeuft":
                pct := Round(this.SchrittNr / this.SchrittGesamt * 100)
                return [Ue("● Kassiert …  {1} %", pct), "FBBF24", pct]
            case "fertig":
                if wartet
                    return [Ue("✓ Kassiert  ·  nächster Run in {1}", Dauer(rest)), "4ADE80", pct, Ue("✓ Kassiert")]
                return [Ue("✓ Alles kassiert"), "4ADE80", 100]
            case "abgebrochen": return [Ue("✕ Abgebrochen"), "F87171", 0]
            case "gestoppt":    return [Ue("■ Gestoppt"), "A1A1AA", 0]
            case "kein_gta":    return [Ue("● GTA nicht gefunden"), "F87171", 0]
            case "pad_fehler":  return [Ue("✕ Controller-Fehler"), "F87171", 0]
            case "gta_start":
                nr := GtaStart.StufeNr, n := GtaStart.STUFEN.Length
                return [Ue("● GTA fährt hoch …  {1}", Dauer(A_TickCount - this.StartBeginn))
                    . (nr ? Ue("  ·  Stufe {1}/{2}", nr, n) : ""), "FBBF24", nr ? Round((nr - 1) * 100 / n) : 0]
            case "start_fehler": return [Ue("✕ GTA-Start fehlgeschlagen"), "F87171", 0]
        }
        if wartet && this.Status = "bereit" {
            if this.SkipWartet
                return [Ue("⏭ Übersprungen  ·  erster Run in {1}", Dauer(rest)), "60A5FA", pct, "⏭ Cooldown"]
            if this.WarteDauer < this.INTERVALL
                return [Ue("⏳ Gleich geht's los  ·  Run in {1}", Dauer(rest)), "60A5FA", pct, Ue("⏳ Gleich geht's los")]
            return [Ue("⏳ Cooldown  ·  nächster Run in {1}", Dauer(rest)), "60A5FA", pct, "⏳ Cooldown"]
        }
        return [this.Gestartet ? Ue("● Wartet auf den nächsten Run") : Ue("● Bereit"), "A1A1AA", 0]
    }

    static Werte() {
        w := {}
        w.Letzter := this.LetzterLauf = "" ? "–"
            : Ue("{1} Uhr", FormatTime(this.LetzterLauf, "HH:mm")) (this.LetzterMitSafe ? " + Safes" : "")

        if this.Hochfahren {
            w.Naechster := Ue("nach GTA-Start"), w.Noch := "–"
        } else if !this.Gestartet || this.NaechsterLauf = 0 {
            w.Naechster := "–", w.Noch := "–"
        } else if this.SequenzAktiv {
            w.Naechster := Ue("läuft gerade")
            w.Noch := Ue("{1} / {2} Schritte", this.SchrittNr, this.SchrittGesamt)
        } else {
            rest := Max(0, this.NaechsterLauf - A_TickCount)
            w.Naechster := Ue("{1} Uhr", FormatTime(DateAdd(A_Now, rest // 1000, "Seconds"), "HH:mm"))
            w.Noch := Dauer(rest)
        }

        inDurchg := this.SAFE_ALLE - this.Zaehler + 1
        if this.SequenzAktiv && inDurchg <= 1
            w.Safes := Ue("dieser Run")
        else
            w.Safes := inDurchg <= 1 ? Ue("nächster Run") : Ue("in {1} Runs", inDurchg)

        w.AFK := !this.Gestartet ? "–" : this.AfkAktiv ? Ue("bewegt sich …")
            : Ue("in {1}", Dauer(Max(0, this.NaechsterAFK - A_TickCount)))
        w.Anzahl := String(this.Gesamt)
        return w
    }
}
