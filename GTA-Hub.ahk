#Requires AutoHotkey v2.0 64-bit
#SingleInstance Off          ; alte Instanz beendet der Hub selbst – erst als Admin (siehe unten)
#UseHook
;@Ahk2Exe-SetName GTA Hub
;@Ahk2Exe-SetDescription GTA Hub
;@Ahk2Exe-SetVersion 1.0.0

/*
==============================================================================
GTA HUB – deine GTA-Skripte in einem Fenster
==============================================================================
  Cashflow        – Crew losschicken & Safes abräumen, Anti-AFK (früher DuWEISSTesSELBER)
                    per virtuellem Controller im Hintergrund, startet GTA bei Bedarf selbst
  Arena-Grind     – Einstellungen + Start deines Arena-War-Skripts (v1, läuft für sich),
                    gespeicherte Spieler verwalten und als Helper/Winner 2 einsetzen
  Makros          – F1 Snacks, F2 Panzerung, F3 Auto einlagern, F5/F6 Sparrow bestellen/einlagern (F4 frei für Alt+F4)
                    (1:1 aus GTAHotkeys.ahk, greift nur wenn GTA läuft)
  Einstellungen   – deine GTA-settings.xml, sicher im Hub gespeichert

Autostart: GTA-Hub.ahk /hintergrund -> startet unsichtbar, nur Tray-Symbol.
Das X schließt das Fenster nur – der Hub läuft im Tray weiter (Beenden: Rechtsklick).
Umschalt+F11: Hub öffnen bzw. wieder weg und zurück zu GTA.
Protokoll: Daten\hub-protokoll.txt

Ordner: Module\ (alle Module, auch Arena War), Lib\ (FindText, ViGEm-DLL + Treiber-Installer),
Daten\ (Einstellungen, Protokoll, Arena-War-Daten).
Als .exe (Beta für Freunde): GTA-Hub.ahk mit Ahk2Exe kompilieren – DLL und Installer
stecken dann in der .exe (FileInstall).
==============================================================================
*/

; Aufruf mit /hintergrund (Windows-Autostart): Hub startet unsichtbar, nur Tray-Symbol
global START_VERSTECKT := false
for arg in A_Args
    if arg = "/hintergrund"
        START_VERSTECKT := true

; --- AUTO-ADMIN (BlockInput braucht Adminrechte) – Startargumente werden mitgegeben ---
if !A_IsAdmin {
    weiter := ""
    for arg in A_Args
        weiter .= ' "' arg '"'
    ; (Klammern nötig: "try ... else" wäre in v2 sonst das Else vom Try)
    if A_IsCompiled {                        ; .exe startet sich selbst neu
        try Run('*RunAs "' A_ScriptFullPath '" /restart' weiter)
    } else {
        try Run('*RunAs "' A_AhkPath '" /restart "' A_ScriptFullPath '"' weiter)
    }
    ExitApp()
}

; Wie #SingleInstance Force, nur erst jetzt (als Admin): Ein normaler Start dürfte den
; laufenden Admin-Hub gar nicht schließen – dann hing AutoHotkey in einer Rückfrage.
AlteInstanzenBeenden() {
    dhw := A_DetectHiddenWindows
    DetectHiddenWindows(true)
    eigene := DllCall("GetCurrentProcessId")
    for hw in WinGetList(A_ScriptFullPath " ahk_class AutoHotkey") {
        pid := WinGetPID("ahk_id " hw)
        if pid = eigene
            continue
        try WinClose("ahk_id " hw)           ; normales Ende, alte Instanz protokolliert es
        if !ProcessWaitClose(pid, 3)
            continue
        try ProcessClose(pid)                ; hängt -> hart beenden
    }
    DetectHiddenWindows(dhw)
}
AlteInstanzenBeenden()

GroupAdd("GTA", "ahk_exe GTA5_Enhanced.exe")
GroupAdd("GTA", "ahk_exe GTA5.exe")
global GTA := "ahk_group GTA"
global DLL_PFAD := A_ScriptDir "\Lib\ViGEmClient.dll"
; Als .exe: die DLL steckt in der .exe und wird beim ersten Start daneben ausgepackt
if A_IsCompiled && !FileExist(DLL_PFAD) {
    try {
        DirCreate(A_ScriptDir "\Lib")
        FileInstall "Lib\ViGEmClient.dll", DLL_PFAD, 1
    }
}
; Logo: Tray, Hub-Fenster und Taskleiste (in der .exe steckt es über Ahk2Exe)
;@Ahk2Exe-SetMainIcon Lib\GTA-Hub.ico
if !A_IsCompiled && FileExist(A_ScriptDir "\Lib\GTA-Hub.ico")
    TraySetIcon(A_ScriptDir "\Lib\GTA-Hub.ico")

#Include %A_ScriptDir%\Lib\UI.ahk
#Include %A_ScriptDir%\Lib\Sprache.ahk
#Include %A_ScriptDir%\Lib\ViGEm.ahk
#Include %A_ScriptDir%\Lib\Overlay.ahk
#Include %A_ScriptDir%\Lib\FindText.ahk
#Include %A_ScriptDir%\Module\GtaStart.ahk
#Include %A_ScriptDir%\Module\GtaTon.ahk
#Include %A_ScriptDir%\Module\GtaEinstellungen.ahk
#Include %A_ScriptDir%\Module\Cashflow.ahk
#Include %A_ScriptDir%\Module\Makros.ahk
#Include %A_ScriptDir%\Module\ArenaGrind.ahk

OnExit(AufraeumenBeimBeenden)

; Ohne DLL bleibt nur der Tastatur-Weg (GTA vorne, Eingaben kurz gesperrt)
if !FileExist(DLL_PFAD)
    Cashflow.Modus := "tastatur"

ArenaGrind.Pruefen()
global HubVorher := 0                    ; Fenster-Zustand vor einem GTA-Start
GtaStart.NachGtaEnde()                   ; offenes Zurückschreiben erledigen, falls GTA schon zu ist
GtaEinstellungen.Sicherstellen()         ; deine GTA-Einstellungen im Hub (Daten\GTA-Einstellungen.xml)
global Hub := HubErstellen()
SeiteZeigen("cashflow")

A_IconTip := "GTA Hub"
TrayMenuBauen()
Protokoll("Hub gestartet" (START_VERSTECKT ? " im Hintergrund" : "") " (PID " DllCall("GetCurrentProcessId") ")")
SetTimer(HubAktualisieren, 500)
SetTimer(() => ArenaGrind.Pruefen(), 2000)
SetTimer(() => (GtaStart.NachGtaEnde(), GtaEinstellungen.PauseAus()), 5000)   ; nach GTA-Ende: Einstellungen zurück, Pause aus
SetTimer(() => GtaTon.Pruefen(), 300)          ; GTA im Hintergrund stumm, vorne laut
SetTimer(HookWache, 1000)                        ; Makro-Tasten auch dann, wenn GTA nach dem Hub startet
HubAktualisieren()

; ==============================================================================
; HOTKEYS – nur Makros (alles andere läuft über den Hub)
; ==============================================================================

#HotIf Makros.Bereit
F1::Makros.Makro(1)
F2::Makros.Makro(2)
F3::Makros.Makro(3)
F5::Makros.Makro(4)          ; F4 bleibt frei (Alt+F4)
F6::Makros.Makro(5)
#HotIf

; Hub öffnen / wieder weg (zurück zu GTA): Umschalt+F11.
; Frei lassen: Umschalt+F10 (Steam-Overlay), Strg+Umschalt+H (Steam).
+F11::HubUmschalten()

; ==============================================================================
; GUI AUFBAUEN
; ==============================================================================

HubErstellen() {
    h := {}
    BREITE := 860, HOEHE := 620
    BY := HOEHE - 108                    ; y der Button-Reihe
    CX := 204, CW := BREITE - CX - 28    ; Inhaltsbereich (628 px)
    GAP := 11, SP := (CW - 2 * GAP) // 3 ; 3 Spalten
    x1 := CX, x2 := CX + SP + GAP, x3 := CX + 2 * (SP + GAP)
    halb := (CW - 8) // 2

    g := Gui("+MinimizeBox -MaximizeBox", "GTA Hub")
    g.BackColor := Farbe.BG
    g.OnEvent("Close", HubSchliessen)
    h.Gui := g
    h.Seiten := Map()
    h.Seite := ""
    ; Jedes Modul hat seine Farbe: Streifen in der Navigation und am Seitenkopf
    h.Akzent := Map("cashflow", Farbe.GRUEN, "arena", Farbe.VIOLETT,
                    "makros", Farbe.BLAU, "einstellungen", Farbe.ORANGE)

    ; Control zur aktuellen Seite hinzufügen (für Seitenwechsel)
    A(typ, opt, txt := "") {
        ctl := g.Add(typ, opt, txt)
        h.Seiten[h.AktSeite].Push(ctl)
        return ctl
    }
    NeueSeite(name) {
        h.AktSeite := name
        h.Seiten[name] := []
    }
    h.Kacheln := []                      ; Cashflow-Kacheln (während des GTA-Starts ausgeblendet)
    kachel(x, y, label, wertFarbe := "") {
        g.SetFont("s8 w600 c" Farbe.LEISE, "Segoe UI")
        h.Kacheln.Push(A("Text", "x" x " y" y " w" SP, Ue(label)))
        g.SetFont("s14 w600 c" (wertFarbe != "" ? wertFarbe : Farbe.TEXT), "Segoe UI")
        h.Kacheln.Push(wert := A("Text", "x" x " y+2 w" SP, "–"))
        return wert
    }
    ; Seitenkopf: farbiger Streifen + Titel + Untertitel
    titel(text, unter, akzent) {
        A("Text", "x192 y22 w4 h42 Background" akzent)
        g.SetFont("s17 w700 c" Farbe.TEXT, "Segoe UI")
        A("Text", "x" CX " y18 w" CW, text)
        g.SetFont("s9 w400 c" Farbe.GEDIMMT, "Segoe UI")
        A("Text", "x" CX " y+0 w" CW, unter)
    }
    knopf(x, y, w, text, bg, fg := "FFFFFF", hoch := 44, groesse := 10) {
        g.SetFont("s" groesse " w700", "Segoe UI")
        return A("Text", "x" x " y" y " w" w " h" hoch " 0x200 Center Background" bg " c" fg, text)
    }
    fuss(text) {
        g.SetFont("s8 w400 c" Farbe.LEISE, "Segoe UI")
        A("Text", "x" CX " y" (HOEHE - 34) " w" CW, text)
    }
    label(x, y, w, text) {
        g.SetFont("s8 w600 c" Farbe.LEISE, "Segoe UI")
        return A("Text", "x" x " y" y " w" w, text)
    }

    ; ==========================================================================
    ; SEITENLEISTE
    ; ==========================================================================
    g.SetFont("s14 w800 c" Farbe.TEXT, "Segoe UI")
    g.Add("Text", "x22 y20 w150", "GTA HUB")
    g.SetFont("s8 w400 c" Farbe.LEISE, "Segoe UI")
    g.Add("Text", "x22 y+0 w150", Ue("Deine GTA-Skripte"))

    ; Aktive Seite: farbiger Streifen links. Rechts: Status-Punkt des Moduls.
    h.Nav := Map()
    navEintrag(key, text, y) {
        balken := g.Add("Text", "x12 y" y " w3 h36 Hidden Background" h.Akzent[key])
        g.SetFont("s10 w600", "Segoe UI")
        nt := g.Add("Text", "x15 y" y " w133 h36 0x200 Background" Farbe.BG " c" Farbe.GEDIMMT, "   " Ue(text))
        g.SetFont("s9 w700", "Segoe UI")
        np := g.Add("Text", "x148 y" y " w24 h36 0x200 Center Background" Farbe.BG " c" Farbe.AUS, "")
        nt.OnEvent("Click", SeiteZeigen.Bind(key))
        np.OnEvent("Click", SeiteZeigen.Bind(key))
        h.Nav[key] := [nt, np, balken]
    }
    navEintrag("cashflow", "Cashflow", 84)
    navEintrag("arena", "Arena-Grind", 124)
    navEintrag("makros", "Makros", 164)
    navEintrag("einstellungen", "Einstellungen", 204)

    g.Add("Progress", "x184 y0 w1 h" HOEHE " Background" Farbe.LINIE, 0)      ; Trennlinie

    ; GTA starten (wie aus Steam/Epic) – grün, solange GTA nicht läuft
    ; GTA + Launcher schließen (wie in der Restart-Routine) – rot, solange GTA läuft
    g.SetFont("s9 w700", "Segoe UI")
    h.GtaAn := g.Add("Text", "x16 y" (HOEHE - 196) " w152 h32 0x200 Center Background" Farbe.BG2 " c" Farbe.AUS, Ue("▶  GTA starten"))
    h.GtaAn.OnEvent("Click", GtaStartenKlick)
    h.GtaZu := g.Add("Text", "x16 y" (HOEHE - 156) " w152 h32 0x200 Center Background" Farbe.BG2 " c" Farbe.AUS, Ue("⏻  GTA schließen"))
    h.GtaZu.OnEvent("Click", GtaSchliessenKlick)

    g.SetFont("s9 w600", "Segoe UI")
    h.PadStatus := g.Add("Text", "x22 y" (HOEHE - 108) " w150 c" Farbe.GEDIMMT, "● Controller")
    h.PadStatus.OnEvent("Click", (*) => ControllerHilfe())
    g.SetFont("s9 w400", "Segoe UI")
    h.Oben := g.Add("Text", "x22 y+12 w150 c" Farbe.GEDIMMT, "○  " Ue("Immer oben"))
    h.Oben.OnEvent("Click", ObenKlick)
    h.Overlay := g.Add("Text", "x22 y+8 w150 c" Farbe.GEDIMMT, "○  " Ue("Mini-Overlay"))
    h.Overlay.OnEvent("Click", OverlayKlick)
    ; Sprache: aktive leuchtet, Klick baut das Fenster sofort neu (Cashflow läuft weiter)
    h.SpracheDe := g.Add("Text", "x22 y+8 w26 c" Farbe.GEDIMMT, "DE")
    g.Add("Text", "x+0 yp w14 Center c" Farbe.AUS, "|")
    h.SpracheEn := g.Add("Text", "x+0 yp w26 Center c" Farbe.GEDIMMT, "EN")
    h.SpracheDe.OnEvent("Click", (*) => SpracheWechseln("de"))
    h.SpracheEn.OnEvent("Click", (*) => SpracheWechseln("en"))

    ; ==========================================================================
    ; SEITE: Cashflow
    ; ==========================================================================
    NeueSeite("cashflow")
    titel("Cashflow", Ue("Crew losschicken (Hangar, Lager, Agenten) · Safes abräumen · Anti-AFK"), h.Akzent["cashflow"])

    g.SetFont("s15 w700 c" Farbe.GEDIMMT, "Segoe UI")
    h.Status := A("Text", "x" CX " y86 w" CW, Ue("● Bereit"))
    h.Prog := A("Progress", "x" CX " y+10 w" CW " h6 Background" Farbe.LINIE " c" Farbe.AUS " Range0-100", 0)
    h.ProgFarbe := ""

    h.Letzter   := kachel(x1, 158, "LETZTER RUN", Farbe.GRUEN)
    h.Naechster := kachel(x2, 158, "NÄCHSTER RUN", Farbe.BLAU)
    h.Noch      := kachel(x3, 158, "NOCH", Farbe.BLAU)
    h.Safes     := kachel(x1, 228, "SAFES", Farbe.GELB)
    h.AFK       := kachel(x2, 228, "ANTI-AFK", Farbe.VIOLETT)
    h.Anzahl    := kachel(x3, 228, "RUNS")

    ; GTA-Start: Stufen-Liste an Stelle der Kacheln (nur während des Starts und nach
    ; einem Fehlschlag). Je Zeile: Symbol · Stufe · letzte Meldung · Dauer
    h.Stufen := [], h.StufenSicht := ""
    for i, name in GtaStart.STUFEN {
        y := 152 + (i - 1) * 24
        g.SetFont("s10 w700", "Segoe UI")
        ic := A("Text", "x" CX " y" y " w20 c" Farbe.AUS, "○")
        g.SetFont("s10 w600", "Segoe UI")
        nm := A("Text", "x" (CX + 22) " y" y " w196 c" Farbe.AUS, Ue(name))
        g.SetFont("s9 w400", "Segoe UI")
        dt := A("Text", "x" (CX + 222) " y" (y + 1) " w" (CW - 222 - 64) " 0x4000 c" Farbe.GEDIMMT, "")
        g.SetFont("s10 w600", "Segoe UI")
        zt := A("Text", "x" (CX + CW - 60) " y" y " w60 Right c" Farbe.AUS, "")
        h.Stufen.Push({Icon: ic, Name: nm, Detail: dt, Zeit: zt})
    }

    ; START: alle Wege immer sichtbar – was gerade nicht geht, ist ausgegraut
    label(CX, 312, CW, "START")
    h.BtnDirekt := knopf(x1, 330, SP, "▶  Cashflow", Farbe.BG2, Farbe.AUS, 48, 11)
    h.BtnSkip   := knopf(x2, 330, SP, Ue("⏭  Nach Cooldown"), Farbe.BG2, Farbe.AUS, 48, 11)
    h.BtnGta    := knopf(x3, 330, SP, "▶  GTA + Cashflow", Farbe.BG2, Farbe.AUS, 48, 11)
    h.BtnDirekt.OnEvent("Click", StartModusKlick.Bind("direkt"))
    h.BtnSkip.OnEvent("Click", StartModusKlick.Bind("skip"))
    h.BtnGta.OnEvent("Click", StartModusKlick.Bind("gta"))
    g.SetFont("s9 w600 c" Farbe.GEDIMMT, "Segoe UI")
    h.StartHinweis := A("Text", "x" CX " y392 w" CW " h40", "")

    h.BtnAbbr  := knopf(CX, BY, halb, Ue("✕  Run abbrechen"), Farbe.BG2, Farbe.AUS)
    h.BtnStopp := knopf(CX + halb + 8, BY, halb, Ue("■  Stoppen"), Farbe.BG2, Farbe.AUS)
    h.BtnAbbr.OnEvent("Click", (*) => Cashflow.Abbrechen())
    h.BtnStopp.OnEvent("Click", (*) => Cashflow.Stopp())
    fuss(Ue("Alle {1} min ein Run  ·  Safes jeden {2}. Run  ·  Anti-AFK alle {3}–{4} s",
        Cashflow.INTERVALL // 60000, Cashflow.SAFE_ALLE, Cashflow.AFK_MIN // 1000, Cashflow.AFK_MAX // 1000))

    ; ==========================================================================
    ; SEITE: Arena-Grind
    ; ==========================================================================
    NeueSeite("arena")
    titel(Ue("Arena-Grind"), Ue("AP farmen mit 2–3 Accounts · dein Arena-War-Skript, läuft für sich allein"), h.Akzent["arena"])

    g.SetFont("s13 w700 c" Farbe.GEDIMMT, "Segoe UI")
    h.AwStatus := A("Text", "x" CX " y72 w" CW, Ue("○ Aus"))

    ; Segment-Umschalter: Launcher | Rolle | Spieler
    segment(x, y, w, wert, text, gruppe) {
        g.SetFont("s9 w600", "Segoe UI")
        sc := A("Text", "x" x " y" y " w" w " h32 0x200 Center Background" Farbe.BG2 " c" Farbe.GEDIMMT, text)
        sc.OnEvent("Click", ArenaSegmentKlick.Bind(gruppe, wert))
        h.AwSeg.Push([sc, gruppe, wert])
    }
    h.AwSeg := []
    label(CX, 106, 180, "LAUNCHER")
    label(CX + 206, 106, 300, Ue("ROLLE"))
    label(CX + 544, 106, 84, Ue("SPIELER"))
    segment(CX,       124, 92, 0, "Steam", "Launcher")
    segment(CX + 96,  124, 92, 1, "Epic", "Launcher")
    segment(CX + 206, 124, 104, "helper", "Helper", "Rolle")
    segment(CX + 314, 124, 104, "winner", "Winner", "Rolle")
    segment(CX + 422, 124, 104, "winner2", "Winner 2", "Rolle")
    segment(CX + 544, 124, 40, 2, "2", "Spieler")
    segment(CX + 588, 124, 40, 3, "3", "Spieler")
    g.SetFont("s8 w400 c" Farbe.LEISE, "Segoe UI")
    h.AwRollenHinweis := A("Text", "x" CX " y164 w" CW, "")

    ; Zwei Karten: wen der Winner einlädt. Name anklicken -> gespeicherten Spieler wählen.
    ; Der FindText-String steht komplett darunter (nur Anzeige – ändern über die Spieler-Liste).
    kartenW := (CW - 16) // 2
    karte(x, slot, titelText) {
        k := []
        k.Push(label(x, 192, kartenW, titelText))
        g.SetFont("s11 w600 c" Farbe.TEXT, "Segoe UI")
        name := A("Text", "x" x " y210 w" (kartenW - 38) " h32 0x200 Background" Farbe.BG2, "")
        name.OnEvent("Click", ArenaSpielerMenue.Bind(slot))
        g.SetFont("s10 w700", "Segoe UI")
        wahl := A("Text", "x" (x + kartenW - 34) " y210 w34 h32 0x200 Center Background" Farbe.VIOLETT_BG " c" Farbe.VIOLETT_HELL, "▾")
        wahl.OnEvent("Click", ArenaSpielerMenue.Bind(slot))
        g.SetFont("s8 w400 c" Farbe.VIOLETT_HELL, "Consolas")
        str := A("Edit", "x" x " y246 w" kartenW " h66 ReadOnly Multi -VScroll -E0x200 Background" Farbe.BG2, "")
        SendMessage(0xD3, 3, (6 << 16) | 6, str)
        SendMessage(0xD0, 0, KeinWortumbruch(), str)    ; EM_SETWORDBREAKPROC: Umbruch nach Zeichen
        k.Push(name, wahl, str)
        return k
    }
    h.AwBlockH1 := karte(CX, 1, "HELPER")
    h.AwBlockH2 := karte(CX + kartenW + 16, 2, Ue("WINNER 2  ·  nur bei 3 Spielern"))
    h.AwH1Name := h.AwBlockH1[2], h.AwH1String := h.AwBlockH1[4]
    h.AwH2Name := h.AwBlockH2[2], h.AwH2String := h.AwBlockH2[4]
    h.AwSichtKey := ""

    ; Gespeicherte Spieler: Liste + Neu / Bearbeiten / Löschen
    label(CX, 336, 300, Ue("GESPEICHERTE SPIELER"))
    h.AwNeu  := knopf(CX + CW - 300, 328, 96, Ue("+  Neu"), Farbe.VIOLETT_BG, Farbe.VIOLETT_HELL, 26, 9)
    h.AwBearb := knopf(CX + CW - 198, 328, 108, Ue("Bearbeiten"), Farbe.BTN_NORM, Farbe.TEXT, 26, 9)
    h.AwLoesch := knopf(CX + CW - 84, 328, 84, Ue("Löschen"), Farbe.BTN_NORM, Farbe.TEXT, 26, 9)
    h.AwNeu.OnEvent("Click", (*) => SpielerDialog())
    h.AwBearb.OnEvent("Click", (*) => ArenaListeAktion("bearbeiten"))
    h.AwLoesch.OnEvent("Click", (*) => ArenaListeAktion("loeschen"))
    g.SetFont("s9 w400 c" Farbe.TEXT, "Segoe UI")
    lv := A("ListView", "x" CX " y360 w" CW " h138 -Multi +Report -E0x200 +LV0x10000 Background" Farbe.BG2 " c" Farbe.TEXT,
        ["Name", Ue("Eingesetzt als"), Ue("FindText-String")])
    DllCall("uxtheme\SetWindowTheme", "Ptr", lv.Hwnd, "Str", "DarkMode_Explorer", "Ptr", 0)
    DllCall("uxtheme\SetWindowTheme", "Ptr", SendMessage(0x101F, 0, 0, lv), "Str", "DarkMode_ItemsView", "Ptr", 0)
    lv.OnEvent("DoubleClick", (lvc, zeile) => zeile ? SpielerDialog(lvc.GetText(zeile, 1)) : 0)
    lv.OnEvent("ContextMenu", ArenaListeKontext)
    h.AwListe := lv

    h.AwStart := knopf(x1, BY, SP, Ue("▶  Speichern + Start"), Farbe.BTN_START)
    h.AwStopp := knopf(x2, BY, SP, Ue("■  Beenden"), Farbe.BTN_STOPP)
    h.AwSpeichern := knopf(x3, BY, SP, Ue("Speichern"), Farbe.BTN_NORM, Farbe.TEXT)
    h.AwStart.OnEvent("Click", ArenaStartKlick)
    h.AwStopp.OnEvent("Click", (*) => ArenaGrind.Beenden())
    h.AwSpeichern.OnEvent("Click", ArenaSpeichernKlick)

    ; Fußzeile mit Links
    g.SetFont("s8 w600 c" Farbe.VIOLETT, "Segoe UI")
    lk1 := A("Text", "x" CX " y" (HOEHE - 34) " w100", Ue("FindText öffnen"))
    lk2 := A("Text", "x+18 yp w100", Ue("Voraussetzungen"))
    lk3 := A("Text", "x+18 yp w90", Ue("Ordner öffnen"))
    lk4 := A("Text", "x+18 yp w90", Ue("Skript wählen"))
    g.SetFont("s8 w400 c" Farbe.LEISE, "Segoe UI")
    A("Text", "x" (CX + CW - 176) " yp w176 Right", Ue("F2 = Panik: GTA + Skript zu"))
    lk1.OnEvent("Click", (*) => ArenaGrind.FindTextOeffnen())
    lk2.OnEvent("Click", (*) => MsgBox(Sprache.Aktiv = "en" ? ArenaGrind.VORAUSSETZUNGEN_EN : ArenaGrind.VORAUSSETZUNGEN,
        Ue("Arena-Grind – Voraussetzungen"), "Iconi Owner" Hub.Gui.Hwnd))
    lk3.OnEvent("Click", (*) => ArenaGrind.OrdnerOeffnen())
    lk4.OnEvent("Click", ArenaSkriptWaehlen)

    ; ==========================================================================
    ; SEITE: Makros
    ; ==========================================================================
    NeueSeite("makros")
    titel(Ue("Makros"), Ue("F-Tasten fürs Interaktionsmenü · F1–F3 1:1 aus GTAHotkeys.ahk · F5/F6 Sparrow"), h.Akzent["makros"])

    g.SetFont("s15 w700 c" Farbe.GEDIMMT, "Segoe UI")
    h.HkStatus := A("Text", "x" CX " y86 w" CW, Ue("● An"))

    y := 140
    for zeile in Makros.Liste {
        g.SetFont("s12 w700 c" Farbe.BLAU_HELL, "Segoe UI")
        A("Text", "x" CX " y" y " w64 h40 0x200 Center Background" Farbe.BLAU_BG, zeile[1])
        g.SetFont("s11 w400 c" Farbe.TEXT, "Segoe UI")
        A("Text", "x+16 yp w" (CW - 80) " h40 0x200", Ue(zeile[2]))
        y += 50
    }

    g.SetFont("s8 w400 c" Farbe.LEISE, "Segoe UI")
    A("Text", "x" CX " y" (y + 6) " w" CW,
        Ue("Greift nur, wenn GTA läuft – sonst bleiben die F-Tasten für andere Programme frei. Pausiert, solange "
        . "Arena-Grind läuft; während Cashflow kassiert, werden Makros übersprungen."))

    ; Schalter: der leuchtende Teil ist der aktuelle Zustand
    label(CX, BY - 18, CW, Ue("MAKROS"))
    h.HkAn  := knopf(CX, BY, halb, Ue("An"), Farbe.BG2, Farbe.LEISE)
    h.HkAus := knopf(CX + halb + 8, BY, halb, Ue("Aus"), Farbe.BG2, Farbe.LEISE)
    h.HkAn.OnEvent("Click", (*) => MakrosSetzen(true))
    h.HkAus.OnEvent("Click", (*) => MakrosSetzen(false))
    fuss(Ue("Jeder Tastendruck steht im Protokoll (Daten\hub-protokoll.txt)"))

    ; ==========================================================================
    ; SEITE: GTA-Einstellungen (Reiter Grundlegend / Erweitert)
    ; ==========================================================================
    NeueSeite("einstellungen")
    titel(Ue("GTA-Einstellungen"), Ue("Deine settings.xml – sicher im Hub gespeichert, nach jedem Hub-Start wieder hergestellt"),
        h.Akzent["einstellungen"])
    h.EsTab := "grund", h.EsGrund := [], h.EsErw := [], h.EsSeg := [], h.EsFeld := Map()
    h.EsFuellt := false, h.EsZeile := 0

    ; Reiter
    g.SetFont("s9 w700", "Segoe UI")
    h.EsTabGrund := A("Text", "x" CX " y74 w130 h32 0x200 Center Background" Farbe.BG2 " c" Farbe.GEDIMMT, Ue("Grundlegend"))
    h.EsTabErw := A("Text", "x+8 yp w130 h32 0x200 Center Background" Farbe.BG2 " c" Farbe.GEDIMMT, Ue("Erweitert"))
    h.EsTabGrund.OnEvent("Click", (*) => EsTabWechsel("grund"))
    h.EsTabErw.OnEvent("Click", (*) => EsTabWechsel("erw"))
    g.SetFont("s9 w600 c" Farbe.GEDIMMT, "Segoe UI")
    h.EsStatus := A("Text", "x" CX " y118 w" CW, "")

    ; --- Grundlegend ---
    esGrund(typ, opt, txt := "") {
        ctl := A(typ, opt, txt)
        h.EsGrund.Push(ctl)
        return ctl
    }
    esLabel(x, y, w, text) {
        g.SetFont("s8 w600 c" Farbe.LEISE, "Segoe UI")
        return esGrund("Text", "x" x " y" y " w" w, Ue(text))
    }
    esFeld(x, y, w, key) {
        g.SetFont("s10 w400 c" Farbe.TEXT, "Segoe UI")
        ed := esGrund("Edit", "x" x " y" y " w" w " h28 Number -E0x200 -Wrap Background" Farbe.BG2)
        SendMessage(0xD3, 3, (8 << 16) | 8, ed)          ; EM_SETMARGINS
        ed.OnEvent("Change", EsFeldAenderung.Bind(key))
        h.EsFeld[key] := ed
        return ed
    }
    esSegment(x, y, w, key, wert, text) {
        g.SetFont("s9 w600", "Segoe UI")
        sc := esGrund("Text", "x" x " y" y " w" w " h32 0x200 Center Background" Farbe.BG2 " c" Farbe.GEDIMMT, Ue(text))
        sc.OnEvent("Click", EsSegmentKlick.Bind(key, wert))
        h.EsSeg.Push([sc, key, wert])
    }
    paar := (SP - 8) // 2, segW := (CW - 24) // 4
    esLabel(x1, 156, SP, "AUFLÖSUNG")
    esLabel(x2, 156, SP, "BILDRATE (HZ)")
    esLabel(x3, 156, SP, "FPS-LIMIT")
    esFeld(x1, 174, 88, "Breite")
    g.SetFont("s10 w400 c" Farbe.GEDIMMT, "Segoe UI")
    esGrund("Text", "x" (x1 + 88) " y179 w18 Center", "×")
    esFeld(x1 + 106, 174, 88, "Hoehe")
    esFeld(x2, 174, 100, "Hz")
    esFeld(x3, 174, 100, "Fps")

    esLabel(CX, 226, CW, "ANZEIGEMODUS")
    for i, t in ["Vollbild", "Fenster", "Randloses Fenster", "Randlos Vollbild"]
        esSegment(CX + (i - 1) * (segW + 8), 244, segW, "Modus", String(i - 1), t)

    esLabel(x1, 298, SP, "VSYNC")
    esLabel(x2, 298, SP, "PAUSE IM HINTERGRUND")
    esLabel(x3, 298, SP, "RAYTRACING")
    esSegment(x1, 316, paar, "VSync", "0", "Aus"), esSegment(x1 + paar + 8, 316, paar, "VSync", "1", "An")
    g.SetFont("s9 w400 c" Farbe.GEDIMMT, "Segoe UI")     ; fest aus (Wunsch): im Hintergrund nur Ton aus
    esGrund("Text", "x" x2 " y316 w" SP " h32 0x200", Ue("Immer aus – im Hintergrund stumm"))
    esSegment(x3, 316, paar, "RT", "false", "Aus"), esSegment(x3 + paar + 8, 316, paar, "RT", "true", "An")

    g.SetFont("s8 w400 c" Farbe.LEISE, "Segoe UI")
    esGrund("Text", "x" CX " y372 w" CW,
        Ue("Alles andere steht unter „Erweitert“. Beim GTA-Start setzt der Hub kurz 1920×1080, randloses Fenster "
        . "und 30 FPS – danach kommen genau diese Werte zurück."))

    ; --- Erweitert: alle Werte der settings.xml ---
    g.SetFont("s9 w400 c" Farbe.TEXT, "Segoe UI")
    lv := A("ListView", "x" CX " y150 w" CW " h300 -Multi +Report -E0x200 +LV0x10000 Background" Farbe.BG2 " c" Farbe.TEXT,
        [Ue("Bereich"), Ue("Einstellung"), Ue("Wert")])
    DllCall("uxtheme\SetWindowTheme", "Ptr", lv.Hwnd, "Str", "DarkMode_Explorer", "Ptr", 0)
    DllCall("uxtheme\SetWindowTheme", "Ptr", SendMessage(0x101F, 0, 0, lv), "Str", "DarkMode_ItemsView", "Ptr", 0)
    lv.OnEvent("ItemSelect", EsListeAuswahl)
    h.EsListe := lv
    g.SetFont("s10 w400 c" Farbe.TEXT, "Segoe UI")
    h.EsWert := A("Edit", "x" CX " y462 w" (CW - 132) " h28 -E0x200 -Wrap Background" Farbe.BG2)
    SendMessage(0xD3, 3, (8 << 16) | 8, h.EsWert)
    h.EsSetzen := knopf(CX + CW - 124, 462, 124, Ue("Wert setzen"), Farbe.BTN_NORM, Farbe.TEXT, 28)
    h.EsSetzen.OnEvent("Click", EsSetzenKlick)
    h.EsErw.Push(lv, h.EsWert, h.EsSetzen)

    h.EsSpeichern := knopf(x1, BY, SP, Ue("Speichern"), Farbe.BTN_START)
    h.EsVerwerfen := knopf(x2, BY, SP, Ue("Verwerfen"), Farbe.BTN_NORM, Farbe.TEXT)
    h.EsOrdner := knopf(x3, BY, SP, Ue("Datei zeigen"), Farbe.BTN_NORM, Farbe.TEXT)
    h.EsSpeichern.OnEvent("Click", EsSpeichernKlick)
    h.EsVerwerfen.OnEvent("Click", EsVerwerfenKlick)
    h.EsOrdner.OnEvent("Click", (*) => Run('explorer.exe /select,"' GtaEinstellungen.DATEI '"'))
    fuss(Ue("Grundlegend: die wichtigsten Werte  ·  Erweitert: alles aus der settings.xml"))

    ; Arena: Formular aus der INI; eingesetzte Spieler auch in der Spieler-Liste führen
    ; (nur beim ersten Aufbau – beim Sprachwechsel bleibt die aktuelle Auswahl)
    static formGeladen := false
    if !formGeladen {
        formGeladen := true
        cfg := ArenaGrind.Laden()
        ArenaGrind.Form := {Launcher: cfg.Launcher, Rolle: cfg.Rolle, Spieler: cfg.Spieler,
            H1Name: cfg.H1Name, H1String: cfg.H1String, H2Name: cfg.H2Name, H2String: cfg.H2String}
        liste := ArenaGrind.SpielerListe()
        if cfg.H1Name != "" && !liste.Has(cfg.H1Name)
            ArenaGrind.SpielerMerken(cfg.H1Name, cfg.H1String)
        if cfg.H2Name != "" && !liste.Has(cfg.H2Name)
            ArenaGrind.SpielerMerken(cfg.H2Name, cfg.H2String)
    }

    if START_VERSTECKT
        g.Show("Hide w" BREITE " h" HOEHE)       ; Windows-Autostart: nur im Tray
    else
        g.Show("w" BREITE " h" HOEHE)
    DarkWindow(g.Hwnd, false)            ; normale Fenster sind unter Win 11 schon rund
    return h
}

SeiteZeigen(name, *) {
    for seite, ctrls in Hub.Seiten
        for c in ctrls
            c.Visible := (seite = name)
    Hub.Seite := name
    Hub.AwSichtKey := ""                 ; Arena-Karten je nach Rolle neu ein-/ausblenden
    Hub.StufenSicht := ""                ; Cashflow: Kacheln oder Start-Stufen neu ein-/ausblenden
    if name = "arena"
        ArenaListeFuellen()
    if name = "einstellungen" {
        if !GtaEinstellungen.Geaendert {     ; frisch aus der Datei (evtl. im Spiel geändert)
            GtaEinstellungen.Abgleichen()
            GtaEinstellungen.Laden()
        }
        EsFormularFuellen()
        EsListeFuellen()
        EsTabWechsel(Hub.EsTab)
    }
    HubAktualisieren()
}

; ==============================================================================
; GTA-EINSTELLUNGEN
; ==============================================================================

EsTabWechsel(tab) {
    Hub.EsTab := tab
    if Hub.Seite != "einstellungen"
        return
    for c in Hub.EsGrund
        c.Visible := tab = "grund"
    for c in Hub.EsErw
        c.Visible := tab = "erw"
    if tab = "erw"
        EsListeFuellen()
    HubAktualisieren()
}

; Felder der Seite "Grundlegend" aus der Kopie füllen (ohne Change-Ereignisse auszuwerten)
EsFormularFuellen() {
    Hub.EsFuellt := true
    for key, ed in Hub.EsFeld {
        bn := GtaEinstellungen.GRUND[key]
        ed.Value := GtaEinstellungen.Wert(bn[1], bn[2])
    }
    Hub.EsFuellt := false
}

EsListeFuellen() {
    lv := Hub.EsListe
    lv.Opt("-Redraw")
    lv.Delete()
    for e in GtaEinstellungen.Eintraege
        lv.Add(, e.Bereich, e.Name, e.Wert)
    lv.ModifyCol(1, 100), lv.ModifyCol(2, 360), lv.ModifyCol(3, 140)
    lv.Opt("+Redraw")
    Hub.EsZeile := 0
    Hub.EsWert.Value := ""
}

EsFeldAenderung(key, ctl, *) {
    if Hub.EsFuellt || (wert := Trim(ctl.Value)) = ""
        return
    bn := GtaEinstellungen.GRUND[key]
    GtaEinstellungen.Setzen(bn[1], bn[2], wert)
}

EsSegmentKlick(key, wert, *) {
    bn := GtaEinstellungen.GRUND[key]
    if !GtaEinstellungen.Finde(bn[1], bn[2]) {
        Info(Ue("Diesen Wert gibt es in deiner settings.xml nicht"))
        return
    }
    GtaEinstellungen.Setzen(bn[1], bn[2], wert)
    HubAktualisieren()
}

EsListeAuswahl(lv, zeile, ausgewaehlt) {
    if !ausgewaehlt
        return
    Hub.EsZeile := zeile
    Hub.EsWert.Value := lv.GetText(zeile, 3)
}

EsSetzenKlick(*) {
    lv := Hub.EsListe, zeile := Hub.EsZeile
    if !zeile {
        Info(Ue("Erst oben eine Einstellung anklicken"))
        return
    }
    wert := Trim(Hub.EsWert.Value)
    if !GtaEinstellungen.Gueltig(wert) {
        Info(Ue("Nur Zahlen, Punkt, Minus oder true/false erlaubt"))
        return
    }
    if GtaEinstellungen.Setzen(lv.GetText(zeile, 1), lv.GetText(zeile, 2), wert) {
        lv.Modify(zeile, "Col3", wert)
        EsFormularFuellen()
    }
    HubAktualisieren()
}

EsSpeichernKlick(*) {
    if !GtaEinstellungen.Geaendert {
        Info(Ue("Nichts geändert"))
        return
    }
    if GtaEinstellungen.Speichern() = "geschrieben"
        Info(Ue("Gespeichert – steht jetzt in GTAs settings.xml"), 3000)
    else
        Info(Ue("Gespeichert – GTA läuft, wird geschrieben sobald GTA zu ist"), 3500)
    HubAktualisieren()
}

EsVerwerfenKlick(*) {
    if !GtaEinstellungen.Geaendert
        return
    GtaEinstellungen.Verwerfen()
    EsFormularFuellen()
    EsListeFuellen()
    Info(Ue("Änderungen verworfen"))
    HubAktualisieren()
}

; ==============================================================================
; AKTIONEN
; ==============================================================================

; Die drei Start-Knöpfe der Cashflow-Seite. Gesperrter Weg -> nur kurz erklären.
;   direkt = Cashflow sofort (GTA läuft)
;   skip   = Cashflow erst nach dem Cooldown (GTA läuft, Crew schon selbst losgeschickt)
;   gta    = GTA starten, bis in eine Lobby, dann Cashflow (GTA ist zu)
StartModusKlick(modus, *) {
    if Cashflow.Aktiv
        return
    if modus != "gta" && !WinExist(GTA) {
        Info(GtaStart.GtaDa ? Ue("GTA lädt gerade noch – warte, bis das GTA-Fenster da ist")
                            : Ue("GTA ist zu – dafür ist „GTA + Cashflow“ da"))
        return
    }
    if modus = "gta" && GtaStart.GtaDa {
        Info(Ue("GTA läuft schon – nimm „Cashflow“ oder „Nach Cooldown“"))
        return
    }
    Cashflow.ErsterRunSkip := modus = "skip"
    CashflowStarten()
}

CashflowStarten() {
    if ArenaGrind.Laeuft {
        Info(Ue("Arena-Grind läuft gerade – erst beenden"))
        return
    }
    if !GtaStart.GtaDa {
        if GtaStart.Laeuft {
            Info(Ue("Der letzte GTA-Start wird noch beendet – gleich nochmal"))
            return
        }
        if Cashflow.Modus = "tastatur"   ; nur da sucht FindText auf dem Bildschirm
            HubPlatzMachen()
    }
    if !Cashflow.Start() && Cashflow.Status = "pad_fehler"
        ControllerHilfe()
    HubAktualisieren()
}

; Beim GTA-Start ohne Controller sucht FindText auf dem Bildschirm -> nichts darf über GTA
; liegen. "Immer oben" und Mini-Overlay kurz weg, danach wieder wie vorher.
HubPlatzMachen() {
    global HubVorher
    HubVorher := {Oben: WinGetExStyle(Hub.Gui) & 0x8, Overlay: MiniOverlay.Sichtbar}
    if HubVorher.Oben
        WinSetAlwaysOnTop(false, Hub.Gui)
    if HubVorher.Overlay
        MiniOverlay.Gui.Hide()
}

HubPlatzZurueck() {
    global HubVorher
    if !HubVorher || Cashflow.Hochfahren
        return
    if HubVorher.Oben
        WinSetAlwaysOnTop(true, Hub.Gui)
    if HubVorher.Overlay
        MiniOverlay.Zeigen()
    HubVorher := 0
}

MakrosSetzen(an) {
    if Makros.Aktiv = an
        return
    Makros.Aktiv := an
    Protokoll("Makros " (an ? "eingeschaltet" : "ausgeschaltet"))
    HubAktualisieren()
}

; ------------------------------------------------------------------------------
; Arena-Grind: Formular, Spieler-Auswahl, Spieler-Liste
; ------------------------------------------------------------------------------

; Für die FindText-Felder: kein Umbruch an Wortgrenzen, sondern nach jedem Zeichen –
; sonst springt z. B. "|<>*124$99..." komplett in die nächste Zeile und das "|" steht allein.
KeinWortumbruch() {
    static proc := CallbackCreate((text, pos, laenge, code) => (code = 2 ? 0 : pos), "F", 4)
    return proc
}

Einzeilig(s) => Trim(StrReplace(StrReplace(s, "`r"), "`n"))

; Aktuelle Auswahl aus dem Hub (Segmente + eingesetzte Spieler)
ArenaFormular() {
    f := ArenaGrind.Form
    return {Launcher: f.Launcher, Rolle: f.Rolle, Spieler: f.Spieler,
        H1Name: f.H1Name, H1String: f.H1String, H2Name: f.H2Name, H2String: f.H2String}
}

ArenaSegmentKlick(gruppe, wert, *) {
    ArenaGrind.Form.%gruppe% := wert
    ArenaGrind.Geaendert := true
    HubAktualisieren()
}

; Name bzw. ▾ auf einer Karte: gespeicherten Spieler wählen oder neuen anlegen
ArenaSpielerMenue(slot, *) {
    liste := ArenaGrind.SpielerListe()
    m := Menu()
    for name, str in liste
        m.Add(name, ArenaSpielerWaehlen.Bind(slot, name, str))
    if liste.Count
        m.Add()
    m.Add(Ue("+  Neuer Spieler …"), (*) => SpielerDialog("", slot))
    m.Show()
}

ArenaSpielerWaehlen(slot, name, str, *) {
    f := ArenaGrind.Form
    if slot = 1
        f.H1Name := name, f.H1String := str
    else
        f.H2Name := name, f.H2String := str
    ArenaGrind.Geaendert := true
    ArenaListeFuellen()
    HubAktualisieren()
}

ArenaListeFuellen() {
    lv := Hub.AwListe, f := ArenaGrind.Form
    lv.Opt("-Redraw")
    lv.Delete()
    for name, str in ArenaGrind.SpielerListe() {
        als := name = f.H1Name ? "Helper" : name = f.H2Name ? "Winner 2" : ""
        lv.Add(, name, als, str)
    }
    lv.ModifyCol(1, 170), lv.ModifyCol(2, 110), lv.ModifyCol(3, 326)
    lv.Opt("+Redraw")
}

ArenaListeAuswahl() {
    zeile := Hub.AwListe.GetNext()
    return zeile ? Hub.AwListe.GetText(zeile, 1) : ""
}

ArenaListeAktion(was) {
    name := ArenaListeAuswahl()
    if name = "" {
        Info(Ue("Erst einen Spieler in der Liste anklicken"))
        return
    }
    if was = "bearbeiten"
        return SpielerDialog(name)
    if was = "helper" || was = "winner2" {
        str := ArenaGrind.SpielerListe().Get(name, "")
        return ArenaSpielerWaehlen(was = "helper" ? 1 : 2, name, str)
    }
    if was = "loeschen" {
        if MsgBox(Ue("Spieler „{1}“ aus der Liste löschen?", name), Ue("Arena-Grind"), "YesNo Icon? Default2 Owner" Hub.Gui.Hwnd) != "Yes"
            return
        ArenaGrind.SpielerLoeschen(name)
        ArenaListeFuellen()
        Info(Ue("Gelöscht"))
    }
}

; Rechtsklick in der Spieler-Liste
ArenaListeKontext(lv, zeile, *) {
    if !zeile
        return
    lv.Modify(zeile, "Select Focus")
    m := Menu()
    m.Add(Ue("Als Helper einsetzen"), (*) => ArenaListeAktion("helper"))
    m.Add(Ue("Als Winner 2 einsetzen"), (*) => ArenaListeAktion("winner2"))
    m.Add()
    m.Add(Ue("Bearbeiten …"), (*) => ArenaListeAktion("bearbeiten"))
    m.Add(Ue("Löschen"), (*) => ArenaListeAktion("loeschen"))
    m.Show()
}

; Spieler anlegen (altName leer) oder bearbeiten. slot 1/2: danach gleich auf der Karte einsetzen.
SpielerDialog(altName := "", slot := 0) {
    liste := ArenaGrind.SpielerListe()
    d := Gui("+Owner" Hub.Gui.Hwnd " -MinimizeBox -MaximizeBox", altName = "" ? Ue("Neuer Spieler") : Ue("Spieler bearbeiten"))
    d.BackColor := Farbe.BG
    d.MarginX := 22, d.MarginY := 18
    d.SetFont("s8 w600 c" Farbe.LEISE, "Segoe UI")
    d.Add("Text", "w540", Ue("ROCKSTAR-NAME  ·  so, wie er im Social Club steht"))
    d.SetFont("s11 w400 c" Farbe.TEXT, "Segoe UI")
    edName := d.Add("Edit", "w540 h30 -E0x200 -Wrap Background" Farbe.BG2, altName)
    SendMessage(0xD3, 3, (8 << 16) | 8, edName)
    d.SetFont("s8 w600 c" Farbe.LEISE, "Segoe UI")
    d.Add("Text", "w540 y+16", Ue("FINDTEXT-STRING  ·  der Name im Social Club, mit FindText erfasst"))
    d.SetFont("s9 w400 c" Farbe.VIOLETT_HELL, "Consolas")
    edStr := d.Add("Edit", "w540 h110 Multi -VScroll -E0x200 Background" Farbe.BG2)
    SendMessage(0xD3, 3, (6 << 16) | 6, edStr)
    SendMessage(0xD0, 0, KeinWortumbruch(), edStr)
    edStr.Value := liste.Get(altName, "")              ; erst jetzt setzen -> Umbruch nach Zeichen greift
    d.SetFont("s8 w600 c" Farbe.VIOLETT, "Segoe UI")
    d.Add("Text", "w540 y+8", Ue("FindText öffnen")).OnEvent("Click", (*) => ArenaGrind.FindTextOeffnen())
    d.SetFont("s10 w700", "Segoe UI")
    ok := d.Add("Text", "w266 h40 y+16 0x200 Center Background" Farbe.BTN_START " cFFFFFF", Ue("Speichern"))
    ab := d.Add("Text", "x+8 yp w266 h40 0x200 Center Background" Farbe.BTN_NORM " c" Farbe.TEXT, Ue("Abbrechen"))

    speichern(*) {
        name := Trim(edName.Value), str := Einzeilig(edStr.Value)
        if !ArenaGrind.NameGueltig(name) {
            MsgBox(Ue("Bitte einen Rockstar-Namen eintragen (ohne = [ ])."), Ue("Spieler"), "Icon! Owner" d.Hwnd)
            return
        }
        if str = "" {
            MsgBox(Ue("Bitte den FindText-String eintragen."), Ue("Spieler"), "Icon! Owner" d.Hwnd)
            return
        }
        if name != altName && liste.Has(name)
            && MsgBox(Ue("„{1}“ gibt es schon. Überschreiben?", name), Ue("Spieler"), "YesNo Icon? Owner" d.Hwnd) != "Yes"
            return
        if altName != "" && name != altName
            ArenaGrind.SpielerLoeschen(altName)
        ArenaGrind.SpielerMerken(name, str)
        ; Eingesetzte Spieler mitziehen (Name oder String geändert)
        f := ArenaGrind.Form
        if altName != "" && f.H1Name = altName
            f.H1Name := name, f.H1String := str, ArenaGrind.Geaendert := true
        if altName != "" && f.H2Name = altName
            f.H2Name := name, f.H2String := str, ArenaGrind.Geaendert := true
        d.Destroy()
        if slot
            ArenaSpielerWaehlen(slot, name, str)
        ArenaListeFuellen()
        Info(altName = "" ? Ue("Spieler gespeichert") : Ue("Spieler aktualisiert"))
        HubAktualisieren()
    }
    ok.OnEvent("Click", speichern)
    ab.OnEvent("Click", (*) => d.Destroy())
    d.OnEvent("Escape", (*) => d.Destroy())
    d.Show()
    DarkWindow(d.Hwnd)
}

; Anderes Arena-War-Skript wählen -> Einstellungen aus dessen INI neu laden
ArenaSkriptWaehlen(*) {
    if ArenaGrind.Laeuft {
        Info(Ue("Arena-Grind läuft gerade – erst beenden"))
        return
    }
    if !ArenaGrind.SkriptWaehlen()
        return
    cfg := ArenaGrind.Laden()
    ArenaGrind.Form := {Launcher: cfg.Launcher, Rolle: cfg.Rolle, Spieler: cfg.Spieler,
        H1Name: cfg.H1Name, H1String: cfg.H1String, H2Name: cfg.H2Name, H2String: cfg.H2String}
    ArenaGrind.Geaendert := false
    Hub.AwSichtKey := ""
    ArenaListeFuellen()
    Protokoll("Arena-Grind: Skript gewählt – " ArenaGrind.SKRIPT)
    Info(Ue("Skript gewählt: {1}", ArenaGrind.NAME))
    HubAktualisieren()
}

ArenaSpeichernKlick(*) {
    ArenaGrind.Speichern(ArenaFormular())
    Info(ArenaGrind.Laeuft ? Ue("Gespeichert – gilt ab dem nächsten Start") : Ue("Gespeichert"))
    HubAktualisieren()
}

ArenaStartKlick(*) {
    if ArenaGrind.Laeuft
        return
    e := ArenaFormular()
    if (fehler := ArenaGrind.Pruefe(e)) != "" {
        SeiteZeigen("arena")
        MsgBox(Ue(fehler), Ue("Arena-Grind"), "Icon! Owner" Hub.Gui.Hwnd)
        return
    }
    ArenaGrind.Speichern(e)
    if Cashflow.Aktiv {
        if MsgBox(Ue("Cashflow läuft noch und würde Arena-Grind stören.`nCashflow jetzt stoppen und Arena-Grind starten?"),
            "GTA Hub", "YesNo Icon? Owner" Hub.Gui.Hwnd) != "Yes"
            return
        Cashflow.Stopp()
    }
    ArenaGrind.Start()
    HubAktualisieren()
}

; GTA einfach starten, wie aus Steam (bzw. Epic, wie bei Arena-Grind eingestellt) –
; ohne Cashflow, ohne Einstellungen zu ändern. Doppelklick-Schutz: 60 s nach dem Klick
; nicht nochmal (GTA-Fenster braucht eine Weile).
GtaStartenKlick(*) {
    static zuletzt := 0
    if GtaStart.GtaDa || GtaStart.Laeuft || Cashflow.Hochfahren {
        Info(Ue("GTA läuft schon"))
        return
    }
    if zuletzt && A_TickCount - zuletzt < 60000 {
        Info(Ue("GTA startet schon …"))
        return
    }
    epic := ArenaGrind.Form.Launcher = 1
    try Run(epic ? GtaStart.EpicGTA_EXE : "steam://rungameid/" GtaStart.STEAM_APP)
    catch as e {
        Info(Ue("GTA ließ sich nicht starten: {1}", e.Message), 4000)
        return
    }
    zuletzt := A_TickCount
    Protokoll("GTA gestartet über " (epic ? "Epic" : "Steam") " (Knopf im Hub)")
    Info(Ue("GTA startet über {1} …", epic ? "Epic" : "Steam"), 3000)
}

; GTA und alles, was dranhängt, schließen – mit Rückfrage. Cashflow wird gestoppt,
; Arena-Grind beendet (dessen Watchdog würde GTA sonst gleich wieder starten).
GtaSchliessenKlick(*) {
    if !GtaStart.GtaDa {
        Info(Ue("GTA läuft gerade nicht"))
        return
    }
    extra := ""
    if Cashflow.Aktiv
        extra .= "`n  •  " Ue("Cashflow wird gestoppt")
    if ArenaGrind.Laeuft
        extra .= "`n  •  " Ue("Arena-Grind wird beendet (sonst startet es GTA gleich wieder)")
    if MsgBox(Ue("GTA und alles, was dranhängt, jetzt schließen?`n(Rockstar Launcher, Social Club, Epic-Launcher – wie in deiner Restart-Routine)")
        . (extra != "" ? "`n" extra : ""), Ue("GTA schließen"), "YesNo Icon! Default2 Owner" Hub.Gui.Hwnd) != "Yes"
        return
    if Cashflow.Aktiv
        Cashflow.Stopp()
    if ArenaGrind.Laeuft
        ArenaGrind.Beenden()
    GtaStart.Schliessen()
    Info(Ue("GTA wird geschlossen …"))
    SetTimer(() => GtaStart.NachGtaEnde(), -3000)   ; Einstellungen gleich zurück, nicht erst nach 5 s
    HubAktualisieren()
}

ObenKlick(*) {
    WinSetAlwaysOnTop(-1, Hub.Gui)
    HubAktualisieren()
}

OverlayKlick(*) {
    MiniOverlay.Umschalten()
    HubAktualisieren()
}

ControllerHilfe() {
    treiber := TreiberDa()
    text := Ue("Cashflow simuliert einen Xbox-Controller.`nDadurch kann GTA im Hintergrund bleiben.`n`nDafür wird gebraucht:`n"
        . "  1. ViGEmBus-Treiber`n  2. ViGEmClient.dll (64-Bit) in:`n      {1}`n`nStatus:`n", DLL_PFAD)
        . Ue("  Treiber: {1}", treiber ? Ue("installiert") : Ue("FEHLT")) "`n"
        . "  DLL: " (FileExist(DLL_PFAD) ? Ue("vorhanden") : Ue("FEHLT")) "`n"
        . "  Controller: " (Cashflow.Pad ? Ue("verbunden") : Ue("nicht verbunden"))
    if Cashflow.PadFehler != ""
        text .= "`n" Ue("  Letzter Fehler: {1}", Ue(Cashflow.PadFehler))
    if treiber {
        MsgBox(text, "GTA Hub – Controller", "Iconi Owner" Hub.Gui.Hwnd)
        return
    }
    if MsgBox(text "`n`n" Ue("ViGEmBus-Treiber jetzt installieren? (Windows fragt danach evtl. nach einem Neustart)"),
        "GTA Hub – Controller", "YesNo Icon? Owner" Hub.Gui.Hwnd) = "Yes"
        TreiberInstallieren()
}

; ViGEmBus ist installiert, wenn Windows den Treiber-Dienst kennt
TreiberDa() => RegRead("HKLM\SYSTEM\CurrentControlSet\Services\ViGEmBus", "ImagePath", "") != ""

; Installer liegt in Lib\ bzw. steckt in der .exe (dann nach %TEMP% auspacken)
TreiberInstallieren() {
    msi := A_ScriptDir "\Lib\ViGEmBusSetup_x64.msi"
    if A_IsCompiled {
        msi := A_Temp "\ViGEmBusSetup_x64.msi"
        try {
            FileInstall "Lib\ViGEmBusSetup_x64.msi", msi, 1   ; eigene Zeile, sonst übersieht Ahk2Exe es
        }
    }
    if !FileExist(msi) {
        MsgBox(Ue("Installer nicht gefunden:`n{1}", msi), "GTA Hub", "Icon! Owner" Hub.Gui.Hwnd)
        return
    }
    Protokoll("ViGEmBus-Treiber: Installation gestartet")
    Run('msiexec.exe /i "' msi '"')
}

; Tastatur-Hook neu einhängen, sobald GTA aktiv wird. Windows ruft den zuletzt
; eingehängten Hook zuerst auf. Startet GTA nach dem Hub (Windows-Autostart) und hängt
; einen eigenen Hook ein, der die F-Tasten nicht weiterreicht, sieht der Hub die Tasten sonst nie.
HookWache() {
    static warAktiv := false
    aktiv := WinActive(GTA) ? true : false
    if aktiv && !warAktiv {
        InstallKeybdHook(true, true)
        Protokoll("Tastatur-Hook neu eingehängt (GTA ist aktiv geworden)")
    }
    warAktiv := aktiv
}

; X am Fenster: nur ausblenden – der Hub läuft im Tray weiter (Einstellungen zurückschreiben,
; Makros, Cashflow). Richtig beenden: Rechtsklick aufs Tray-Symbol -> Beenden.
HubSchliessen(*) {
    static schonGesagt := false
    Hub.Gui.Hide()
    if !schonGesagt {
        schonGesagt := true
        TrayTip(Ue("Läuft im Hintergrund weiter. Öffnen: Klick aufs Tray-Symbol, beenden: Rechtsklick."), "GTA Hub", "Iconi Mute")
    }
    return true
}

HubZeigen() {
    Hub.Gui.Show()
    try WinActivate("ahk_id " Hub.Gui.Hwnd)
}

; Tray-Symbol: Klick öffnet den Hub, Rechtsklick -> Beenden (beim Sprachwechsel neu)
TrayMenuBauen() {
    A_TrayMenu.Delete()
    A_TrayMenu.Add(Ue("GTA Hub öffnen"), (*) => HubZeigen())
    A_TrayMenu.Add()
    A_TrayMenu.Add(Ue("Beenden"), (*) => HubBeenden())
    A_TrayMenu.Default := Ue("GTA Hub öffnen")
    A_TrayMenu.ClickCount := 1
}

; Deutsch/English: Fenster sofort neu aufbauen – ohne Neustart, Cashflow & Co. laufen weiter
; (die Module hängen nicht am Fenster). Position, Seite, "Immer oben" und Overlay bleiben.
SpracheWechseln(s) {
    global Hub, START_VERSTECKT
    if s = Sprache.Aktiv
        return
    ; Der Umbau dauert einen Moment – ein laufender Run/GTA-Start darf dabei nicht stocken
    if Cashflow.SequenzAktiv || Cashflow.Hochfahren || GtaStart.Laeuft || Makros.Laeuft {
        Info(Ue("Sprache wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
        return
    }
    Sprache.Setzen(s)
    alt := Hub
    WinGetPos(&x, &y, , , alt.Gui)
    oben := WinGetExStyle(alt.Gui) & 0x8
    seite := alt.Seite, tab := alt.EsTab
    Critical(true)
    START_VERSTECKT := true                  ; neu erst unsichtbar aufbauen, dann an alter Stelle zeigen
    neu := HubErstellen()
    START_VERSTECKT := false
    _FarbCache.Clear()                       ; neue Controls können alte Fenster-Handles wiederverwenden
    neu.EsTab := tab
    Hub := neu
    alt.Gui.Destroy()
    Critical(false)
    SeiteZeigen(seite)
    if oben
        WinSetAlwaysOnTop(true, Hub.Gui)
    Hub.Gui.Show("x" x " y" y)
    try DllCall("SetFocus", "ptr", Hub.Gui.Hwnd)   ; kein Eingabefeld vorauswählen
    MiniOverlay.Beschriften()
    TrayMenuBauen()
    Protokoll("Sprache: " (s = "en" ? "English" : "Deutsch"))
}

; Tastenkombi: Hub vorne -> ausblenden und zurück zu GTA, sonst Hub nach vorne
HubUmschalten() {
    if WinActive("ahk_id " Hub.Gui.Hwnd) {
        Hub.Gui.Hide()
        if WinExist(GTA)
            try WinActivate(GTA)
        return
    }
    HubZeigen()
}

HubBeenden() {
    if Cashflow.Aktiv || GtaEinstellungen.Geaendert
        HubZeigen()
    if Cashflow.Aktiv {
        if MsgBox(Ue("Cashflow läuft noch.`nWirklich beenden?"), "GTA Hub", "YesNo Icon? Owner" Hub.Gui.Hwnd) != "Yes"
            return
    }
    if GtaEinstellungen.Geaendert {
        if MsgBox(Ue("Deine GTA-Einstellungen haben ungespeicherte Änderungen.`nTrotzdem beenden (Änderungen gehen verloren)?"),
            "GTA Hub", "YesNo Icon? Default2 Owner" Hub.Gui.Hwnd) != "Yes"
            return
    }
    ExitApp()
}

; Jedes normale Ende landet im Protokoll (Menu = Tray "Beenden", Single = neu gestartet,
; Shutdown/Logoff = Windows). Fehlt die Zeile, wurde der Hub von außen beendet.
AufraeumenBeimBeenden(grund := "", *) {
    Protokoll("Hub beendet (" grund ")")
    BlockInput(false)
    GtaStart.EinstellungenZurueck()      ; falls der Hub mitten im GTA-Start beendet wird
    GtaTon.Laut()                        ; ohne Hub schaltet niemand GTA wieder laut
    Cashflow.PadTrennen()
}

; ==============================================================================
; ANZEIGE AKTUALISIEREN
; ==============================================================================

; Status-Punkt je Modul in der Navigation: [Text, Farbe, Punkt-Zeichen]
ModulStatus(key) {
    switch key {
        case "cashflow":
            br := Cashflow
            if br.Status = "pad_fehler" || br.Status = "kein_gta" || br.Status = "start_fehler"
                return [br.StatusInfo()[1], Farbe.ROT, "●"]
            if br.Hochfahren || br.SequenzAktiv
                return ["", Farbe.GELB, "●"]
            if br.Gestartet
                return ["", br.SkipWartet ? Farbe.BLAU : Farbe.GRUEN, "●"]
        case "arena":
            if ArenaGrind.Laeuft
                return ["", Farbe.VIOLETT, "●"]
        case "makros":
            if Makros.Aktiv
                return ["", ArenaGrind.Laeuft ? Farbe.GELB : WinExist(GTA) ? Farbe.GRUEN : Farbe.BLAU, "●"]
        case "einstellungen":
            if GtaEinstellungen.Geaendert
                return ["", Farbe.ORANGE, "●"]
    }
    return ["", Farbe.GEDIMMT, ""]
}

HubAktualisieren() {
    h := Hub
    HubPlatzZurueck()                    ; nach einem GTA-Start Fenster wie vorher

    ; Navigation: aktive Seite hell + farbiger Streifen, rechts der Status-Punkt
    for key, nav in h.Nav {
        aktiv := key = h.Seite
        bg := aktiv ? Farbe.AKTIV : Farbe.BG
        st := ModulStatus(key)
        Faerbe(nav[1], aktiv ? Farbe.TEXT : Farbe.GEDIMMT, bg)
        Faerbe(nav[2], st[2], bg)
        Setze(nav[2], st[3])
        if nav[3].Visible != aktiv
            nav[3].Visible := aktiv
    }

    switch h.Seite {
        case "cashflow":      SeiteCashflow(h)
        case "makros":     SeiteMakros(h)
        case "arena":         SeiteArena(h)
        case "einstellungen": SeiteEinstellungen(h)
    }

    ; Seitenleiste unten
    gtaLaeuft := GtaStart.GtaDa
    Faerbe(h.GtaAn, gtaLaeuft ? Farbe.AUS : "FFFFFF", gtaLaeuft ? Farbe.BG2 : Farbe.BTN_START)
    Faerbe(h.GtaZu, gtaLaeuft ? "FFFFFF" : Farbe.AUS, gtaLaeuft ? Farbe.BTN_STOPP : Farbe.BG2)
    if !FileExist(DLL_PFAD)
        padText := Ue("● Controller: DLL fehlt"), padFarbe := Farbe.ROT
    else if !TreiberDa()
        padText := Ue("● Treiber fehlt – klicken"), padFarbe := Farbe.ROT
    else if Cashflow.Pad
        padText := Ue("● Controller verbunden"), padFarbe := Farbe.GRUEN
    else if Cashflow.PadFehler != ""
        padText := Ue("● Controller-Fehler"), padFarbe := Farbe.ROT
    else
        padText := Ue("● Controller bereit"), padFarbe := Farbe.GEDIMMT
    Faerbe(h.PadStatus, padFarbe)
    Setze(h.PadStatus, padText)

    oben := WinGetExStyle(h.Gui) & 0x8   ; WS_EX_TOPMOST
    Faerbe(h.Oben, oben ? Farbe.TEXT : Farbe.GEDIMMT)
    Setze(h.Oben, (oben ? "●" : "○") "  " Ue("Immer oben"))
    ov := MiniOverlay.Sichtbar
    Faerbe(h.Overlay, ov ? Farbe.TEXT : Farbe.GEDIMMT)
    Setze(h.Overlay, (ov ? "●" : "○") "  " Ue("Mini-Overlay"))
    en := Sprache.Aktiv = "en"
    Faerbe(h.SpracheDe, en ? Farbe.AUS : Farbe.TEXT)
    Faerbe(h.SpracheEn, en ? Farbe.TEXT : Farbe.AUS)

    MiniOverlay.Aktualisieren()
}

SeiteCashflow(h) {
    info := Cashflow.StatusInfo()
    Faerbe(h.Status, info[2])
    Setze(h.Status, info[1])
    if info[2] != h.ProgFarbe {
        h.Prog.Opt("c" info[2])
        h.ProgFarbe := info[2]
    }
    if h.Prog.Value != info[3]
        h.Prog.Value := info[3]

    w := Cashflow.Werte()
    Setze(h.Letzter, w.Letzter)
    Setze(h.Naechster, w.Naechster)
    Setze(h.Noch, w.Noch)
    Setze(h.Safes, w.Safes)
    Setze(h.AFK, w.AFK)
    Setze(h.Anzahl, w.Anzahl)

    ; START: was gerade geht, leuchtet – was läuft, zeigt einen farbigen Punkt
    ; (Achtung: AHK unterscheidet keine Groß-/Kleinschreibung -> keine Variable "farbe",
    ;  "gta" o. ä., sonst überdeckt sie die Klasse bzw. die globale Variable)
    hoch := Cashflow.Hochfahren, lauf := Cashflow.Aktiv, seq := Cashflow.SequenzAktiv
    gtaDa := GtaStart.GtaDa, fenster := WinExist(GTA), cd := Cashflow.INTERVALL // 60000
    direktGeht := !lauf && fenster
    gtaGeht := !lauf && !gtaDa
    mitGtaStart := Cashflow.MitGtaStart, mitSkip := Cashflow.ErsterRunSkip
    laeuftDirekt := lauf && !mitGtaStart && !mitSkip
    laeuftSkip := lauf && !mitGtaStart && mitSkip
    laeuftGtaStart := lauf && mitGtaStart
    Faerbe(h.BtnDirekt, direktGeht ? "FFFFFF" : laeuftDirekt ? Farbe.GRUEN : Farbe.AUS,
        direktGeht ? Farbe.BTN_START : Farbe.BG2)
    Faerbe(h.BtnSkip, direktGeht ? "FFFFFF" : laeuftSkip ? Farbe.BLAU : Farbe.AUS,
        direktGeht ? Farbe.BTN_BLAU : Farbe.BG2)
    Faerbe(h.BtnGta, gtaGeht ? "FFFFFF" : laeuftGtaStart ? (hoch ? Farbe.GELB : Farbe.GRUEN) : Farbe.AUS,
        gtaGeht ? Farbe.BTN_START : Farbe.BG2)
    Setze(h.BtnDirekt, laeuftDirekt ? Ue("●  Läuft") : "▶  Cashflow")
    Setze(h.BtnSkip, laeuftSkip ? Ue("●  Läuft") : Ue("⏭  Nach Cooldown"))
    Setze(h.BtnGta, hoch ? Ue("●  GTA fährt hoch") : laeuftGtaStart ? Ue("●  Läuft") : "▶  GTA + Cashflow")

    ; GTA-Start: Stufen statt Kacheln – während des Starts und nach einem Fehlschlag
    fehl := Cashflow.Status = "start_fehler" && GtaStart.StufeNr
    stufenSicht := hoch || fehl ? true : false
    if stufenSicht != h.StufenSicht {
        h.StufenSicht := stufenSicht
        for c in h.Kacheln
            c.Visible := !stufenSicht
        for s in h.Stufen
            for c in [s.Icon, s.Name, s.Detail, s.Zeit]
                c.Visible := stufenSicht
    }
    if stufenSicht
        StufenAnzeigen(h, hoch, fehl)

    hfarbe := Farbe.GEDIMMT
    if hoch
        hinweis := Cashflow.Modus = "controller"
            ? Ue("Läuft im Hintergrund – reinschauen geht, nur bitte nichts in GTA drücken.")
            : Ue("Maus und Tastatur sind gesperrt, Notaus: Strg+Alt+Entf."), hfarbe := Farbe.GELB
    else if Cashflow.Status = "start_fehler"
        hinweis := Ue("GTA-Start hat nicht geklappt: {1}", Ue(Cashflow.StartFehler)), hfarbe := Farbe.ROT
    else if lauf
        hinweis := ""
    else if !gtaDa
        hinweis := Ue("GTA ist zu: „GTA + Cashflow“ startet GTA im Hintergrund, geht bis in eine Lobby und legt dann los.")
    else if !fenster
        hinweis := Ue("GTA lädt gerade – Cashflow geht, sobald das GTA-Fenster da ist.")
    else
        hinweis := Ue("„Cashflow“ kassiert sofort.  „Nach Cooldown“ wartet erst {1} min – "
            . "für wenn du die Crew gerade selbst losgeschickt hast.", cd)
    Faerbe(h.StartHinweis, hfarbe)
    Setze(h.StartHinweis, hinweis)

    Faerbe(h.BtnAbbr, seq || hoch ? Farbe.TEXT : Farbe.AUS, seq || hoch ? Farbe.BTN_NORM : Farbe.BG2)
    Faerbe(h.BtnStopp, lauf ? "FFFFFF" : Farbe.AUS, lauf ? Farbe.BTN_STOPP : Farbe.BG2)
}

; Start-Stufen: ✓ fertig (mit Dauer) · ● gerade (letzte Meldung, Zeit läuft) ·
; ✕ hier abgebrochen · ○ kommt noch
StufenAnzeigen(h, hoch, fehl) {
    nr := GtaStart.StufeNr, ab := GtaStart.StufeAb
    for i, s in h.Stufen {
        beginn := ab.Length >= i ? ab[i] : 0
        if i < nr {
            sym := "✓", sf := Farbe.GRUEN, nf := Farbe.GEDIMMT, detail := ""
            zeit := beginn && ab[i + 1] ? Dauer(ab[i + 1] - beginn) : ""
        } else if i = nr {
            ende := hoch ? A_TickCount : GtaStart.StufeBis
            zeit := beginn ? Dauer(Max(0, ende - beginn)) : ""
            detail := Ue(GtaStart.Zuletzt), nf := Farbe.TEXT
            if fehl
                sym := "✕", sf := Farbe.ROT
            else
                sym := "●", sf := Farbe.GELB
        } else {
            sym := "○", sf := Farbe.AUS, nf := Farbe.AUS, detail := "", zeit := ""
        }
        Faerbe(s.Icon, sf), Setze(s.Icon, sym)
        Faerbe(s.Name, nf)
        Setze(s.Detail, detail)
        Faerbe(s.Zeit, i = nr ? Farbe.TEXT : Farbe.GEDIMMT), Setze(s.Zeit, zeit)
    }
}

SeiteMakros(h) {
    an := Makros.Aktiv
    if !an
        t := Ue("○ Aus  ·  F-Tasten sind frei"), f := Farbe.GEDIMMT
    else if ArenaGrind.Laeuft
        t := Ue("⏸ Pausiert  ·  Arena-Grind läuft"), f := Farbe.GELB
    else if !WinExist(GTA)
        t := Ue("● An  ·  greift, sobald GTA läuft"), f := Farbe.BLAU
    else
        t := Ue("● An  ·  F1–F3, F5, F6 bereit"), f := Farbe.GRUEN
    Faerbe(h.HkStatus, f)
    Setze(h.HkStatus, t)
    Faerbe(h.HkAn, an ? "FFFFFF" : Farbe.LEISE, an ? Farbe.BTN_START : Farbe.BG2)
    Faerbe(h.HkAus, !an ? "FFFFFF" : Farbe.LEISE, !an ? Farbe.BTN_STOPP : Farbe.BG2)
    Setze(h.HkAn, an ? "●  " Ue("An") : Ue("An"))
    Setze(h.HkAus, !an ? "●  " Ue("Aus") : Ue("Aus"))
}

SeiteArena(h) {
    an := ArenaGrind.Laeuft
    if !FileExist(ArenaGrind.SKRIPT)
        t := Ue("✕ Arena-War-Skript nicht gefunden – unten „Skript wählen“"), f := Farbe.ROT
    else if ArenaGrind.AHK_V1 = ""
        t := Ue("✕ AutoHotkey v1 fehlt – das Arena-War-Skript braucht v1"), f := Farbe.ROT
    else if an
        t := Ue("● Läuft seit {1}   ·   Makros pausiert",
            ArenaGrind.SeitZeit != "" ? Ue("{1} Uhr", FormatTime(ArenaGrind.SeitZeit, "HH:mm")) : Ue("eben"))
            , f := Farbe.VIOLETT
    else if ArenaGrind.Geaendert
        t := Ue("✎ Ungespeicherte Änderungen"), f := Farbe.GELB
    else
        t := Ue("○ Aus   ·   Einstellungen gespeichert"), f := Farbe.GEDIMMT
    Faerbe(h.AwStatus, f)
    Setze(h.AwStatus, t)

    ; Segmente: Auswahl leuchtet violett
    form := ArenaGrind.Form
    for s in h.AwSeg {
        aktiv := form.%s[2]% = s[3]
        Faerbe(s[1], aktiv ? Farbe.VIOLETT_HELL : Farbe.LEISE, aktiv ? Farbe.VIOLETT_BG : Farbe.BG2)
    }

    ; Karten: eingesetzte Spieler mit komplettem String
    for slot, k in [[form.H1Name, form.H1String, h.AwH1Name, h.AwH1String], [form.H2Name, form.H2String, h.AwH2Name, h.AwH2String]] {
        Faerbe(k[3], k[1] != "" ? Farbe.TEXT : Farbe.LEISE)
        Setze(k[3], "   " (k[1] != "" ? k[1] : Ue("Spieler wählen …")))
        Setze(k[4], k[2])
    }

    ; Karten je nach Rolle/Spielerzahl (wie in der alten Setup-GUI)
    key := form.Rolle "|" form.Spieler
    if key != h.AwSichtKey {
        h.AwSichtKey := key
        winner := form.Rolle = "winner"
        for c in h.AwBlockH1
            c.Visible := winner
        for c in h.AwBlockH2
            c.Visible := winner && form.Spieler = 3
        switch form.Rolle {
            case "helper":  hinweis := Ue("Helper: wird eingeladen – hier muss niemand eingetragen werden.")
            case "winner2": hinweis := Ue("Winner 2: wird eingeladen – hier muss niemand eingetragen werden.")
            default: hinweis := form.Spieler = 3
                ? Ue("Winner (Host) mit 3 Spielern: Helper und Winner 2 werden eingeladen.")
                : Ue("Winner (Host) mit 2 Spielern: nur der Helper wird eingeladen.")
        }
        Setze(h.AwRollenHinweis, hinweis)
    }

    ; Buttons
    Faerbe(h.AwStart, an ? Farbe.LEISE : "FFFFFF", an ? Farbe.BG2 : Farbe.BTN_START)
    Setze(h.AwStart, an ? Ue("●  Läuft") : Ue("▶  Speichern + Start"))
    Faerbe(h.AwStopp, an ? "FFFFFF" : Farbe.AUS, an ? Farbe.BTN_STOPP : Farbe.BG2)
    Setze(h.AwSpeichern, ArenaGrind.Geaendert ? Ue("Speichern") "  •" : Ue("Speichern"))
}

SeiteEinstellungen(h) {
    da := FileExist(GtaEinstellungen.DATEI)
    if !da
        t := Ue("✕ Keine settings.xml gefunden – GTA einmal starten, dann ist sie da"), f := Farbe.ROT
    else if GtaEinstellungen.Geaendert
        t := Ue("✎ Ungespeicherte Änderungen"), f := Farbe.ORANGE
    else if GtaStart.GtaDa
        t := Ue("● GTA läuft – Änderungen gelten ab dem nächsten GTA-Start"), f := Farbe.GEDIMMT
    else if FileExist(GtaStart.MARKER)
        t := Ue("● Wird in GTA geschrieben, sobald der Hub merkt, dass GTA zu ist"), f := Farbe.GEDIMMT
    else
        t := Ue("✓ Gespeichert – genau so steht es auch in GTAs settings.xml"), f := Farbe.GRUEN
    Faerbe(h.EsStatus, f)
    Setze(h.EsStatus, t)

    ; Reiter und Schalter: Auswahl leuchtet orange
    grund := h.EsTab = "grund"
    Faerbe(h.EsTabGrund, grund ? Farbe.ORANGE_HELL : Farbe.LEISE, grund ? Farbe.ORANGE_BG : Farbe.BG2)
    Faerbe(h.EsTabErw, !grund ? Farbe.ORANGE_HELL : Farbe.LEISE, !grund ? Farbe.ORANGE_BG : Farbe.BG2)
    for s in h.EsSeg {
        bn := GtaEinstellungen.GRUND[s[2]]
        aktiv := GtaEinstellungen.Wert(bn[1], bn[2]) = s[3]
        Faerbe(s[1], aktiv ? Farbe.ORANGE_HELL : Farbe.LEISE, aktiv ? Farbe.ORANGE_BG : Farbe.BG2)
    }
    g := GtaEinstellungen.Geaendert
    Faerbe(h.EsSpeichern, g ? "FFFFFF" : Farbe.AUS, g ? Farbe.BTN_START : Farbe.BG2)
    Faerbe(h.EsVerwerfen, g ? Farbe.TEXT : Farbe.AUS, g ? Farbe.BTN_NORM : Farbe.BG2)
}
