"""„Feste Namen“ – wer in Discord anders heißt als in GTA (1.1.86, 23.12.). Eine Zeile je Zuordnung, unten eine neue."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

from Module import crew
from .karten import Knopf
from .sprache import ue
from .ui import A, F, Feld, Text, dunkel

B, X, ZEILE, MAX = 560, 24, 38, 8


class NamenDialog(QDialog):
    offen = None

    def __init__(self, fenster, stil: str, fertig=None):
        super().__init__(fenster)
        NamenDialog.offen = self
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(ue("Feste Namen"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        self.stil, self.fertig, self.teile, self.weg = stil, fertig, [], {}
        w = B - 2 * X
        Text(self, X, 18, w, None, ue("Feste Namen"), groesse=17, gewicht=700, fg=F.WEISS)
        t = Text(self, X, 52, w, 38, ue("Für Leute, die in Discord anders heißen als in GTA. Nach dem ersten Commend "
                                          "merkt sich der Hub ihren Benutzernamen – dann dürfen sie sich umbenennen."),
                 groesse=9, fg=F.LEISE, umbruch=True)
        self.y0 = 52 + max(t.height(), 34) + 16
        self.halb = (w - 10) // 2
        self.k1 = Text(self, X, 0, self.halb, None, ue("NAME IN GTA"), groesse=8, gewicht=600, fg=F.LEISE)
        self.k2 = Text(self, X + self.halb + 10, 0, self.halb, None, ue("NAME IN DISCORD"), groesse=8, gewicht=600,
                       fg=F.LEISE)
        self.ed_gta = Feld(self, X, 0, self.halb, 34, groesse=10)
        self.ed_dc = Feld(self, X + self.halb + 10, 0, self.halb, 34, groesse=10)
        for e in (self.ed_gta, self.ed_dc):
            e.setStyleSheet(stil)
            e.returnPressed.connect(self.speichern)
        self.ed_dc.setPlaceholderText(ue("am besten der Benutzername"))
        self.info = Text(self, X, 0, w, None, " ", groesse=9, fg=F.GELB, umbruch=True)
        self.ok = Knopf(self, X, 0, self.halb, 38, ue("Speichern"), groesse=10, gewicht=700, fg=F.WEISS, bg=F.BTN_START,
                        ausrichtung="mitte", mitte=True)
        self.zu = Knopf(self, X + self.halb + 10, 0, self.halb, 38, ue("Fertig"), groesse=10, gewicht=700, fg=F.TEXT,
                        bg=F.BTN_NORM, ausrichtung="mitte", mitte=True)
        self.ok.geklickt.connect(self.speichern)
        self.zu.geklickt.connect(self.close)
        self.fuellen()
        offen = [n for n in crew.commend_fehlt if not crew.fester_name(n)]
        if offen:                                        # zuletzt nicht gefunden: GTA-Name steht schon da
            self.ed_gta.setText(offen[0])
            self.ed_dc.setFocus()

    def fuellen(self) -> None:
        for t in self.teile:
            t.hide()
            t.deleteLater()
        self.teile, self.weg, y = [], {}, self.y0
        namen = sorted(crew.feste_namen().items(), key=lambda x: x[0].lower())
        for gta, (dc, konto) in namen[:MAX]:
            a = Text(self, X, y, self.halb, 30, gta, groesse=10, gewicht=700, fg=F.WEISS, mitte=True, kuerzen=True)
            b = Text(self, X + self.halb + 10, y, self.halb - 36, 30, dc + (f"  ·  {konto}" if konto else ""), groesse=10,
                     fg=A.H1 if konto else F.TEXT, mitte=True, kuerzen=True)
            k = Knopf(self, B - X - 30, y, 30, 30, "✕", groesse=9, gewicht=700, fg=F.GEDIMMT, bg=F.BG2,
                      ausrichtung="mitte", mitte=True)
            k.setToolTip(ue("Zuordnung löschen"))
            k.geklickt.connect(lambda g=gta: self.loeschen(g))
            self.weg[gta] = k
            self.teile += [a, b, k]
            for t in (a, b, k):
                t.show()
            y += ZEILE
        if len(namen) > MAX:
            t = Text(self, X, y, B - 2 * X, None, ue("… und {1} weitere", len(namen) - MAX), groesse=9, fg=F.LEISE)
            t.show()
            self.teile.append(t)
            y += 24
        y += 10 if namen else 0
        for t in (self.k1, self.k2):
            t.move(t.x(), y)
        y += self.k1.height() + 5
        for e in (self.ed_gta, self.ed_dc):
            e.move(e.x(), y)
        y += 34 + 8
        self.info.move(self.info.x(), y)
        y += 24 + 8
        for k in (self.ok, self.zu):
            k.move(k.x(), y)
        self.setFixedSize(B, y + 38 + 20)

    def _sagen(self, text: str, farbe: str = "") -> None:
        self.info.farbe(farbe or F.GELB)
        self.info.setzen(text)

    def speichern(self) -> None:
        gta, dc = self.ed_gta.text().strip(), self.ed_dc.text().strip().lstrip("@").strip()
        if not gta or not dc:
            return self._sagen(ue("Bitte beide Namen eintragen"))
        if any(z in gta for z in "=[];"):
            return self._sagen(ue("Diese Zeichen gehen hier nicht: = [ ] ;"))
        try:
            crew.fester_name_setzen(gta, dc)
        except OSError as e:
            return self._sagen(ue("Fehler: {1}", repr(e)), F.ROT)
        self.ed_gta.clear()
        self.ed_dc.clear()
        self.fuellen()
        self._sagen(ue("Gespeichert – gilt ab dem nächsten Commend"), F.GRUEN)
        if self.fertig:
            self.fertig()

    def loeschen(self, gta: str) -> None:
        crew.fester_name_setzen(gta, "")
        self.fuellen()
        self._sagen(" ")
        if self.fertig:
            self.fertig()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)

    def closeEvent(self, e) -> None:
        NamenDialog.offen = None
        super().closeEvent(e)


def zeigen(fenster, stil: str, fertig=None) -> None:
    d = NamenDialog.offen
    if d is None:
        d = NamenDialog(fenster, stil, fertig)
        d.show()
    d.raise_()
    d.activateWindow()
