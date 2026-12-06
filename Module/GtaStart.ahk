; ==============================================================================
; GTA-Start – GTA hochfahren und bis GTA Online durchklicken
; ==============================================================================
; Nur für Cashflow, wenn GTA zu ist. Läuft GTA (Fenster oder Prozess), ist der
; Knopf im Hub gesperrt.
;
; Gekürzt aus deinem Arena-War-Skript (restartGTA, Weg des Winners):
;   alles schließen, was zu GTA gehört (Launcher, Social Club, Reste) -> warten, bis
;   Steam GTA nicht mehr als laufend führt -> settings.xml (1920x1080, randlos,
;   30 FPS, keine Pause bei Fokusverlust) -> über Steam/Epic starten -> Hauptmenü
;   (ggf. "Überspringen") -> Story laden -> Pause-Menü -> Online -> warten, bis man
;   online ist. Dort ist Schluss: kein Arena-War-Job, man bleibt in der Lobby.
; Statt der festen 25 s Pause aus dem Original wird gezielt gewartet: Steam prüft nur
; alle paar Sekunden, ob GTA noch läuft – startet man vorher, meldet Steam
; "läuft bereits" (AppError_16) und GTA startet gar nicht (gesehen am 05.12.).
;
; ZWEI EINGABE-ARTEN (folgt dem Cashflow-Modus):
;   Controller (Standard) – virtueller Xbox-Controller, GTA bleibt im Hintergrund,
;       du kannst den PC normal benutzen. Bilderkennung liest direkt das GTA-Fenster
;       (PrintWindow, auch wenn es verdeckt ist). Holt sich GTA beim Erscheinen selbst
;       den Fokus, wird es sofort wieder nach hinten gestellt, damit nichts von dir in
;       GTA landet. Tabbst du danach selbst rein, darfst du zuschauen (FokusWache).
;       Im Hintergrund ist dieses GTA stumm (Module\GtaTon.ahk).
;   Tastatur – wie im Arena-War-Skript: GTA vorne, Eingaben per BlockInput gesperrt.
;   Tasten-Zuordnung Controller: Enter = A, Esc = Start, E = RB, Pfeile = Steuerkreuz.
;
; "Online angekommen" – egal welcher Spawnpunkt (Mansion, LS Car Meet, ...):
;   a) E-Prompt am Bett (Mansion, nur Tastatur – mit Controller zeigt GTA dort ein
;      Controller-Symbol statt "E") oder
;   b) Lebensleiste unter der Minimap: erst mind. 10 s weg (Wechsel/Laden),
;      dann 3 s am Stück wieder da. Beim Spawnen ist die Leiste immer voll grün.
;      Das Nord-Symbol darf dabei über der Leiste liegen (Toleranz im String).
;   "Weiter ↵"-Hinweise beim Laden: Tastatur per FindText wie im Original; mit
;   Controller zeigt GTA ein A-Symbol -> dort alle 5 s A, solange die Leiste fehlt.
;
; FindText-Strings und Wartezeiten sind 1:1 übernommen. Sonst nur Hub-Technik:
;   - jede Wartezeit prüft alle 100 ms auf Stopp und auf das 15-min-Limit
;     (im Original erledigt das restartCheck per Reload)
;   - Tastendrücke laufen "Critical", damit Hub-Timer die Haltezeit nicht verlängern
;   - Controller-Knöpfe mind. 100 ms halten (wie Cashflow, GTA im Hintergrund)
;   - danach wird deine settings.xml von vor dem Start zurückgeschrieben
;     (GTA selbst läuft mit den Start-Werten weiter, gilt erst beim nächsten Start)
;     und sobald GTA wieder zu ist, nochmal (NachGtaEnde) – falls GTA beim Beenden
;     seine Start-Werte in die Datei schreibt.
; Launcher (Steam/Epic) = Einstellung von Arena-Grind.
; ==============================================================================

class GtaStartStopp extends Error {
}

class GtaStart {
    static Laeuft := false
    static Abbruch := false
    static Schritt := ""
    static Fehler := ""
    static Ende := 0
    static Gesichert := false
    static Pad := ""                         ; ViGEmPad = Controller-Modus, "" = Tastatur
    static Gebunden := 0                     ; GTA-Fenster, aus dem FindText liest
    static VorherFenster := 0                ; dein zuletzt aktives Fenster (Fokus zurück)
    static PADTASTE := Map("vk0Dsc1C", "A", "vk1Bsc01", "Start", "vk45sc12", "RB",
        "vk27sc14D", "Right", "vk26sc148", "Up", "vk28sc150", "Down")
    static PAD_HALTEN := 100                 ; wie Cashflow: GTA im Hintergrund hat weniger FPS
    static RB_MAX := 20                      ; Controller: so oft RB, bevor "kommt nicht an"
    static NOCHMAL_NACH := 5000              ; Controller: Story-A wiederholen, wenn nach 5 s nichts lädt
    static FOKUS_GRAB := 15000               ; so lange nach dem Fenster holt GTA sich selbst den Fokus
    static FensterSeit := 0                  ; seit wann das GTA-Fenster da ist
    static NutzerDrin := false               ; du hast selbst in GTA reingetabbt (zuschauen)
    static A_ALLE := 5000                    ; Controller: beim Laden alle 5 s A ("Weiter")
    static STORY_STABIL := 2000              ; Story erreicht: Lebensleiste so lange am Stück da
    static BILD_ALLE := 20000                ; beim Warten alle 20 s ein Kontrollbild speichern
    static BILD_DATEI := A_ScriptDir "\Daten\gta-start-bild.bmp"
    static MENUE_BILD := A_ScriptDir "\Daten\gta-start-menue-"   ; + 1.bmp / 2.bmp
    static Beginn := 0
    ; Stufen fürs Hub-Fenster: die Cashflow-Seite zeigt sie während des Starts als Liste
    static STUFEN := ["GTA + Launcher schließen", "GTA starten", "Hauptmenü", "Story-Modus",
        "Einladungssitzung wählen", "GTA Online lädt"]
    static StufeNr := 0                      ; aktuelle Stufe (Index in STUFEN), 0 = noch keine
    static StufeAb := []                     ; Beginn je Stufe (A_TickCount)
    static StufeBis := 0                     ; Ende des Starts (fertig oder abgebrochen)
    static Zuletzt := ""                     ; letzte Meldung, steht in der Liste bei der Stufe
    static MAX_GESAMT := 900000              ; wie restartCheck: nach 15 min aufgeben
    static EXE := "ahk_exe GTA5_Enhanced.exe"
    static SETTINGS := A_MyDocuments "\Rockstar Games\GTAV Enhanced\settings.xml"
    static SETTINGS_VORHER := A_MyDocuments "\Rockstar Games\GTAV Enhanced\settings_vor-hub-start.xml"
    static MARKER := A_ScriptDir "\Daten\gta-settings-zurueckschreiben.txt"   ; da = noch offen

    ; --- FindText-Strings + Epic-Link (aus Module\ArenaWar.ahk) ---
    static GTA_MAINMENU := "|<onlinemainmenublackwhite>000000-0.90$92.00000000000000000000000000000003y0A08A033U11zy3ks3U2300kw0ETzUk30s0Uk0AD04400M0MD08A033s1100A022M2300km0EE0200kW0Uk0AAk4400U048k8A03361100801262300kkUEM0600EUUUk0AAA47zkU048A8A0331V10080121W300kk8EE0200kU8Uk0AA34400k08838A0330N10060620O300kk3kE00k30U3Uk0AA0w400C3U80sA033071U00zU2063zskk0kTzU000000000000000000000000000000U"
    static GTA_MAINMENU_ALT := "|<storyblackwhite>E1E1E1-0.90$81.0000000000000000000000000003y3zy0zU7zUE0lkMTzUQD0zz10AA1U6060860AA11040k1U1Uk1UUM80060806604661U00k300Ek0UEUC0060M0360A3A0y00k200Mk1UB01z060E037zs0s00Q0k200Mzy06000k60M0360s0k0060k300kk1060M0k6080660A0k3060k1U1Uk1U60A0U6060M60A0k1kQ0k0QC0k1U603y0600zU60A0k00000000000000U"
    static MAINMENU_Story := "|<story marked white>*130$83.000000000000001w0000T0000000DyDzw7zUDzVk3UzyTzsTzUTzVk63UQ0s1s3Uk3VUQ70Q1k3U3VU33VkC0s3UC0730733UQ0070M0760C7C0S00C1k0CA0Q7M0zk0Q3U0AM1k7k0Ts0s700Mzz0D007s1kC00lzy0C000s3UQ03Xzw0M000k70M0760Q0k0k1UC0s0QA0M1U1k30Q0s0sM0k303UC0s1s7Uk1U603zs1k1zy1U30A03zk3U1zs3060M00w0000S000000000000000000004"
    static SKIP_Button := "|<skip button if gta online reminds you of gta+>*100$38.zzzzzzz1tzjzz0CTvzznlbzzzwyNlikzDyMvU7kTYStwz0sDiTDy63vbvztWStwtyNbiTDDaQvXXk3b6s1y1ttiEzzzzzbzzzzztzzzzzyTzzzzzbzzzzzzzs"
    static SKIP_BUTTON_DE := "|<ueberspringen>*119$66.zzzzzzs0000zzzzzzs0000zzzzzzs0006zzzzzzs0006w9sTEzs0006s1k70Ts0006nlbbCTs0006rtbnDDs0006btU3TDs0006btU3TDs1U06ntjzTDs3U06llbnTDsDzzys1l7TDsDzzyw9sDTDs7U00ztzzzzs1U00nnzzzzs0000k3zzzzs0000wDzzzzs0000zzzzzzs0000U"
    static GTA_StoryModeLoadingScreen := "|<GTAStoryLoadingScreen>*127$37.zzzzzzw00Tzzy00Dzzz007zzzU03zzzk01zzz00000000000000000000000000000000000000000000000000000000000000000000000000s00zzzw00Tzzy00Dzzw"
    static GTAOnlineReached := "|<GTA Online reached>*131$8.zzz0kA3zkA30kDy"
    static continueOnline := "|<continueOnline>*112$23.0000000M000k001U0030006000A000MA00ks01bzzzDzzyD00060000004"
    ; Neu für den Hub: volle Lebensleiste unter der Minimap (1920x1080), 133x11 Pixel:
    ; dunkler Rahmen oben/unten + Trenner rechts = 0, grüne Leiste = 1.
    ; Getestet an deinem LS-Car-Meet-Screenshot (auch mit Nord-Symbol drüber).
    static HUD_LEBEN := "|<GTA Online HUD>[0.15,0.1]4D914C-0.85$133.0000000000000000000000TzzzzzzzzzzzzzzzzzzzzzjzzzzzzzzzzzzzzzzzzzzzrzzzzzzzzzzzzzzzzzzzzzvzzzzzzzzzzzzzzzzzzzzzxzzzzzzzzzzzzzzzzzzzzzyzzzzzzzzzzzzzzzzzzzzzzTzzzzzzzzzzzzzzzzzzzzzjzzzzzzzzzzzzzzzzzzzzzrzzzzzzzzzzzzzzzzzzzzzs0000000000000000000001"
    static HUD_WEG_MIN := 10000              ; so lange muss die Leiste erst weg gewesen sein
    static HUD_STABIL := 3000                ; ... und danach so lange am Stück wieder da
    static EpicGTA_EXE := "com.epicgames.launcher://apps/b0cd075465c44f87be3b505ac04a2e46%3A122e5e90b7b8424d930be8bc1a7e05fb%3A8769e24080ea413b8ebca3f1b8c50951?action=launch&silent=true"

    ; Läuft GTA schon (Fenster ODER Prozess)? Dann ist der GTA-Start gesperrt –
    ; ein laufendes GTA wird nie geschlossen und neu gestartet.
    static GtaDa => WinExist(GTA) || ProcessExist("GTA5_Enhanced.exe") || ProcessExist("GTA5.exe")
                    || ProcessExist("PlayGTAV.exe")

    ; pad = ViGEmPad -> Controller/Hintergrund, "" -> Tastatur/BlockInput
    ; -> true, wenn GTA Online erreicht ist (sonst steht der Grund in .Fehler)
    static Ausfuehren(launcher, pad := "") {
        if this.Laeuft
            return false
        this.Laeuft := true
        this.Abbruch := false
        this.Fehler := ""
        this.Pad := pad
        this.Gebunden := 0
        this.VorherFenster := WinExist("A")
        this.FensterSeit := 0
        this.NutzerDrin := false
        this.Ende := A_TickCount + this.MAX_GESAMT
        this.Beginn := A_TickCount
        this.StufenReset()
        CoordMode("Mouse", "Screen")
        Protokoll("===== GTA-Start (" (pad ? "Controller, Hintergrund" : "Tastatur, BlockInput") ", "
            . (launcher = 1 ? "Epic" : "Steam") ") =====")
        ok := false
        try {
            ok := this.Ablauf(launcher)
            if !ok
                this.Fehler := "GTA hat zu lange gebraucht (" this.Schritt ")"
        } catch GtaStartStopp as e {
            this.Fehler := e.Message
        } catch as e {
            this.Fehler := "Fehler: " e.Message " (Zeile " e.Line ")"
        } finally {
            this.StufeBis := A_TickCount
            if ok {
                this.Log("ONLINE erreicht")
            } else {
                this.Log("ABBRUCH: " this.Fehler)
                this.Bild("Abbruch")
            }
            if this.Pad {
                try this.Pad.Reset()
            } else {
                BlockInput(false)
                Cashflow.ResetAllKeys()
            }
            FindText().BindWindow(0)
            this.Gebunden := 0
            this.Pad := ""
            this.EinstellungenZurueck()
            this.Laeuft := false
            this.Schritt := ""
        }
        return ok
    }

    static Ablauf(launcher) {
        ; --- 1. Wie restartGTA: erst alles schließen, dann warten, bis Steam es merkt ---
        this.StufeBeginnt(1, "Schaue, ob noch etwas von GTA läuft")
        this.AllesZu(launcher)
        this.FensterSeit := 0, this.NutzerDrin := false      ; zählt erst ab dem neuen Fenster

        ; --- 2. Einstellungen + starten ---
        if !this.Pad
            BlockInput(true)
        this.EinstellungenSetzen()
        this.Stufe("Start über " (launcher = 1 ? "Epic" : "Steam"), 2)
        Run(launcher = 1 ? this.EpicGTA_EXE : "steam://rungameid/3240220")
        StartTime := A_TickCount
        MaxWaitingTime := 300000

        bis := A_TickCount + 120000          ; WinWait, ..., 120
        while !WinExist(this.EXE) {
            if A_TickCount > bis
                return false
            this.Schlaf(100)
        }
        this.Log("GTA-Fenster da")
        if !this.FensterSeit
            this.FensterSeit := A_TickCount
        if this.Pad
            this.FokusWache()                ; GTA gleich wieder nach hinten
        else
            try WinActivate(this.EXE)
        this.ParkMouse()

        ; --- 4. Hauptmenü oder "Überspringen" ---
        this.Stufe("Warte auf Hauptmenü", 3)
        letztesBild := A_TickCount
        loop {
            mm := this.Finde(this.GTA_MAINMENU) || this.Finde(this.GTA_MAINMENU_ALT)
            skip := this.FindeLang(this.SKIP_Button, this.SKIP_BUTTON_DE)
            if A_TickCount - StartTime > MaxWaitingTime
                return false
            if A_TickCount - letztesBild > this.BILD_ALLE
                this.Bild("wartet auf Hauptmenü"), letztesBild := A_TickCount
            this.Schlaf(100)
        } until mm || skip
        this.Log(skip ? "'Überspringen' gefunden" : "Hauptmenü gefunden")

        this.Schlaf(500)
        if skip {
            if !this.Pad
                try WinActivate(this.EXE)
            this.Taste("vk0Dsc1C", 60, 1000)             ; Enter
            loop {
                if this.Finde(this.GTA_MAINMENU) || this.Finde(this.GTA_MAINMENU_ALT)
                    break
                this.Schlaf(100)
            }
            this.Log("Hauptmenü gefunden")
        }

        ; --- 5. Story-Modus laden ---
        this.Stufe("Story-Modus lädt", 4)
        this.ParkMouse()
        n := 0
        loop {
            ; Controller: Normal sind 2–3x RB. Kommt nach 20x nichts an -> klare Meldung
            ; statt 15 min im Hauptmenü hängen. (Steam Input muss AN sein, sonst geht der
            ; virtuelle Controller gar nicht.)
            if this.Pad && n >= this.RB_MAX
                throw GtaStartStopp("Controller kommt bei GTA nicht an (" n "x RB ohne Wirkung). "
                    . "Ist Steam Input für GTA an? Steam → GTA V Enhanced → Eigenschaften → Controller")
            this.Taste("vk45sc12", 60, 700), n++         ; E (Controller: RB) bis "Story" markiert ist
        } until this.Finde(this.MAINMENU_Story)
        this.Log("Story-Kachel markiert nach " n "x " (this.Pad ? "RB" : "E"))

        this.Schlaf(1500)
        this.Taste("vk0Dsc1C", 60, 1000)                 ; Enter
        this.ParkMouse()
        ; Controller: Ein Druck kann im Hintergrund verloren gehen (05.12.: A kam nicht an,
        ; GTA blieb auf "Story fortsetzen" stehen). Steht nach 5 s noch die Story-Kachel da
        ; und kein Ladebildschirm, A nochmal – nur dann, sonst ist man schon weiter.
        versuche := 1, seit := A_TickCount
        while !this.Finde(this.GTA_StoryModeLoadingScreen) {
            if this.Pad && A_TickCount - seit > this.NOCHMAL_NACH && this.Finde(this.MAINMENU_Story) {
                if versuche >= 5
                    throw GtaStartStopp("Story startet nicht (5x A ohne Wirkung) – Steam Input für GTA an?")
                this.Log("Story-Kachel steht noch da -> A nochmal")
                this.Taste("vk0Dsc1C", 60, 1000), versuche++, seit := A_TickCount
            }
            this.Schlaf(100)
        }
        this.Log("Story-Ladebildschirm da")
        while this.Finde(this.GTA_StoryModeLoadingScreen)
            this.Schlaf(1000)
        this.Log("Story-Ladebildschirm weg")
        ; Story erreicht: früher fest 15 s gewartet. Jetzt los, sobald die Lebensleiste
        ; 2 s am Stück zu sehen ist (man kann sich bewegen) – spätestens nach 15 s wie früher.
        bis := A_TickCount + 15000, daSeit := 0
        while A_TickCount < bis {
            if this.Finde(this.HUD_LEBEN) {
                daSeit := daSeit || A_TickCount
                if A_TickCount - daSeit >= this.STORY_STABIL
                    break
            } else {
                daSeit := 0
            }
            this.Schlaf(250)
        }
        this.Log(A_TickCount < bis ? "Story erreicht (Lebensleiste)" : "Story: 15 s gewartet (keine Leiste gesehen)")

        ; --- 6. Pause-Menü -> Online -> Neue Sitzung suchen -> Sitzung nur auf Einladung ---
        ; (Rockstar: Story -> Pause -> Online -> "Neue Sitzung suchen" -> "Nur auf Einladung")
        this.Stufe("Wechsel zu GTA Online", 5)
        ; Ab dem ersten Enter langsamer (05.12., deine Ansage): GTA im Hintergrund war
        ; zu langsam für die alten Abstände -> 2x in öffentlicher Sitzung gelandet,
        ; vermutlich weil "Runter" kam, bevor die Sitzungsarten geladen waren.
        this.Taste("vk1Bsc01", 60, 1000)                 ; Esc
        loop 5
            this.Taste("vk27sc14D", 60, 300)             ; Rechts -> Tab "Online"
        this.RSleep(800)
        this.Taste("vk0Dsc1C", 60, 1200)                 ; Enter -> in die Liste       (war 800)
        this.Taste("vk26sc148", 60, 800)                 ; Hoch -> "Neue Sitzung suchen" (war 300)
        ; Kontrollbilder zur Fehlersuche – frisch aufgenommen, kosten nur das Speichern
        this.Bild("soll 'Neue Sitzung suchen' markiert sein", this.MENUE_BILD "1.bmp")
        this.Taste("vk0Dsc1C", 60, 2500)                 ; Enter -> Sitzungsarten laden (war 500)
        this.Taste("vk28sc150", 60, 800)                 ; Runter -> "Sitzung nur auf Einladung" (war 300)
        this.Bild("soll 'Sitzung nur auf Einladung' markiert sein", this.MENUE_BILD "2.bmp")
        this.Taste("vk0Dsc1C", 60, 800)                  ; Enter                       (war 500)
        this.Taste("vk0Dsc1C", 60, 3000)                 ; Enter (bestätigen)
        this.Log("Pause-Menü -> Online gewählt")
        this.ParkMouse()

        ; --- 7. Warten, bis man wirklich online ist (egal welcher Spawnpunkt) ---
        this.Stufe("GTA Online lädt", 6)
        StartTime := A_TickCount
        hudWegSeit := 0, hudDaSeit := 0, warWeg := false, letzteA := A_TickCount
        hudVorher := -1, letztesBild := A_TickCount
        loop {
            online := this.Finde(this.GTAOnlineReached)  ; Mansion: E-Prompt am Bett (Tastatur)
            weiter := this.Finde(this.continueOnline)    ; "Weiter ↵" (Tastatur)
            if weiter
                this.Log("'Weiter' gefunden -> Enter/A"), this.Taste("vk0Dsc1C", 60, 1000)
            if online {
                this.Log("E-Prompt am Bett gefunden")
                break
            }
            ; Jeder Spawnpunkt: Lebensleiste erst lange weg, dann stabil wieder da
            hudDa := this.Finde(this.HUD_LEBEN) ? 1 : 0
            if hudDa != hudVorher
                this.Log("Lebensleiste " (hudDa ? "SICHTBAR" : "weg")), hudVorher := hudDa
            if hudDa {
                hudWegSeit := 0
                if warWeg {
                    hudDaSeit := hudDaSeit || A_TickCount
                    if A_TickCount - hudDaSeit >= this.HUD_STABIL
                        break
                }
            } else {
                hudDaSeit := 0
                hudWegSeit := hudWegSeit || A_TickCount
                if !warWeg && A_TickCount - hudWegSeit >= this.HUD_WEG_MIN
                    warWeg := true, this.Log("Leiste lange genug weg (Laden erkannt)")
            }
            ; Zur Fehlersuche: alle 20 s festhalten, was der Hub gerade von GTA sieht
            if A_TickCount - letztesBild > this.BILD_ALLE
                this.Bild("wartet auf Online"), letztesBild := A_TickCount
            this.Schlaf(100)
            if !this.Pad {
                this.Taste("vk44sc020", 70, 500)         ; D (Mansion: Richtung Bett, damit E erscheint)
            } else {
                ; Controller: GTA zeigt "Weiter" mit A-Symbol -> der ↵-String greift nicht.
                ; Solange die Leiste fehlt (Laden/Hinweise), alle 5 s A.
                if !hudDa && A_TickCount - letzteA >= this.A_ALLE {
                    this.Log("A gedrückt (Leiste fehlt)")
                    this.Taste("vk0Dsc1C", 60, 300)
                    letzteA := A_TickCount
                }
                this.RSleep(500)
            }
            if A_TickCount - StartTime > MaxWaitingTime
                return false
        }
        return true                                      ; in der Lobby bleiben, kein Job
    }

    ; ==========================================================================
    ; PROTOKOLL (Daten\hub-protokoll.txt) + Kontrollbild (Daten\gta-start-bild.bmp)
    ; ==========================================================================

    ; nr = neue Stufe in der Hub-Liste (0 = Unterschritt der aktuellen Stufe)
    static Stufe(text, nr := 0) {
        this.Schritt := text
        g := this.FensterGroesse()
        this.Log("-> " text (g[1] ? "   (GTA-Fenster " g[1] "x" g[2] ")" : ""))
        if nr
            this.StufeBeginnt(nr, text)
        else
            this.Zuletzt := text
    }

    static StufeBeginnt(nr, text) {
        this.StufeNr := nr
        this.StufeAb[nr] := A_TickCount
        this.Zuletzt := text
    }

    static StufenReset() {
        this.StufeNr := 0
        this.StufeAb := []
        this.StufeAb.Length := this.STUFEN.Length
        loop this.STUFEN.Length
            this.StufeAb[A_Index] := 0
        this.StufeBis := 0
        this.Zuletzt := ""
    }

    ; Innengröße des GTA-Fensters, [0, 0] wenn es (noch) keins gibt.
    ; Achtung AHK v2: schlägt WinGetClientPos fehl, sind die &-Variablen danach
    ; UNGESETZT (auch wenn sie vorher 0 waren) -> deshalb hier gekapselt.
    static FensterGroesse() {
        try {
            WinGetClientPos(, , &cw, &ch, this.EXE)
            return [cw, ch]
        }
        return [0, 0]
    }

    ; zeigen = auch im Hub bei der aktuellen Stufe anzeigen (Kontrollbilder nicht)
    static Log(text, zeigen := true) {
        if zeigen && SubStr(text, 1, 3) != "-> "
            this.Zuletzt := text
        Protokoll(Format("GTA-Start +{:4}s  {}{}", (A_TickCount - this.Beginn) // 1000, text,
            this.Pad ? (WinActive(this.EXE) ? "   [GTA hat Fokus]" : "") : ""))
    }

    ; Nimmt GTA jetzt frisch auf und speichert das Bild (überschreibt das letzte).
    ; Letzter SavePic-Parameter 1 = neu aufnehmen. Mit 0 kam das Bild der letzten
    ; Suche – die Menü-Bilder vom 05.12. zeigten so nur den Story-Modus ohne Menü.
    static Bild(grund, datei := "") {
        datei := datei = "" ? this.BILD_DATEI : datei
        try {
            if this.Pad {
                if !this.Gebunden
                    return
                WinGetPos(&x, &y, &w, &h, "ahk_id " this.Gebunden)
                FindText().SavePic(datei, x, y, x + w - 1, y + h - 1, 1)
            } else {
                FindText().SavePic(datei, 0, 0, 0, 0, 1)
            }
            SplitPath(datei, &name)
            this.Log("Kontrollbild " name " (" grund ")", false)
        }
    }

    ; ==========================================================================
    ; HILFSFUNKTIONEN (wie im Arena-War-Skript)
    ; ==========================================================================

    ; Tastatur: Bildschirm durchsuchen (GTA ist vorne) – wie im Original.
    ; Controller: direkt im GTA-Fenster suchen (PrintWindow, BindWindow-Modus 4),
    ; klappt auch, wenn GTA verdeckt ist. (Modus 2 liefert bei GTA nur Schwarz.)
    static Finde(text) {
        if !this.Pad
            return FindText(&x, &y, 0, 0, 4000, 4000, 0, 0, text)
        h := WinExist(this.EXE)
        if !h
            return 0
        if h != this.Gebunden {
            FindText().BindWindow(h, 4)
            this.Gebunden := h
        }
        return FindText(&x, &y, 0, 0, 0, 0, 0, 0, text)
    }
    static FindeLang(en, de) => this.Finde(en) || this.Finde(de)

    ; Tastatur: Send {k Down}, RSleep(halten), Send {k Up}, RSleep(warten)
    ; Controller: gleicher Knopf am virtuellen Controller (mind. 100 ms), dann RSleep(warten)
    static Taste(k, halten, warten) {
        Critical("On")                       ; Haltezeit nicht durch Hub-Timer verlängern
        if this.Pad {
            try this.Pad.Tap(this.PADTASTE[k], Max(this.Zufall(halten), this.PAD_HALTEN))
            catch as e {
                Critical("Off")
                throw GtaStartStopp("Controller-Fehler: " e.Message)
            }
        } else {
            Send("{" k " Down}")
            Sleep(this.Zufall(halten))
            Send("{" k " Up}")
        }
        Critical("Off")
        this.RSleep(warten)
    }

    ; RSleep aus dem Arena-War-Skript: ±10 % (mindestens ±10 ms), nie unter 10 ms
    static Zufall(target) {
        varianz := (target * 0.1 > 10) ? (target * 0.1) : 10
        return Max(10, Integer(Random(target - varianz, target + varianz)))
    }
    static RSleep(target) => this.Schlaf(this.Zufall(target))

    ; Sleep, das alle 100 ms auf Stopp und auf das Zeitlimit schaut
    ; (Controller: und GTA im Hintergrund hält)
    static Schlaf(ms) {
        bis := A_TickCount + ms
        loop {
            if this.Abbruch
                throw GtaStartStopp("Gestoppt")
            if A_TickCount > this.Ende
                throw GtaStartStopp("Nach 15 min aufgegeben (" this.Schritt ")")
            if this.Pad
                this.FokusWache()
            rest := bis - A_TickCount
            if rest <= 0
                return
            Sleep(Min(100, rest))
        }
    }

    ; Controller-Modus: GTA holt sich beim Erscheinen des Fensters selbst den Fokus –
    ; dann landet, was du gerade tippst, in GTA. Das wird sofort zurückgedreht:
    ; GTA nach hinten, dein letztes Fenster wieder nach vorne.
    ; Tabbst DU später selbst rein (Klick/Alt+Tab), darfst du zuschauen – nur nichts
    ; drücken, sonst kommt der Ablauf durcheinander (05.12.: vorher hat der Hub dich
    ; 15x in 5 s rausgeworfen).
    ; Minimiert darf GTA nicht sein (dann gibt es kein Bild) -> ohne Fokus zurückholen.
    ; Fokus geht nie an die Taskleiste – das hat unter Windows 11 das Startmenü geöffnet.
    ; Ziel ist dein zuletzt benutztes Fenster, sonst das oberste normale Fenster.
    static FokusWache() {
        h := WinExist(this.EXE)
        aktiv := WinExist("A")
        if h && !this.FensterSeit
            this.FensterSeit := A_TickCount
        if h && WinGetMinMax("ahk_id " h) = -1
            DllCall("ShowWindow", "Ptr", h, "Int", 4)        ; SW_SHOWNOACTIVATE
        if !h || aktiv != h {
            if aktiv && this.Brauchbar(aktiv)
                this.VorherFenster := aktiv
            if this.NutzerDrin
                this.NutzerDrin := false, this.Log("Du bist wieder raus aus GTA")
            return
        }
        if this.NutzerDrin
            return
        ; GTA ist vorne: Hast du selbst reingetabbt? (Fenster schon länger da + gerade
        ; eben Maus/Tastatur von dir) -> zuschauen lassen
        if A_TickCount - this.FensterSeit > this.FOKUS_GRAB && A_TimeIdlePhysical < 1000 {
            this.NutzerDrin := true
            this.Log("Du schaust in GTA rein – Start läuft weiter, bitte nichts drücken")
            return
        }
        ziel := (this.VorherFenster && WinExist("ahk_id " this.VorherFenster) && this.Brauchbar(this.VorherFenster))
            ? this.VorherFenster : this.NaechstesFenster(h)
        name := "nichts (GTA nur nach hinten)"
        try name := WinGetProcessName("ahk_id " ziel)
        this.Log("GTA hatte den Fokus -> nach hinten, zurück zu " name)
        try WinMoveBottom("ahk_id " h)
        if ziel
            try WinActivate("ahk_id " ziel)
        Info(Ue("GTA startet im Hintergrund – reinschauen geht, aber bitte nichts drücken"), 3000)
    }

    ; Ein Fenster, zu dem man den Fokus zurückgeben darf: sichtbar, mit Titel, kein
    ; Tool-Fenster, nicht Taskleiste/Startmenü/Desktop, nicht GTA oder dessen Launcher
    static Brauchbar(hw) {
        try {
            if !DllCall("IsWindowVisible", "Ptr", hw) || WinGetMinMax("ahk_id " hw) = -1
                return false
            if WinGetTitle("ahk_id " hw) = "" || (WinGetExStyle("ahk_id " hw) & 0x80)   ; WS_EX_TOOLWINDOW
                return false
            if WinGetClass("ahk_id " hw) ~= "^(Shell_TrayWnd|Shell_SecondaryTrayWnd|Progman|WorkerW|Windows\.UI\.Core\.CoreWindow)$"
                return false
            if WinGetProcessName("ahk_id " hw) ~= "i)^(GTA5_Enhanced|GTA5|PlayGTAV|Launcher|LauncherLauncher|SocialClubHelper"
                . "|RockstarService|RockstarErrorHandler|StartMenuExperienceHost|SearchHost|ShellExperienceHost)\.exe$"
                return false
            cloaked := 0                                        ; unsichtbare UWP-Fenster
            DllCall("dwmapi\DwmGetWindowAttribute", "Ptr", hw, "UInt", 14, "UInt*", &cloaked, "UInt", 4)
            return !cloaked
        }
        return false
    }

    ; Oberstes brauchbares Fenster (Z-Reihenfolge, wie Alt+Tab)
    static NaechstesFenster(gta) {
        for hw in WinGetList()
            if hw != gta && this.Brauchbar(hw)
                return hw
        return 0
    }

    ; Tastatur: Maus aus dem Bild (wie im Original). Controller: Maus gehört dir.
    static ParkMouse() {
        if !this.Pad
            MouseMove(15, A_ScreenHeight // 2, Random(3, 6))
        this.RSleep(120)
    }

    ; ApplyRequiredGTASettings – vorher wird die aktuelle settings.xml gesichert.
    ; Solange ein Zurückschreiben noch offen ist (Marker-Datei), bleibt die alte
    ; Sicherung stehen – sonst stünden darin evtl. schon die Start-Werte.
    static EinstellungenSetzen() {
        this.Gesichert := false
        if !FileExist(this.SETTINGS)
            return
        GtaEinstellungen.Abgleichen()        ; im Spiel geänderte Einstellungen vorher übernehmen
        try {
            if !FileExist(this.MARKER) || !FileExist(this.SETTINGS_VORHER)
                FileCopy(this.SETTINGS, this.SETTINGS_VORHER, true)
            DirCreate(A_ScriptDir "\Daten")
            try FileDelete(this.MARKER)
            FileAppend("GTA wurde vom Hub mit Start-Einstellungen gestartet: " A_Now, this.MARKER, "UTF-8")
            this.Gesichert := true
        }
        this.XmlWert("ScreenWidth", "1920")
        this.XmlWert("ScreenHeight", "1080")
        this.XmlWert("Windowed", "2")
        this.XmlWert("PauseOnFocusLoss", "0")     ; neu: Story läuft im Hintergrund weiter
        this.XmlWert("FrameLimit", "30")
    }

    static XmlWert(tag, wert) {
        try xml := FileRead(this.SETTINGS, "CP0")
        catch
            return false
        xml := RegExReplace(xml, '<' tag ' value="[^"]*" />', '<' tag ' value="' wert '" />')
        FileDelete(this.SETTINGS)
        FileAppend(xml, this.SETTINGS, "CP0")
        return true
    }

    ; Woher deine Einstellungen kommen: die verewigte Kopie im Hub, sonst die Sicherung
    static Quelle => FileExist(GtaEinstellungen.DATEI) ? GtaEinstellungen.DATEI : this.SETTINGS_VORHER

    ; Deine Einstellungen zurückschreiben, solange dieser Start die Datei verändert hat.
    ; Passiert am Ende des Starts und nach dem Beenden von GTA (NachGtaEnde) – plus beim
    ; nächsten Hub-Start, falls der PC dazwischen aus war.
    ; NICHT früher: GTA liest die settings.xml nach dem Fenster nochmal (gesehen ~8 s
    ; danach). Stand dann schon PauseOnFocusLoss=1 drin, hat GTA im Hintergrund den
    ; Controller ignoriert und blieb im Hauptmenü hängen (05.12.).
    static Zurueckschreiben(grund) {
        if !this.Gesichert || !FileExist(this.Quelle)
            return
        try {
            FileCopy(this.Quelle, this.SETTINGS, true)
            this.Log("Deine Einstellungen zurück in settings.xml (" grund ")")
        }
    }

    ; Ende des Starts: deine Werte zurück – nur "Pause im Hintergrund" bleibt aus, solange
    ; dieses GTA läuft (falls GTA nochmal liest, soll Cashflow im Hintergrund weiter
    ; funktionieren). Nach dem Beenden schreibt NachGtaEnde deine Datei komplett zurück,
    ; die Marker-Datei bleibt bis dahin stehen.
    static EinstellungenZurueck() {
        war := this.Gesichert
        this.Zurueckschreiben("Ende des Starts")
        if war && this.GtaDa && this.XmlWert("PauseOnFocusLoss", "0")
            this.Log("Pause im Hintergrund bleibt aus, bis GTA zu ist")
        this.Gesichert := false
    }

    ; GTA + alles, was dranhängt – gleiche Liste wie in deiner Restart-Routine
    ; (restartGTA), plus GTA5.exe (altes GTA) und der BattlEye-Starter von GTA.
    static PROZESSE := ["LauncherLauncher.exe", "Launcher.exe", "PlayGTAV.exe", "RockstarService.exe",
        "RockstarErrorHandler.exe", "SocialClubHelper.exe", "GTA5_Enhanced.exe", "GTA5.exe",
        "GTA5_Enhanced_BE.exe"]
    static STEAM_APP := 3240220

    ; Launcher-Fenster sanft, dann alle Prozesse aus der Liste hart (jede Instanz).
    static Schliessen() {
        try WinClose("ahk_class Rockstar Games Launcher")
        try WinClose("ahk_class UnrealWindow ahk_exe EpicGamesLauncher.exe")
        offen := this.GtaProzesse()
        for name in this.PROZESSE
            for p in offen
                if p.Name = name
                    try ProcessClose(p.Pid)
    }

    ; Welche Prozesse aus PROZESSE laufen gerade? -> [{Name, Pid}, ...]
    ; "Launcher.exe" heißen viele Programme -> nur der aus dem Rockstar-Ordner zählt.
    static GtaProzesse() {
        wo := ""
        for name in this.PROZESSE
            wo .= (wo = "" ? "" : " OR ") "Name = '" name "'"
        liste := []
        try {
            for p in ComObjGet("winmgmts:").ExecQuery("SELECT Name, ProcessId, ExecutablePath FROM Win32_Process WHERE " wo) {
                pfad := ""
                try pfad := String(p.ExecutablePath)
                if p.Name = "Launcher.exe" && !InStr(pfad, "\Rockstar Games\")
                    continue
                liste.Push({Name: p.Name, Pid: p.ProcessId})
            }
        }
        return liste
    }

    ; Führt Steam GTA noch als laufend? (Steam schreibt das in die Registry.)
    static SteamGtaLaeuft() {
        k := "HKCU\Software\Valve\Steam"
        return RegRead(k "\Apps\" this.STEAM_APP, "Running", 0) = 1
            || RegRead(k, "RunningAppID", 0) = this.STEAM_APP
    }

    ; Vor jedem Start: alles zu, was zu GTA gehört, und warten, bis es wirklich weg ist
    ; (Prozesse max. 30 s, Steam max. 60 s). So kann "läuft bereits" nicht passieren.
    static AllesZu(launcher) {
        offen := this.GtaProzesse()
        if offen.Length || WinExist(this.EXE) {
            namen := Map()
            for p in offen
                namen[p.Name] := 1
            liste := ""
            for n in namen
                liste .= (liste = "" ? "" : ", ") n
            this.Stufe("Schließe vorher alles von GTA (" (liste = "" ? "Fenster" : liste) ")")
            GtaTon.Laut()                    ; Windows merkt sich "stumm" sonst fürs nächste GTA
            this.Schliessen()
            bis := A_TickCount + 30000
            while (rest := this.GtaProzesse()).Length {
                if A_TickCount > bis {
                    this.Log("Nach 30 s noch offen: " rest.Length " Prozess(e) – weiter")
                    break
                }
                this.Schliessen()
                this.Schlaf(500)
            }
            this.Log("GTA-Prozesse zu")
        }
        if launcher = 1 || !this.SteamGtaLaeuft()
            return
        this.Stufe("Warte, bis Steam GTA als beendet erkennt")
        bis := A_TickCount + 60000
        while this.SteamGtaLaeuft() {
            if A_TickCount > bis
                throw GtaStartStopp("Steam führt GTA nach 60 s noch als laufend – GTA-Start abgebrochen")
            this.Schlaf(500)
        }
        this.Log("Steam: GTA beendet")
    }

    ; Läuft alle paar Sekunden im Hub: Ist das vom Hub gestartete GTA wieder zu,
    ; deine Einstellungen nochmal zurückschreiben (falls GTA beim Beenden seine
    ; 1920er-Werte in die settings.xml geschrieben hat). Klappt auch, wenn der Hub
    ; zwischendurch zu war – dann beim nächsten Hub-Start.
    static NachGtaEnde() {
        if this.Laeuft || !FileExist(this.MARKER) || this.GtaDa
            return
        if FileExist(this.Quelle) {
            try FileCopy(this.Quelle, this.SETTINGS, true)
            Protokoll("GTA ist zu -> deine Einstellungen in settings.xml geschrieben")
        }
        try FileDelete(this.MARKER)
    }
}
