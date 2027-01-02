"""Tastatur-Bild für die Seiten „Hotkeys“ und „Tastenbelegung“. Freie Tasten sind helle Kappen, auf denen sich etwas ablegen lässt;
belegte liegen dunkel und flach daneben. Gewählt oder unter der Maus heißt nur: ein Ring außen herum, die Farbe bleibt.
F13 bis F24 stehen klein über dem Nummernblock. Unten rechts stellt man QWERTZ oder QWERTY ein."""
import math
import time

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from Module import gtakeys as gt

from .language import ue
from .ui import A, F, schrift

_R = lambda text: ["KEY_" + t if t[:4] not in ("MOUS", "IOM_") else t for t in text.split()]      # noqa: E731
_Z = (1.15, 2.15, 3.15, 4.15, 5.15)                         # Oberkanten der fünf Reihen unter F1 bis F12
RECHTS, NUM = 15.35, 18.7                                   # hier beginnen der mittlere Block und der Nummernblock
# (x, y, [(taste, breite)]) in Tastenbreiten, wie auf einer normalen Tastatur
_REIHEN = [
    (0, 0, [("KEY_ESCAPE", 1)]), (2, 0, [(t, 1) for t in _R("F1 F2 F3 F4")]), (6.5, 0, [(t, 1) for t in _R("F5 F6 F7 F8")]),
    (11, 0, [(t, 1) for t in _R("F9 F10 F11 F12")]), (RECHTS, 0, [(t, 1) for t in _R("SNAPSHOT SCROLL PAUSE")]),
    (0, _Z[0], [(t, 1) for t in _R("GRAVE 1 2 3 4 5 6 7 8 9 0 MINUS PLUS")] + [("KEY_BACK", 2)]),
    (RECHTS, _Z[0], [(t, 1) for t in _R("INSERT HOME PAGEUP")]), (NUM, _Z[0], [(t, 1) for t in _R("NUMLOCK DIVIDE MULTIPLY SUBTRACT")]),
    (0, _Z[1], [("KEY_TAB", 1.5)] + [(t, 1) for t in _R("Q W E R T Y U I O P LBRACKET RBRACKET")] + [("KEY_RETURN", 1.5)]),
    (RECHTS, _Z[1], [(t, 1) for t in _R("DELETE END PAGEDOWN")]), (NUM, _Z[1], [(t, 1) for t in _R("NUMPAD7 NUMPAD8 NUMPAD9")]),
    (0, _Z[2], [("KEY_CAPITAL", 1.75)] + [(t, 1) for t in _R("A S D F G H J K L SEMICOLON APOSTROPHE BACKSLASH")]),
    (NUM, _Z[2], [(t, 1) for t in _R("NUMPAD4 NUMPAD5 NUMPAD6")]),
    (0, _Z[3], [("KEY_LSHIFT", 1.25)] + [(t, 1) for t in _R("OEM_102 Z X C V B N M COMMA PERIOD SLASH")] + [("KEY_RSHIFT", 2.75)]),
    (RECHTS + 1, _Z[3], [("KEY_UP", 1)]), (NUM, _Z[3], [(t, 1) for t in _R("NUMPAD1 NUMPAD2 NUMPAD3")]),
    (0, _Z[4], [("KEY_LCONTROL", 1.5), ("KEY_LWIN", 1.25), ("KEY_LMENU", 1.25), ("KEY_SPACE", 6.25), ("KEY_RMENU", 1.25),
                ("KEY_RWIN", 1), ("KEY_APPS", 1), ("KEY_RCONTROL", 1.5)]),
    (RECHTS, _Z[4], [(t, 1) for t in _R("LEFT DOWN RIGHT")]), (NUM, _Z[4], [("KEY_NUMPAD0", 2), ("KEY_DECIMAL", 1)])]
# Tasten mit eigener Höhe: (x, y, b, h)
_EIGEN = {"KEY_ADD": (NUM + 3, _Z[1], 1, 2), "KEY_NUMPADENTER": (NUM + 3, _Z[3], 1, 2)}
_EIGEN.update({f"KEY_F{13 + i}": (NUM + i % 6 * 2 / 3, i // 6 * 0.5, 2 / 3, 0.5) for i in range(12)})
TASTEN_BREIT = 22.7
# Maus rechts neben der Tastatur: (x, y, b, h) in Tastenbreiten ab ihrer linken Kante
_MAUS_BILD = {"MOUSE_LEFT": (0.15, 0.15, 1.25, 1.9), "IOM_WHEEL_UP": (1.45, 0.15, 0.8, 0.6), "MOUSE_MIDDLE": (1.45, 0.8, 0.8, 0.6),
              "IOM_WHEEL_DOWN": (1.45, 1.45, 0.8, 0.6), "MOUSE_RIGHT": (2.3, 0.15, 1.25, 1.9),
              "MOUSE_EXTRABTN2": (0.15, 2.4, 1.0, 0.75), "MOUSE_EXTRABTN1": (0.15, 3.2, 1.0, 0.75)}
MAUS_BREIT, MAUS_HOCH, MAUS_Y = 3.7, 5.1, 0.55
BREIT = TASTEN_BREIT + 0.75 + MAUS_BREIT                   # mit Maus daneben (großes Fenster)
UNTEN = 6.4                                                # ab hier: Legende, Umschalter, im kleinen Fenster auch die Maustasten
_KURZ = {"MOUSE_LEFT": "M1", "MOUSE_RIGHT": "M2", "MOUSE_MIDDLE": "M3", "MOUSE_EXTRABTN1": "M4", "MOUSE_EXTRABTN2": "M5",
         "IOM_WHEEL_UP": "↑", "IOM_WHEEL_DOWN": "↓", "KEY_NUMLOCK": "Num", "KEY_NUMPADENTER": "↵"}
MITTE, LINKS = int(Qt.AlignmentFlag.AlignCenter), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
BLINKEN = 2.1                                              # s, drei weiche Pulse


def hoch(maus_daneben: bool) -> float:
    """Höhe in Tastenbreiten. Ohne Maus daneben liegen ihre Tasten in der untersten Zeile."""
    return UNTEN + (0.75 if maus_daneben else 0.95)


def grund(eltern, x, y, w, h) -> QWidget:
    """Dunkle Fläche: die Tastatur hebt sich klar vom Feld ab."""
    g = QWidget(eltern)
    g.setObjectName("grund")
    g.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    g.setStyleSheet("#grund { background: rgba(0, 0, 0, 120); border: 1px solid rgba(255, 255, 255, 38); border-radius: 10px; }")
    g.setGeometry(int(x), int(y), int(w), int(h))
    return g


class Tastatur(QWidget):
    """Klick auf eine Taste -> geklickt(taste). Erst nach aufnehmen() wählt ein Klick oder die nächste echte Taste sie aus
    -> gewaehlt(taste), Esc bricht ab."""
    WAECHST = True                    # Lib\transition.py: wird beim Maximieren als Ganzes größer
    geklickt = Signal(str)
    gewaehlt = Signal(str)
    gezeigt = Signal(str)                                  # Maus liegt auf dieser Taste ("" = auf keiner)
    aufnahme = Signal(bool)
    umgestellt = Signal()                                  # QWERTZ <-> QWERTY
    nimmt_auf = False                                      # Qt ruft event() schon beim Aufbau
    legende_arten = (("frei", "frei"), ("belegt", "belegt"), ("woanders", "woanders belegt"))

    def __init__(self, eltern, x, y, w, h, maus_daneben: bool = True):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.stand, self._hover, self.seit = {}, "", 0.0
        ex, ey = (w - 2) / (BREIT if maus_daneben else TASTEN_BREIT), (h - 2) / hoch(maus_daneben)
        lu = max(2.0, ex * 0.08)
        self.felder, self.koerper = [], None
        for rx, ry, tasten in _REIHEN:
            for t, b in tasten:
                self.felder.append((t, QRectF(1 + rx * ex, 1 + ry * ey, b * ex - lu, ey - lu)))
                rx += b
        self.felder += [(t, QRectF(1 + a * ex, 1 + b * ey, c * ex - lu * (.7 if d < 1 else 1), d * ey - lu * (.7 if d < 1 else 1)))
                        for t, (a, b, c, d) in _EIGEN.items()]
        uy, uh = 1 + UNTEN * ey, (hoch(maus_daneben) - UNTEN) * ey - 1
        links = 1.0
        if maus_daneben:
            mx, my = 1 + (TASTEN_BREIT + 0.75) * ex, 1 + MAUS_Y * ey
            self.koerper = QRectF(mx, my, MAUS_BREIT * ex - 2, MAUS_HOCH * ey)
            self.felder += [(t, QRectF(mx + a * ex, my + b * ey, c * ex, d * ey)) for t, (a, b, c, d) in _MAUS_BILD.items()]
        else:                                              # kleines Fenster: Maustasten unten links
            self.felder += [(t, QRectF(1 + n * .95 * ex, uy, .95 * ex - lu, uh)) for n, t in enumerate(
                ("MOUSE_LEFT", "MOUSE_RIGHT", "MOUSE_MIDDLE", "MOUSE_EXTRABTN1", "MOUSE_EXTRABTN2", *gt.RAD))]
            links = 1 + 7 * .95 * ex + 8
        self.klein = ex < 30
        self.gr_unten = 7.2 if self.klein else 9
        fm = QFontMetricsF(schrift(self.gr_unten, 700))
        sb = fm.horizontalAdvance("QWERTZ") + (8 if self.klein else 18)
        self.schalter = QRectF(w - 2 * sb - 1, uy + 1, 2 * sb, uh - 1)
        self.legende = QRectF(links, uy, self.schalter.x() - links - 8, uh)
        self.uhr = QTimer(self)
        self.uhr.setInterval(33)
        self.uhr.timeout.connect(self._puls)

    def setzen(self, stand: dict) -> None:
        """{taste: Art oder (Art, Punkt, Ring)}, Art = "frei" | "belegt" | "woanders" | "fest" (Hotkeys: "hub" | "gta"),
        Punkt = dazu noch etwas mit Strg, Alt oder Shift, Ring = "" | "hell" (unter der Maus) | "wahl" """
        stand = {t: a if isinstance(a, tuple) else (a, False, "") for t, a in stand.items()}
        if stand != self.stand:
            self.stand = stand
            self.update()

    def blinken(self) -> None:
        """Alle freien Tasten leuchten ein paarmal auf: dort geht es"""
        self.seit = time.monotonic()
        self.uhr.start()
        self.update()

    def _puls(self) -> None:
        if time.monotonic() - self.seit > BLINKEN:
            self.seit = 0.0
            self.uhr.stop()
        self.update()

    # --- Malen --------------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        puls = 0.0
        if self.seit:
            puls = .5 - .5 * math.cos((time.monotonic() - self.seit) / BLINKEN * 3 * 2 * math.pi)
        if self.koerper:
            k = self.koerper
            p.setPen(QPen(QColor(255, 255, 255, 34), 1.2))
            p.setBrush(QColor(255, 255, 255, 6))
            p.drawRoundedRect(k, k.width() * 0.4, k.width() * 0.42)
        ringe = []
        for t, r in self.felder:
            art, punkt, ring = self.stand.get(t, ("frei", False, ""))
            if t == self._hover and art != "fest" and not ring:
                ring = "hell"
            if ring:
                ringe.append((r, ring, min(7.0, r.height() * 0.24)))
            text = self._kappe(p, r, min(7.0, r.height() * 0.24), art, punkt, puls)
            self._name(p, t, r, text)
        for r, ring, rund in ringe:                        # zuletzt, damit er über den Nachbarn liegt
            a = r.adjusted(-2, -2, 2, 2)
            p.setBrush(Qt.BrushStyle.NoBrush)
            if ring == "wahl":
                g = QLinearGradient(a.topLeft(), a.bottomRight())
                g.setColorAt(0, QColor("#" + A.H1))
                g.setColorAt(1, QColor("#" + A.H2))
                p.setPen(QPen(QColor(*A.RGB, 70), 6))
                p.drawRoundedRect(a, rund + 2, rund + 2)
                p.setPen(QPen(QBrush(g), 2.6))
            else:
                p.setPen(QPen(QColor(255, 255, 255, 220), 1.6))
            p.drawRoundedRect(a, rund + 2, rund + 2)
        self._legende(p)
        self._schalter(p)
        p.end()

    def _name(self, p, t: str, r: QRectF, farbe: QColor) -> None:
        s = _KURZ.get(t) or gt.taste_text(t)
        if t.startswith("KEY_NUMPAD") or t in ("KEY_ADD", "KEY_SUBTRACT", "KEY_MULTIPLY", "KEY_DIVIDE", "KEY_DECIMAL"):
            s = s.removeprefix("Num ")
        gr = min(8.0 if self.klein else 9.5, max(4.6, r.height() * .38))
        f = schrift(gr, 700)
        while QFontMetricsF(f).horizontalAdvance(s) > r.width() - 3 and gr > 4.6:
            gr -= 0.3
            f = schrift(gr, 700)
        p.setFont(f)
        p.setPen(farbe)
        p.drawText(r, MITTE, s)

    @staticmethod
    def farben(art: str) -> tuple:
        """(Fläche oben, Fläche unten, Rand, Schrift)"""
        if art == "frei":
            return QColor(236, 244, 246), QColor(188, 203, 210), QColor(255, 255, 255), QColor("#0C1418")
        if art in ("hub", "belegt"):
            return QColor(*A.RGB, 40), QColor(*A.RGB, 24), QColor(*A.RGB, 120), QColor("#" + A.H1)
        if art in ("gta", "woanders"):
            return QColor(255, 255, 255, 15), QColor(255, 255, 255, 9), QColor(0, 0, 0, 0), QColor("#7B8591")
        return QColor(0, 0, 0, 0), QColor(0, 0, 0, 0), QColor(255, 255, 255, 13), QColor("#39404A")

    def _kappe(self, p, r: QRectF, rund: float, art: str, punkt: bool, puls: float) -> QColor:
        oben, unten, rand, text = self.farben(art)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, oben)
        g.setColorAt(1, unten)
        if art == "frei":
            if puls > 0:                                   # Schein um die Kappe, die Kappe selbst wird mint
                p.setPen(QPen(QColor(*A.RGB, int(150 * puls)), 5))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r, rund, rund)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 120))               # kleiner Schatten: liegt oben auf
            p.drawRoundedRect(r.translated(0, 1.4), rund, rund)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, rund, rund)
            if puls > 0:
                p.setBrush(QColor("#" + A.H1[:6]) if puls > .99 else QColor(*A.RGB, int(200 * puls)))
                p.drawRoundedRect(r, rund, rund)
        else:
            p.setBrush(QBrush(g))
            p.setPen(QPen(rand, 1.1) if rand.alpha() else QPen(Qt.PenStyle.NoPen))
            p.drawRoundedRect(r, rund, rund)
        if punkt:
            d = max(3.6, r.height() * 0.14)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#" + A.H1) if art != "frei" else QColor("#0B8F78"))
            p.drawEllipse(QRectF(r.right() - d - 3.5, r.top() + 3.5, d, d))
        return text

    def _legende(self, p) -> None:
        f = schrift(self.gr_unten, 600)
        p.setFont(f)
        fm, d, feld = QFontMetricsF(f), self.gr_unten + 3, self.legende
        texte = [ue(t) for _a, t in self.legende_arten]
        rest = feld.width() - sum(d + 6 + fm.horizontalAdvance(t) for t in texte)
        if rest < 0:                                       # lange Wörter im kleinen Fenster: nur das Farbfeld mit kurzem Abstand
            f = schrift(self.gr_unten * .82, 600)
            p.setFont(f)
            fm = QFontMetricsF(f)
            rest = feld.width() - sum(d + 6 + fm.horizontalAdvance(t) for t in texte)
        luft = max(5.0, min(self.gr_unten * 2.4, rest / len(texte)))
        x, m = feld.x(), feld.center().y()
        for (art, _t), text in zip(self.legende_arten, texte):
            oben, _u, rand, _s = self.farben(art)
            p.setPen(QPen(rand if rand.alpha() else QColor(255, 255, 255, 40), 1.1))
            p.setBrush(oben)
            p.drawRoundedRect(QRectF(x, m - d / 2, d, d), 3.5, 3.5)
            p.setPen(QColor("#C3CAD3"))
            b = fm.horizontalAdvance(text) + 2
            p.drawText(QRectF(x + d + 6, feld.y(), b, feld.height()), LINKS, text)
            x += d + 6 + b + luft
        self.legende_ende = x

    def _schalter(self, p) -> None:
        r = self.schalter
        p.setFont(schrift(self.gr_unten, 700))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawRoundedRect(r, 6, 6)
        jetzt = gt.tastatur()
        for i, k in enumerate(("QWERTZ", "QWERTY")):
            q = QRectF(r.x() + i * r.width() / 2, r.y(), r.width() / 2, r.height())
            an = k.lower() == jetzt
            if an:
                p.setPen(QPen(QColor(*A.RGB, 150), 1))
                p.setBrush(QColor(*A.RGB, 44))
                p.drawRoundedRect(q.adjusted(2, 2, -2, -2), 5, 5)
            p.setPen(QColor("#FFFFFF" if an else "#" + F.GEDIMMT))
            p.drawText(q, MITTE, k)

    # --- Maus ---------------------------------------------------------------------------------------------------------
    def _unter(self, pos) -> str:
        return next((t for t, r in self.felder if r.contains(pos)), "")

    def klickbar(self, t: str) -> bool:
        return bool(t) and self.stand.get(t, ("",))[0] != "fest"

    def mouseMoveEvent(self, e) -> None:
        t = self._unter(e.position())
        hand = self.klickbar(t) or self.schalter.contains(e.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if hand else Qt.CursorShape.ArrowCursor)
        if t != self._hover:
            self._hover = t
            self.gezeigt.emit(t)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = ""
        self.gezeigt.emit("")
        self.update()

    def _umschalten(self, e) -> bool:
        """Klick auf QWERTZ / QWERTY?"""
        if e.button() != Qt.MouseButton.LeftButton or not self.schalter.contains(e.position()):
            return False
        w = "qwertz" if e.position().x() < self.schalter.center().x() else "qwerty"
        if w != gt.tastatur():
            gt.tastatur_setzen(w)
            self.update()
            self.umgestellt.emit()
        return True

    def mousePressEvent(self, e) -> None:
        if self._umschalten(e):
            return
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
                self.blinken()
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
