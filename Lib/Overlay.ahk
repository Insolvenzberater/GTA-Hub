; ==============================================================================
; Mini-Overlay: kleines Statusfenster, immer im Vordergrund, verschiebbar
; ==============================================================================
; Über GTA nur sichtbar, wenn GTA im Modus "Randloses Fenster" läuft.

class MiniOverlay {
    static Gui := ""
    static ProgFarbe := ""

    static Sichtbar => this.Gui && DllCall("IsWindowVisible", "ptr", this.Gui.Hwnd)

    static Umschalten() {
        if this.Sichtbar
            this.Gui.Hide()
        else
            this.Zeigen()
    }

    static Zeigen() {
        if !this.Gui
            this.Erstellen()
        this.Gui.Show("NoActivate")
        this.Aktualisieren()
    }

    static Erstellen() {
        breite := 280, innen := breite - 32
        g := Gui("+AlwaysOnTop -Caption +ToolWindow", "GTA Hub Overlay")
        g.BackColor := Farbe.BG
        g.MarginX := 16, g.MarginY := 14

        g.SetFont("s8 w700 c" Farbe.LEISE, "Segoe UI")
        g.Add("Text", "w" innen, "CASHFLOW")
        g.SetFont("s12 w700 c" Farbe.GEDIMMT, "Segoe UI")
        this.Status := g.Add("Text", "w" innen " y+4", Ue("● Bereit"))
        this.Prog := g.Add("Progress", "w" innen " h5 y+8 Background" Farbe.LINIE " c" Farbe.AUS " Range0-100", 0)

        zeile(label) {
            g.SetFont("s10 w400 c" Farbe.GEDIMMT, "Segoe UI")
            this.Labels.Push([g.Add("Text", "xm y+9 w110", Ue(label)), label])
            g.SetFont("s10 w600 c" Farbe.TEXT, "Segoe UI")
            return g.Add("Text", "x+0 yp w" (innen - 110) " Right", "–")
        }
        this.Labels := []
        this.Letzter := zeile("Letzter")
        this.Naechster := zeile("Nächster")
        this.Noch := zeile("Noch")

        this.Gui := g
        g.Show("x" (A_ScreenWidth - breite - 24) " y24 w" breite " NoActivate")
        DarkWindow(g.Hwnd)
        OnMessage(0x201, ObjBindMethod(this, "Ziehen"))   ; WM_LBUTTONDOWN
    }

    ; Sprachwechsel: nur die festen Beschriftungen neu (die Werte kommen eh im Takt)
    static Beschriften() {
        if !this.Gui
            return
        for l in this.Labels
            l[1].Text := Ue(l[2])
        this.Aktualisieren()
    }

    static Ziehen(wParam, lParam, msg, hwnd) {
        if !this.Gui
            return
        if hwnd = this.Gui.Hwnd || DllCall("GetParent", "ptr", hwnd, "ptr") = this.Gui.Hwnd
            PostMessage(0xA1, 2, , , "ahk_id " this.Gui.Hwnd)   ; wie Titelleiste ziehen
    }

    static Aktualisieren() {
        if !this.Sichtbar
            return
        info := Cashflow.StatusInfo()
        Faerbe(this.Status, info[2])
        Setze(this.Status, info.Length >= 4 ? info[4] : info[1])   ; Overlay ist schmal -> Kurztext
        if info[2] != this.ProgFarbe {
            this.Prog.Opt("c" info[2])
            this.ProgFarbe := info[2]
        }
        if this.Prog.Value != info[3]
            this.Prog.Value := info[3]
        w := Cashflow.Werte()
        Setze(this.Letzter, w.Letzter)
        Setze(this.Naechster, w.Naechster)
        Setze(this.Noch, w.Noch)
    }
}
