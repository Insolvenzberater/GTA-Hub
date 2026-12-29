"""Tastatur-Bild für die Seite „GTA-Hotkeys“ (Wunsch 25.12.: einfache Auswahl, einfache Ansicht).
1.4.1: belegte Tasten leuchten, die Maus ist als Maus gezeichnet. 1.6.10: F13–F24 stehen immer über F1–F12."""
from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from Module import gtakeys as gt
from .language import ue
from .ui import A, F, schrift

_R = lambda text: ["KEY_" + t if t[:4] not in ("MOUS", "IOM_") else t for t in text.split()]      # noqa: E731
# (x, y, [(taste, breite)]) in Tastenbreiten, wie auf einer normalen Tastatur
_REIHEN = [
    (2, 0, [(t, 1) for t in _R("F13 F14 F15 F16")]), (6.5, 0, [(t, 1) for t in _R("F17 F18 F19 F20")]),
    (11, 0, [(t, 1) for t in _R("F21 F22 F23 F24")]),
    (0, 0.95, [("KEY_ESCAPE", 1)]), (2, 0.95, [(t, 1) for t in _R("F1 F2 F3 F4")]), (6.5, 0.95, [(t, 1) for t in _R("F5 F6 F7 F8")]),
    (11, 0.95, [(t, 1) for t in _R("F9 F10 F11 F12")]), (15.35, 0.95, [("KEY_SNAPSHOT", 1), ("KEY_SCROLL", 1)]),
    (0, 2.1, [(t, 1) for t in _R("GRAVE 1 2 3 4 5 6 7 8 9 0 MINUS PLUS")] + [("KEY_BACK", 2)]),
    (15.35, 2.1, [(t, 1) for t in _R("INSERT HOME PAGEUP")]), (19.7, 2.1, [(t, 1) for t in _R("DIVIDE MULTIPLY SUBTRACT")]),
    (0, 3.1, [("KEY_TAB", 1.5)] + [(t, 1) for t in _R("Q W E R T Y U I O P LBRACKET RBRACKET")] + [("KEY_RETURN", 1.5)]),
    (15.35, 3.1, [(t, 1) for t in _R("DELETE END PAGEDOWN")]), (18.7, 3.1, [(t, 1) for t in _R("NUMPAD7 NUMPAD8 NUMPAD9 ADD")]),
    (0, 4.1, [("KEY_CAPITAL", 1.75)] + [(t, 1) for t in _R("A S D F G H J K L SEMICOLON APOSTROPHE BACKSLASH")]),
    (18.7, 4.1, [(t, 1) for t in _R("NUMPAD4 NUMPAD5 NUMPAD6")]),
    (0, 5.1, [("KEY_LSHIFT", 1.25)] + [(t, 1) for t in _R("OEM_102 Z X C V B N M COMMA PERIOD SLASH")] + [("KEY_RSHIFT", 2.75)]),
    (16.35, 5.1, [("KEY_UP", 1)]), (18.7, 5.1, [(t, 1) for t in _R("NUMPAD1 NUMPAD2 NUMPAD3 NUMPADENTER")]),
    (0, 6.1, [("KEY_LCONTROL", 1.5), ("KEY_LWIN", 1.25), ("KEY_LMENU", 1.25), ("KEY_SPACE", 6.25), ("KEY_RMENU", 1.25),
              ("KEY_RWIN", 1), ("KEY_APPS", 1), ("KEY_RCONTROL", 1.5)]),
    (15.35, 6.1, [(t, 1) for t in _R("LEFT DOWN RIGHT")]), (18.7, 6.1, [("KEY_NUMPAD0", 2), ("KEY_DECIMAL", 1)])]
TASTEN_BREIT, RECHTS = 22.7, 15.35                         # RECHTS: hier beginnt der Block neben dem Buchstabenfeld
# Maus rechts neben der Tastatur: (x, y, b, h) in Tastenbreiten ab ihrer linken Kante
_MAUS_BILD = {"MOUSE_LEFT": (0.15, 0.15, 1.25, 1.9), "IOM_WHEEL_UP": (1.45, 0.15, 0.8, 0.6), "MOUSE_MIDDLE": (1.45, 0.8, 0.8, 0.6),
              "IOM_WHEEL_DOWN": (1.45, 1.45, 0.8, 0.6), "MOUSE_RIGHT": (2.3, 0.15, 1.25, 1.9),
              "MOUSE_EXTRABTN2": (0.15, 2.4, 1.0, 0.75), "MOUSE_EXTRABTN1": (0.15, 3.2, 1.0, 0.75)}
MAUS_BREIT, MAUS_HOCH = 3.7, 5.1
BREIT = TASTEN_BREIT + 0.75 + MAUS_BREIT                   # mit Maus daneben (großes Fenster)
_KURZ = {"MOUSE_LEFT": "M1", "MOUSE_RIGHT": "M2", "MOUSE_MIDDLE": "M3", "MOUSE_EXTRABTN1": "M4", "MOUSE_EXTRABTN2": "M5",
         "IOM_WHEEL_UP": "↑", "IOM_WHEEL_DOWN": "↓"}


def hoch(maus_daneben: bool) -> float:
    """Höhe in Tastenbreiten. Ohne Maus daneben liegen ihre Tasten oben rechts und die Farben kommen darunter."""
    return 7.15 if maus_daneben else 7.95


def grund(eltern, x, y, w, h) -> QWidget:
    """Dunkle Fläche: die Tastatur hebt sich klar vom Feld ab."""
    g = QWidget(eltern)
    g.setObjectName("grund")
    g.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    g.setStyleSheet("#grund { background: rgba(0, 0, 0, 120); border: 1px solid rgba(255, 255, 255, 38); border-radius: 10px; }")
    g.setGeometry(int(x), int(y), int(w), int(h))
    return g


class Tastatur(QWidget):
    """Klick auf eine Taste -> geklickt(taste), das zeigt nur, was darauf liegt. Erst nach aufnehmen() wählt ein Klick oder die
    nächste echte Taste sie aus -> gewaehlt(taste), Esc bricht ab."""
    WAECHST = True                    # Lib\transition.py: wird beim Maximieren als Ganzes größer
    geklickt = Signal(str)
    gewaehlt = Signal(str)
    gezeigt = Signal(str)                                  # Maus liegt auf dieser Taste ("" = auf keiner)
    aufnahme = Signal(bool)
    nimmt_auf = False                                      # Qt ruft event() schon beim Aufbau

    def __init__(self, eltern, x, y, w, h, maus_daneben: bool = True):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.stand, self._hover = {}, ""
        ex, ey = (w - 2) / (BREIT if maus_daneben else TASTEN_BREIT), (h - 2) / hoch(maus_daneben)
        lu = max(2.0, ex * 0.07)
        self.felder, self.koerper = [], None
        for rx, ry, tasten in _REIHEN:
            for t, b in tasten:
                self.felder.append((t, QRectF(1 + rx * ex, 1 + ry * ey, b * ex - lu, ey - lu)))
                rx += b
        if maus_daneben:
            mx, my = 1 + (TASTEN_BREIT + 0.75) * ex, 1 + 1.5 * ey
            self.koerper = QRectF(mx, my, MAUS_BREIT * ex - 2, MAUS_HOCH * ey)
            self.felder += [(t, QRectF(mx + a * ex, my + b * ey, c * ex, d * ey)) for t, (a, b, c, d) in _MAUS_BILD.items()]
            self.legende = QRectF(1 + RECHTS * ex, 1, (BREIT - RECHTS) * ex, ey - lu)
        else:                                              # kleines Fenster: Maustasten oben rechts neben F13–F24
            b = (TASTEN_BREIT - RECHTS) * ex / 7
            self.felder += [(t, QRectF(1 + RECHTS * ex + n * b, 1, b - lu, ey - lu)) for n, t in enumerate(
                ("MOUSE_LEFT", "MOUSE_RIGHT", "MOUSE_MIDDLE", "MOUSE_EXTRABTN1", "MOUSE_EXTRABTN2", *gt.RAD))]
            self.legende = QRectF(1, 1 + 7.2 * ey, TASTEN_BREIT * ex, 0.7 * ey)

    def setzen(self, stand: dict) -> None:
        """{taste: Art oder (Art, Punkt, hell)}, Art = "wahl" | "belegt" | "woanders" | "frei" | "fest" (Belegung: "hub" | "gta")"""
        stand = {t: a if isinstance(a, tuple) else (a, False, False) for t, a in stand.items()}
        if stand != self.stand:
            self.stand = stand
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        klein = self.felder[0][1].width() < 30
        if self.koerper:
            k = self.koerper
            p.setPen(QPen(QColor(255, 255, 255, 34), 1.2))
            p.setBrush(QColor(255, 255, 255, 8))
            p.drawRoundedRect(k, k.width() * 0.4, k.width() * 0.42)
        for t, r in self.felder:
            text = self._bunt(p, r, min(7.0, r.height() * 0.24), self.stand.get(t, ("frei", False, False)), t == self._hover)
            s = _KURZ.get(t) or gt.taste_text(t)
            if t.startswith("KEY_NUMPAD") and t != "KEY_NUMPADENTER" or t in ("KEY_ADD", "KEY_SUBTRACT", "KEY_MULTIPLY", "KEY_DIVIDE",
                                                                             "KEY_DECIMAL"):
                s = s.removeprefix("Num ")
            if t == "KEY_NUMPADENTER":
                s = "↵"
            gr = 8.0 if klein else 9.5
            f = schrift(gr, 700)
            while QFontMetricsF(f).horizontalAdvance(s) > r.width() - 3 and gr > 5.2:
                gr -= 0.4
                f = schrift(gr, 700)
            p.setFont(f)
            p.setPen(text)
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), s)
        self._legende(p, 8 if klein else 9)
        p.end()

    @staticmethod
    def farben(art: str, hv: bool) -> tuple:
        """(Fläche, Rand, Schrift) – eine Farbe für das, worum es auf der Seite geht, alles andere bleibt neutral"""
        if art in ("hub", "belegt"):
            return QColor(*A.RGB, 170 if hv else 92), QColor(*A.RGB, 255), QColor("#FFFFFF")
        if art == "frei":
            return QColor(255, 255, 255, 70 if hv else 26), QColor(255, 255, 255, 255 if hv else 190), QColor("#FFFFFF")
        if art in ("gta", "woanders"):
            return QColor(255, 255, 255, 40 if hv else 20), QColor(255, 255, 255, 70 if hv else 0), QColor("#C3CAD3" if hv else "#7F8996")
        return QColor(0, 0, 0, 0), QColor(255, 255, 255, 14), QColor("#39404A")

    def _bunt(self, p, r: QRectF, rund: float, st: tuple, hv: bool) -> QColor:
        art, punkt, hell = st
        if art == "wahl":
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor("#" + A.H1))
            g.setColorAt(1, QColor("#" + A.H2))
            flaeche, rand, text = QBrush(g), QColor("#FFFFFF"), QColor("#06120E")
        else:
            flaeche, rand, text = self.farben(art, hv or hell)
        if hell:
            rand = QColor("#FFFFFF")
        p.setBrush(flaeche)
        p.setPen(QPen(rand, 1.8 if art == "wahl" or hell else 1.2) if rand.alpha() else QPen(Qt.PenStyle.NoPen))
        p.drawRoundedRect(r, rund, rund)
        if punkt and art != "wahl":
            d = max(4.0, r.height() * 0.16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#" + A.H1))
            p.drawEllipse(QRectF(r.right() - d - 4, r.top() + 4, d, d))
        return text

    legende_arten = (("frei", "frei"), ("belegt", "belegt"), ("woanders", "woanders belegt"))

    def _farben(self) -> list:
        """[(Fläche, Rand, Text)] der Legende"""
        aus = [(*self.farben(art, False)[:2], ue(text)) for art, text in self.legende_arten]
        return [(flaeche, rand if rand.alpha() else QColor(255, 255, 255, 40), text) for flaeche, rand, text in aus]

    def _legende(self, p, gr: float) -> None:
        """Was die Farben heißen: mit Maus oben rechts neben F13–F24, sonst mittig unter der Tastatur."""
        f = schrift(gr, 600)
        p.setFont(f)
        teile, feld, fm, d = self._farben(), self.legende, QFontMetricsF(f), gr + 3
        texte = sum(d + 8 + fm.horizontalAdvance(t) for _, _, t in teile)
        luft = min(gr * 2.2, max(6.0, (feld.width() - texte) / 2))
        x, m = feld.left() + (0 if self.koerper else (feld.width() - texte - 2 * luft) / 2), feld.center().y()
        for flaeche, rand, text in teile:
            p.setPen(QPen(rand, 1.2))
            p.setBrush(flaeche)
            p.drawRoundedRect(QRectF(x, m - d / 2, d, d), 3.5, 3.5)
            p.setPen(QColor("#C3CAD3"))
            b = fm.horizontalAdvance(text) + 2
            p.drawText(QRectF(x + d + 6, feld.top(), b, feld.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
            x += d + 6 + b + luft

    def _unter(self, pos) -> str:
        return next((t for t, r in self.felder if r.contains(pos)), "")

    def mouseMoveEvent(self, e) -> None:
        t = self._unter(e.position())
        if t != self._hover:
            self._hover = t
            self.setCursor(Qt.CursorShape.PointingHandCursor if t else Qt.CursorShape.ArrowCursor)
            self.gezeigt.emit(t)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = ""
        self.gezeigt.emit("")
        self.update()

    def mousePressEvent(self, e) -> None:
        t = self._unter(e.position())
        if t and e.button() == Qt.MouseButton.LeftButton:
            if self.nimmt_auf:
                self.gewaehlt.emit(t)
                self.aufnehmen(False)
            else:
                self.geklickt.emit(t)
        else:
            e.ignore()                                     # daneben: Lib\window.py lässt die Auswahl los

    # --- echte Taste drücken
    def aufnehmen(self, an: bool) -> None:
        if an != self.nimmt_auf:
            self.nimmt_auf = an
            if an:
                self.setFocus()
            else:
                self.clearFocus()
            self.aufnahme.emit(an)
            self.update()

    def event(self, e) -> bool:
        if self.nimmt_auf and e.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            e.accept()                                     # auch Tab, Alt und Kürzel gehören jetzt der Aufnahme
            if e.type() == QEvent.Type.KeyPress and not e.isAutoRepeat():
                self.taste_gedrueckt(e.nativeScanCode())
            return True
        return super().event(e)

    def taste_gedrueckt(self, sc: int) -> None:
        t = gt.SCAN.get(sc & 0x1FF) or gt.SCAN.get(sc & 0xFF)
        if not t:
            return
        if t != "KEY_ESCAPE":
            self.gewaehlt.emit(t)
        self.aufnehmen(False)

    def focusOutEvent(self, e) -> None:
        self.aufnehmen(False)
        super().focusOutEvent(e)
