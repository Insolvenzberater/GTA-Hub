"""„Heißt in Discord anders“ – eigenes Fenster hinter dem Knopf „⋯“ beim Commenden (Wunsch 02.01.): links der Name in
GTA, rechts der in Discord. Unten eintragen, Zeile anklicken = ändern, ✕ = löschen. Wer beim letzten Commend fehlte, steht
gelb oben; mit „Speichern & commenden“ holt der Hub ihn gleich nach."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QFrame, QScrollArea, QWidget

from Module import crew, channel
from .cards import Knopf
from .language import ue
from .ui import A, F, Feld, Text, dunkel

FELD, LUFT = 30, 6


class NamenListe(QWidget):
    def __init__(self, eltern, x: int, y: int, w: int, h: int, stil: str, zeile: int = 26, groesse: int = 9):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.zeile, self.groesse, self.w = zeile, groesse, int(w)
        self.aendert, self._sig, self.zeilen = "", None, {}
        y_knopf = int(h) - FELD
        y_feld = y_knopf - LUFT - FELD
        self.rolle = QScrollArea(self)
        self.rolle.setGeometry(0, 0, int(w), max(zeile, y_feld - LUFT))
        self.rolle.setFrameShape(QFrame.Shape.NoFrame)
        self.rolle.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rolle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.rolle.setStyleSheet("QScrollArea { background: transparent; }"
                                 "QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }"
                                 "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
                                 "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
                                 f"QScrollBar::handle:vertical {{ background: #{F.LINIE}; border-radius: 3px; min-height: 24px; margin: 1px; }}")
        self.rolle.viewport().setAutoFillBackground(False)
        halb = (int(w) - LUFT) // 2
        self.ed_gta = Feld(self, 0, y_feld, halb, FELD, groesse=groesse)
        self.ed_dc = Feld(self, halb + LUFT, y_feld, int(w) - halb - LUFT, FELD, groesse=groesse)
        self.ed_gta.setPlaceholderText(ue("Name in GTA") if w > 260 else "GTA")
        self.ed_dc.setPlaceholderText(ue("Name in Discord") if w > 260 else "Discord")
        self.ed_dc.setToolTip(ue("Am besten der Benutzername aus dem Discord-Profil – der bleibt, auch wenn sich jemand umbenennt"))
        for e in (self.ed_gta, self.ed_dc):
            e.setStyleSheet(stil)
            e.returnPressed.connect(self.speichern)
            e.textChanged.connect(lambda _t: self._knopf_zeigen())
        self.ok = Knopf(self, 0, y_knopf, int(w), FELD, "", groesse=groesse, gewicht=700, fg=F.TEXT, bg=F.BTN_NORM,
                        ausrichtung="mitte", mitte=True)
        self.ok.geklickt.connect(self.speichern)
        self.auffrischen()

    # --- Anzeige -------------------------------------------------------------------------------------------------
    def auffrischen(self) -> None:
        """Vom Takt der Seite: nur neu aufbauen, wenn sich etwas geändert hat."""
        sig = (crew.fest_stand, tuple(crew.commend_fehlt), crew.nachholbar())
        if sig != self._sig:
            neu_offen = [n for n in crew.offene_namen() if self._sig is None or n not in self._sig[1]]
            self._sig = sig
            self._fuellen()
            if neu_offen and not self.ed_gta.text() and not self.ed_dc.text():
                self.ed_gta.setText(neu_offen[0])
                self.ed_gta.setCursorPosition(0)         # Namensanfang zeigen, wenn das Feld schmal ist
        self._knopf_zeigen()

    def _fuellen(self) -> None:
        innen, y, self.zeilen = QWidget(), 0, {}
        innen.setStyleSheet("background: transparent;")
        b, z = self.w - 10, self.zeile
        halb = (b - z - LUFT) // 2
        namen = sorted(crew.feste_namen().items(), key=lambda x: x[0].lower())
        for gta in crew.offene_namen():
            a = Text(innen, 0, y, halb, z, gta, groesse=self.groesse, gewicht=700, fg=F.GELB, mitte=True, kuerzen=True)
            d = Text(innen, halb + LUFT, y, b - halb - LUFT, z, ue("nicht gefunden"), groesse=self.groesse, fg=F.GELB,
                     mitte=True, kuerzen=True)
            for t in (a, d):
                t.setToolTip(ue("{1} wurde beim letzten Commend in Discord nicht gefunden – anklicken und den Namen dort eintragen", gta))
                t.geklickt.connect(lambda g=gta: self.waehlen(g))
            self.zeilen[gta] = (a, d)
            y += z
        for gta, (dc, konto) in namen:
            holen = gta in crew.nachholbar()
            rechts = z * (2 if holen else 1)
            a = Text(innen, 0, y, halb, z, gta, groesse=self.groesse, gewicht=700, fg=F.WEISS, mitte=True, kuerzen=True)
            d = Text(innen, halb + LUFT, y, b - halb - LUFT - rechts, z, dc, groesse=self.groesse,
                     fg=A.H1 if konto else F.TEXT, mitte=True, kuerzen=True)
            for t in (a, d):
                t.setToolTip(f"{gta} → {dc}" + (f"  ·  {konto}" if konto else "") + "\n" + ue("Anklicken zum Ändern"))
                t.geklickt.connect(lambda g=gta: self.waehlen(g))
            k = Knopf(innen, b - z, y + 1, z - 2, z - 2, "✕", groesse=8, gewicht=700, fg=F.GEDIMMT, bg=F.BG2,
                      ausrichtung="mitte", mitte=True)
            k.setToolTip(ue("Zuordnung löschen"))
            k.geklickt.connect(lambda g=gta: self.loeschen(g))
            teile = (a, d, k)
            if holen:
                n = Knopf(innen, b - 2 * z, y + 1, z - 2, z - 2, "👏", groesse=8, gewicht=700, fg=F.GELB, bg=F.BG2,
                          ausrichtung="mitte", mitte=True)
                n.setToolTip(ue("{1} fehlte beim letzten Commend – jetzt nachholen", gta))
                n.geklickt.connect(lambda g=gta: self.nachholen(g))
                teile += (n,)
            self.zeilen[gta] = teile
            y += z
        if not self.zeilen:
            Text(innen, 0, 2, b, None, ue("Noch niemand – unten eintragen"), groesse=self.groesse, fg=F.LEISE,
                 kuerzen=True)
            y = self.rolle.height()
        innen.resize(b, y)
        self.rolle.setWidget(innen)                      # die alte Liste räumt Qt dabei weg

    def _knopf_zeigen(self) -> None:
        gta = self.ed_gta.text().strip()
        fertig = bool(gta and self.ed_dc.text().strip())
        holen = crew.fehlte(gta) and crew.nachholen_geht()
        self.ok.setzen(ue("👏  Speichern & commenden") if holen else ue("Speichern") if self.aendert else ue("＋  Hinzufügen"))
        self.ok.farbe(F.WEISS if fertig else F.GEDIMMT, F.BTN_BLAU if fertig else F.BTN_NORM)

    # --- Knöpfe --------------------------------------------------------------------------------------------------
    def waehlen(self, gta: str) -> None:
        alt = crew.feste_namen().get(gta)
        self.aendert = gta if alt else ""
        self.ed_gta.setText(gta)
        self.ed_gta.setCursorPosition(0)
        self.ed_dc.setText(alt[0] if alt else "")
        self.ed_dc.setFocus()

    def speichern(self) -> None:
        gta, dc = self.ed_gta.text().strip(), self.ed_dc.text().strip().lstrip("@").strip()
        if not gta or not dc:
            return crew._c_setzen(ue("Bitte beide Namen eintragen"))
        if any(z in gta for z in "=[];"):
            return crew._c_setzen(ue("Diese Zeichen gehen hier nicht: = [ ] ;"))
        holen = crew.fehlte(gta) and crew.nachholen_geht()
        alt = crew.fester_name(gta) or crew.fester_name(self.aendert)
        try:
            if self.aendert and self.aendert != gta:
                crew.fester_name_setzen(self.aendert, "")
            crew.fester_name_setzen(gta, dc, alt[2] if alt and alt[1] == dc else "")
        except OSError as e:
            return crew._c_setzen(ue("Fehler: {1}", repr(e)), "fehler")
        self.aendert = ""
        self.ed_gta.clear()
        self.ed_dc.clear()
        if holen:
            self.nachholen(gta)
        else:
            crew._c_setzen(ue("Gespeichert – gilt ab dem nächsten Commend"), "ok")
        self.auffrischen()

    def nachholen(self, gta: str) -> None:
        channel.commend_nachholen(gta)

    def loeschen(self, gta: str) -> None:
        crew.fester_name_setzen(gta, "")
        if self.aendert == gta:
            self.aendert = ""
            self.ed_gta.clear()
            self.ed_dc.clear()
        self.auffrischen()


class NamenDialog(QDialog):
    """Die Liste in ihrem Fenster. Es bleibt offen, während commendet wird, und zeigt dann gleich, wer gefehlt hat."""
    BREIT, RAND = 520, 26

    def __init__(self, eltern, stil: str):
        super().__init__(eltern)
        self.setWindowTitle(ue("Namen zuordnen"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        b = self.BREIT - 2 * self.RAND
        kopf = Text(self, self.RAND, 24, b, None, ue("Wer heißt in Discord anders?"), groesse=15, gewicht=800, fg=F.WEISS)
        y = 24 + kopf.height() + 6
        was = Text(self, self.RAND, y, b, None, ue("Der Hub findet die meisten von selbst. Trag hier nur ein, wen er beim Commenden nicht gefunden hat."),
                   groesse=9.5, fg=F.TEXT, umbruch=True)
        was.resize(b, was.heightForWidth(b))
        y += was.height() + 16
        self.liste = NamenListe(self, self.RAND, y, b, 300, stil, 28, 10)
        self.meldung = Text(self, self.RAND, y + 308, b, 20, "", groesse=9, gewicht=600, fg=F.GEDIMMT, kuerzen=True)
        self.setFixedSize(self.BREIT, y + 308 + 20 + 18)
        self._uhr = QTimer(self)
        self._uhr.timeout.connect(self.auffrischen)
        self._uhr.start(400)
        self.auffrischen()
        dunkel(self)

    def auffrischen(self) -> None:
        self.liste.auffrischen()
        self.meldung.setzen(crew.commend_meldung)
