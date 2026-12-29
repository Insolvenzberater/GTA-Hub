"""Tastatur-Bild für die Seite „GTA-Hotkeys“ (Wunsch 25.12.: einfache Auswahl, einfache Ansicht).
1.4.1: belegte Tasten leuchten, die Maus ist als Maus gezeichnet, F13–F24 stehen unten und nur, solange man eine Taste wählt."""
from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from Module import gtakeys as gt
from .language import ue
from .ui import A, F, schrift

_R = lambda text: ["KEY_" + t if t[:4] not in ("MOUS", "IOM_") else t for t in text.split()]      # noqa: E731
# (x, y, [(taste, breite)]) in Tastenbreiten, wie auf einer normalen Tastatur
_REIHEN = [
    (0, 0.0, [("KEY_ESCAPE", 1)]), (2, 0.0, [(t, 1) for t in _R("F1 F2 F3 F4")]), (6.5, 0.0, [(t, 1) for t in _R("F5 F6 F7 F8")]),
    (11, 0.0, [(t, 1) for t in _R("F9 F10 F11 F12")]), (15.35, 0.0, [("KEY_SNAPSHOT", 1), ("KEY_SCROLL", 1)]),
    (0, 1.15, [(t, 1) for t in _R("GRAVE 1 2 3 4 5 6 7 8 9 0 MINUS PLUS")] + [("KEY_BACK", 2)]),
    (15.35, 1.15, [(t, 1) for t in _R("INSERT HOME PAGEUP")]), (19.7, 1.15, [(t, 1) for t in _R("DIVIDE MULTIPLY SUBTRACT")]),
    (0, 2.15, [("KEY_TAB", 1.5)] + [(t, 1) for t in _R("Q W E R T Y U I O P LBRACKET RBRACKET")] + [("KEY_RETURN", 1.5)]),
    (15.35, 2.15, [(t, 1) for t in _R("DELETE END PAGEDOWN")]), (18.7, 2.15, [(t, 1) for t in _R("NUMPAD7 NUMPAD8 NUMPAD9 ADD")]),
    (0, 3.15, [("KEY_CAPITAL", 1.75)] + [(t, 1) for t in _R("A S D F G H J K L SEMICOLON APOSTROPHE BACKSLASH")]),
    (18.7, 3.15, [(t, 1) for t in _R("NUMPAD4 NUMPAD5 NUMPAD6")]),
    (0, 4.15, [("KEY_LSHIFT", 1.25)] + [(t, 1) for t in _R("OEM_102 Z X C V B N M COMMA PERIOD SLASH")] + [("KEY_RSHIFT", 2.75)]),
    (16.35, 4.15, [("KEY_UP", 1)]), (18.7, 4.15, [(t, 1) for t in _R("NUMPAD1 NUMPAD2 NUMPAD3 NUMPADENTER")]),
    (0, 5.15, [("KEY_LCONTROL", 1.5), ("KEY_LWIN", 1.25), ("KEY_LMENU", 1.25), ("KEY_SPACE", 6.25), ("KEY_RMENU", 1.25),
              ("KEY_RWIN", 1), ("KEY_APPS", 1), ("KEY_RCONTROL", 1.5)]),
    (15.35, 5.15, [(t, 1) for t in _R("LEFT DOWN RIGHT")]), (18.7, 5.15, [("KEY_NUMPAD0", 2), ("KEY_DECIMAL", 1)])]
TASTEN_BREIT, HOCH = 22.7, 7.35
UNTEN = 6.4                                                # Reihe unter der Leertaste: Farben bzw. tote Tasten
# Maus rechts neben der Tastatur: (x, y, b, h) in Tastenbreiten ab ihrer linken Kante
_MAUS_BILD = {"MOUSE_LEFT": (0.15, 0.15, 1.25, 1.9), "IOM_WHEEL_UP": (1.45, 0.15, 0.8, 0.6), "MOUSE_MIDDLE": (1.45, 0.8, 0.8, 0.6),
              "IOM_WHEEL_DOWN": (1.45, 1.45, 0.8, 0.6), "MOUSE_RIGHT": (2.3, 0.15, 1.25, 1.9),
              "MOUSE_EXTRABTN2": (0.15, 2.4, 1.0, 0.75), "MOUSE_EXTRABTN1": (0.15, 3.2, 1.0, 0.75)}
MAUS_BREIT, MAUS_HOCH = 3.7, 5.1
BREIT = TASTEN_BREIT + 0.75 + MAUS_BREIT                   # mit Maus daneben (großes Fenster)
_KURZ = {"MOUSE_LEFT": "M1", "MOUSE_RIGHT": "M2", "MOUSE_MIDDLE": "M3", "MOUSE_EXTRABTN1": "M4", "MOUSE_EXTRABTN2": "M5",
         "IOM_WHEEL_UP": "↑", "IOM_WHEEL_DOWN": "↓"}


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
        ex, ey = (w - 2) / (BREIT if maus_daneben else TASTEN_BREIT), (h - 2) / HOCH
        lu = max(2.0, ex * 0.07)
        self.felder, self.koerper, self.reihe = [], None, 1 + UNTEN * ey
        for rx, ry, tasten in _REIHEN:
            for t, b in tasten:
                self.felder.append((t, QRectF(1 + rx * ex, 1 + ry * ey, b * ex - lu, ey - lu)))
                rx += b
        if maus_daneben:
            mx, my = 1 + (TASTEN_BREIT + 0.75) * ex, 1 + 0.55 * ey
            self.koerper = QRectF(mx, my, MAUS_BREIT * ex - 2, MAUS_HOCH * ey)
            self.felder += [(t, QRectF(mx + a * ex, my + b * ey, c * ex, d * ey)) for t, (a, b, c, d) in _MAUS_BILD.items()]
            self.legende_ab = 1.0
        else:                                              # kleines Fenster: Maustasten links in der untersten Reihe
            self.felder += [(t, QRectF(1 + n * 1.15 * ex, self.reihe, 1.15 * ex - lu, ey * 0.9 - lu)) for n, t in enumerate(
                ("MOUSE_LEFT", "MOUSE_RIGHT", "MOUSE_MIDDLE", "MOUSE_EXTRABTN1", "MOUSE_EXTRABTN2", *gt.RAD))]
            self.legende_ab = 1 + 8.6 * ex
        tb = (TASTEN_BREIT * ex - self.legende_ab) / len(gt.TOT)
        self.tote = [(t, QRectF(self.legende_ab + n * tb, self.reihe, tb - lu, ey * 0.9 - lu)) for n, t in enumerate(gt.TOT)]

    def alle(self) -> list:
        """Was gerade zu sehen ist: die toten Tasten nur beim Belegen."""
        return self.felder + (self.tote if self.nimmt_auf else [])

    def setzen(self, stand: dict) -> None:
        """{taste: "wahl" | "belegt" | "hub" | "fest"} – alles andere ist frei"""
        if stand != self.stand:
            self.stand = dict(stand)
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
        for t, r in self.alle():
            st, hv = self.stand.get(t, "frei"), t == self._hover
            rund = min(7.0, r.height() * 0.24)
            stift, text = QPen(QColor(255, 255, 255, 26), 1), QColor("#7D8794")
            if isinstance(st, tuple):                      # Hotkeys-Tab: eigene Farben (Lib/hotkeytable.py)
                text = self._bunt(p, r, rund, st, hv)
            elif st == "wahl":
                g = QLinearGradient(r.topLeft(), r.bottomRight())
                g.setColorAt(0, QColor("#" + A.H1))
                g.setColorAt(1, QColor("#" + A.H2))
                p.setBrush(QBrush(g))
                stift, text = QPen(Qt.PenStyle.NoPen), QColor("#06120E")
            elif st == "belegt":                           # leuchtet: liegt in dieser Lage schon etwas drauf
                p.setBrush(QColor(*A.RGB, 92 if hv else 50))
                stift, text = QPen(QColor(*A.RGB, 235 if hv else 150), 1), QColor("#F2F5F8")
            elif st == "hub":
                p.setBrush(QColor(139, 92, 246, 80 if hv else 46))
                stift, text = QPen(QColor(139, 92, 246, 200 if hv else 130), 1), QColor("#C9B8FF")
            elif st == "frei":
                p.setBrush(QColor(255, 255, 255, 26 if hv else 9))
                stift.setColor(QColor(255, 255, 255, 110 if hv else 34))
                text = QColor("#DDE3EA" if hv else "#8F9AA7")
            else:
                p.setBrush(QColor(0, 0, 0, 70))
                text = QColor("#4A525D")
            if not isinstance(st, tuple):
                p.setPen(stift)
                p.drawRoundedRect(r, rund, rund)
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
        if not self.nimmt_auf:
            self._legende(p, 8 if klein else 9)
        p.end()

    def _legende(self, p, gr: float) -> None:
        """Unter der Leertaste: was die Farben heißen."""
        f = schrift(gr, 600)
        p.setFont(f)
        x, h, fm = self.legende_ab + 4, self.tote[0][1].height(), QFontMetricsF(f)
        for farbe, rand, text in ((QColor(*A.RGB, 70), QColor(*A.RGB, 200), ue("belegt")), (QColor(255, 255, 255, 12), QColor(255, 255, 255, 70), ue("frei")),
                                  (QColor(139, 92, 246, 70), QColor(139, 92, 246, 190), ue("nimmt der Hub"))):
            d = gr + 3
            p.setPen(QPen(rand, 1))
            p.setBrush(farbe)
            p.drawRoundedRect(QRectF(x, self.reihe + h / 2 - d / 2, d, d), 3, 3)
            p.setPen(QColor("#9AA4B1"))
            b = fm.horizontalAdvance(text) + 2
            p.drawText(QRectF(x + d + 6, self.reihe, b, h), int(Qt.AlignmentFlag.AlignVCenter), text)
            x += d + b + 6 + gr * 1.8

    def _unter(self, pos) -> str:
        return next((t for t, r in self.alle() if r.contains(pos)), "")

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
                self.aufnehmen(False)
                self.gewaehlt.emit(t)
            else:
                self.geklickt.emit(t)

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
        self.aufnehmen(False)
        if t != "KEY_ESCAPE":
            self.gewaehlt.emit(t)

    def focusOutEvent(self, e) -> None:
        self.aufnehmen(False)
        super().focusOutEvent(e)
