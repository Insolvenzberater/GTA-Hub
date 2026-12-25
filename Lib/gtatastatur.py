"""Tastatur-Bild und Wert-Regler für die Seite „GTA-Hotkeys“ (Wunsch 25.12.: einfache Auswahl, einfache Ansicht)."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from Module import gtatasten as gt
from .sprache import ue
from .ui import A, F, schrift

_R = lambda text: ["KEY_" + t if t[:4] not in ("MOUS", "IOM_") else t for t in text.split()]      # noqa: E731
# (x, y, [(taste, breite)]) in Tastenbreiten, wie auf einer normalen Tastatur
_REIHEN = [
    (0, 0, [(t, 1) for t in gt.TOT]), (14.7, 0, [(t, 8 / 7) for t in gt.MAUS]),
    (0, 1.35, [("KEY_ESCAPE", 1)]), (2, 1.35, [(t, 1) for t in _R("F1 F2 F3 F4")]), (6.5, 1.35, [(t, 1) for t in _R("F5 F6 F7 F8")]),
    (11, 1.35, [(t, 1) for t in _R("F9 F10 F11 F12")]), (15.35, 1.35, [("KEY_SNAPSHOT", 1), ("KEY_SCROLL", 1)]),
    (0, 2.5, [(t, 1) for t in _R("GRAVE 1 2 3 4 5 6 7 8 9 0 MINUS PLUS")] + [("KEY_BACK", 2)]),
    (15.35, 2.5, [(t, 1) for t in _R("INSERT HOME PAGEUP")]), (19.7, 2.5, [(t, 1) for t in _R("DIVIDE MULTIPLY SUBTRACT")]),
    (0, 3.5, [("KEY_TAB", 1.5)] + [(t, 1) for t in _R("Q W E R T Y U I O P LBRACKET RBRACKET")] + [("KEY_RETURN", 1.5)]),
    (15.35, 3.5, [(t, 1) for t in _R("DELETE END PAGEDOWN")]), (18.7, 3.5, [(t, 1) for t in _R("NUMPAD7 NUMPAD8 NUMPAD9 ADD")]),
    (0, 4.5, [("KEY_CAPITAL", 1.75)] + [(t, 1) for t in _R("A S D F G H J K L SEMICOLON APOSTROPHE BACKSLASH")]),
    (18.7, 4.5, [(t, 1) for t in _R("NUMPAD4 NUMPAD5 NUMPAD6")]),
    (0, 5.5, [("KEY_LSHIFT", 1.25)] + [(t, 1) for t in _R("OEM_102 Z X C V B N M COMMA PERIOD SLASH")] + [("KEY_RSHIFT", 2.75)]),
    (16.35, 5.5, [("KEY_UP", 1)]), (18.7, 5.5, [(t, 1) for t in _R("NUMPAD1 NUMPAD2 NUMPAD3 NUMPADENTER")]),
    (0, 6.5, [("KEY_LCONTROL", 1.5), ("KEY_LWIN", 1.25), ("KEY_LMENU", 1.25), ("KEY_SPACE", 6.25), ("KEY_RMENU", 1.25),
              ("KEY_RWIN", 1), ("KEY_APPS", 1), ("KEY_RCONTROL", 1.5)]),
    (15.35, 6.5, [(t, 1) for t in _R("LEFT DOWN RIGHT")]), (18.7, 6.5, [("KEY_NUMPAD0", 2), ("KEY_DECIMAL", 1)])]
BREIT, HOCH = 22.7, 7.5
_KURZ = {"MOUSE_LEFT": "M1", "MOUSE_RIGHT": "M2", "MOUSE_MIDDLE": "M3", "MOUSE_EXTRABTN1": "M4", "MOUSE_EXTRABTN2": "M5",
         "IOM_WHEEL_UP": "M ↑", "IOM_WHEEL_DOWN": "M ↓"}


class Tastatur(QWidget):
    """Klick auf eine Taste -> geklickt(taste). aufnehmen(): die nächste echte Taste zählt genauso (Esc bricht ab)."""
    geklickt = Signal(str)
    gezeigt = Signal(str)                                  # Maus liegt auf dieser Taste ("" = auf keiner)
    aufnahme = Signal(bool)
    nimmt_auf = False                                      # Qt ruft event() schon beim Aufbau

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.stand, self._hover = {}, ""
        ex, ey = (w - 2) / BREIT, (h - 2) / HOCH
        lu = max(2.0, ex * 0.07)
        self.felder = []
        for rx, ry, tasten in _REIHEN:
            for t, b in tasten:
                self.felder.append((t, QRectF(1 + rx * ex, 1 + ry * ey, b * ex - lu, ey - lu)))
                rx += b

    def setzen(self, stand: dict) -> None:
        """{taste: "wahl" | "belegt" | "hub" | "fest"} – alles andere ist frei"""
        if stand != self.stand:
            self.stand = dict(stand)
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        klein = self.felder[0][1].width() < 30
        for t, r in self.felder:
            st, hv = self.stand.get(t, "frei"), t == self._hover
            rund = min(7.0, r.height() * 0.24)
            stift, text = QPen(QColor(255, 255, 255, 26), 1), QColor("#7D8794")
            if st == "wahl":
                g = QLinearGradient(r.topLeft(), r.bottomRight())
                g.setColorAt(0, QColor("#" + A.H1))
                g.setColorAt(1, QColor("#" + A.H2))
                p.setBrush(QBrush(g))
                stift, text = QPen(Qt.PenStyle.NoPen), QColor("#06120E")
            elif st == "frei":
                p.setBrush(QColor(*A.RGB, 66 if hv else 30))
                stift, text = QPen(QColor(*A.RGB, 210 if hv else 105), 1), QColor("#F2F5F8")
                if t in gt.TOT:
                    stift.setStyle(Qt.PenStyle.DashLine)
            elif st == "hub":
                p.setBrush(QColor(139, 92, 246, 46))
                stift, text = QPen(QColor(139, 92, 246, 130), 1), QColor("#C9B8FF")
            elif st == "belegt":
                p.setBrush(QColor(255, 255, 255, 30 if hv else 13))
                stift.setColor(QColor(255, 255, 255, 110 if hv else 30))
                text = QColor("#A9B2BE")
            else:
                p.setBrush(QColor(0, 0, 0, 70))
                text = QColor("#4A525D")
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
        self._legende(p, 6.5 if klein else 8.5)
        p.end()

    def _legende(self, p, gr: float) -> None:
        """Rechts neben der F-Reihe: was die Farben heißen."""
        links, r = next(r for t, r in self.felder if t == "KEY_DIVIDE").left(), next(r for t, r in self.felder if t == "KEY_F12")
        p.setFont(schrift(gr, 600))
        x, fm = links - r.width() * 1.04, QFontMetricsF(schrift(gr, 600))
        for farbe, rand, text in ((QColor(*A.RGB, 60), QColor(*A.RGB, 190), ue("frei")), (QColor(255, 255, 255, 20), QColor(255, 255, 255, 60), ue("belegt")),
                                  (QColor(139, 92, 246, 70), QColor(139, 92, 246, 190), "Hub")):
            d = gr + 1
            p.setPen(QPen(rand, 1))
            p.setBrush(farbe)
            p.drawRoundedRect(QRectF(x, r.center().y() - d / 2, d, d), 2.5, 2.5)
            p.setPen(QColor("#9AA4B1"))
            b = fm.horizontalAdvance(text) + 2
            p.drawText(QRectF(x + d + 4, r.top(), b, r.height()), int(Qt.AlignmentFlag.AlignVCenter), text)
            x += d + b + gr * 1.35

    def _unter(self, pos) -> str:
        return next((t for t, r in self.felder if r.contains(pos)), "")

    def mouseMoveEvent(self, e) -> None:
        t = self._unter(e.position())
        if t != self._hover:
            self._hover = t
            self.setCursor(Qt.CursorShape.PointingHandCursor if t and self.stand.get(t, "frei") in ("frei", "belegt")
                           else Qt.CursorShape.ArrowCursor)
            self.gezeigt.emit(t)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = ""
        self.gezeigt.emit("")
        self.update()

    def mousePressEvent(self, e) -> None:
        t = self._unter(e.position())
        if t and e.button() == Qt.MouseButton.LeftButton:
            self.aufnehmen(False)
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
            self.geklickt.emit(t)

    def focusOutEvent(self, e) -> None:
        self.aufnehmen(False)
        super().focusOutEvent(e)


class WertWahl(QWidget):
    """Ein Wert: mit Namen als Felder nebeneinander, sonst als Regler mit − und +. Meldet erst beim Loslassen."""
    neu = Signal(int)

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.von, self.bis, self.namen, self.wert = 0, 1, None, 0
        self._zieht, self._hover = False, None

    def setzen(self, von: int, bis: int, namen, wert: int) -> None:
        if self._zieht:
            return
        if (von, bis, namen, wert) != (self.von, self.bis, self.namen, self.wert):
            self.von, self.bis, self.namen, self.wert = von, bis, namen, wert
            self.update()

    def _felder(self) -> list:
        w, h = float(self.width()), float(self.height())
        if self.namen:
            n = len(self.namen)
            b = min(200.0, (w - (n - 1) * 6) / n)
            return [(self.von + i, QRectF(i * (b + 6) + 1, 1, b - 2, h - 2)) for i in range(n)]
        return [("-", QRectF(1, 1, h - 2, h - 2)), ("+", QRectF(w - h - 53, 1, h - 2, h - 2))]

    def _spur(self) -> QRectF:
        h = float(self.height())
        return QRectF(h + 18, h / 2 - 3, self.width() - 2 * h - 90, 6)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        mitte = int(Qt.AlignmentFlag.AlignCenter)
        g = QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QColor("#" + A.H1))
        g.setColorAt(1, QColor("#" + A.H2))
        for k, r in self._felder():
            an = self.namen and k == self.wert
            p.setPen(QPen(QBrush(g), 1.3) if an else QPen(QColor(255, 255, 255, 90 if self._hover == k else 36), 1))
            p.setBrush(QColor("#" + F.ORANGE_BG) if an else QColor(255, 255, 255, 24 if self._hover == k else 12))
            p.drawRoundedRect(r, 8, 8)                     # gewählt wie überall im Hub: dunkel mit Verlaufsrand
            p.setPen(QColor("#" + F.ORANGE_HELL) if an else QColor("#DDE3EA"))
            s = self.namen[k - self.von] if self.namen else "−" if k == "-" else "+"
            gr = 10.0 if self.namen else 13.0
            while QFontMetricsF(schrift(gr, 700)).horizontalAdvance(s) > r.width() - 8 and gr > 7:
                gr -= 0.5
            p.setFont(schrift(gr, 700))
            p.drawText(r, mitte, s)
        if not self.namen:
            sp = self._spur()
            a = (self.wert - self.von) / max(1, self.bis - self.von)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 30))
            p.drawRoundedRect(sp, 3, 3)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(sp.left(), sp.top(), max(6.0, sp.width() * a), 6), 3, 3)
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(sp.left() + sp.width() * a, sp.center().y()), 8, 8)
            p.setFont(schrift(12, 700))
            p.setPen(QColor("#" + F.WEISS))
            p.drawText(QRectF(self.width() - 50, 0, 50, self.height()), mitte, str(self.wert))
        p.end()

    def _unter(self, pos):
        return next((k for k, r in self._felder() if r.contains(pos)), None)

    def _ziehen(self, x: float) -> None:
        sp = self._spur()
        a = min(1.0, max(0.0, (x - sp.left()) / max(1.0, sp.width())))
        self.wert = round(self.von + a * (self.bis - self.von))
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        k = self._unter(e.position())
        if self.namen:
            v = k
        elif k is None:
            if self._spur().adjusted(-10, -14, 10, 14).contains(e.position()):
                self._zieht = True
                self._ziehen(e.position().x())
            return
        else:
            v = min(self.bis, max(self.von, self.wert + (1 if k == "+" else -1)))
        if v is not None and v != self.wert:
            self.wert = v
            self.update()
            self.neu.emit(v)

    def mouseMoveEvent(self, e) -> None:
        if self._zieht:
            self._ziehen(e.position().x())
            return
        k = self._unter(e.position())
        if k != self._hover:
            self._hover = k
            self.setCursor(Qt.CursorShape.PointingHandCursor if k is not None else Qt.CursorShape.ArrowCursor)
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        if self._zieht:
            self._zieht = False
            self.neu.emit(self.wert)

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()
