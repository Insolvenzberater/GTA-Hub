"""1.1.0 (Wunsch 20.12.): gemeinsame Bausteine der Hub-Oberfläche – alles im Stil der Karte „Töne & Bilder“:
dunkles Glas, feine Ränder, Verlaufsrahmen Türkis → Blau bei Hover/Aktiv, weiche Animationen.

- Knopf:     abgerundeter Knopf (ersetzt die eckigen Text-Flächen), mit Hover
- Karte:     Glas-Fläche für einen Bereich (Titel + Symbol), optional klickbar mit ›
- Kachel:    klickbare Karte mit Vorschau-Werten (öffnet einen Bereich)
- Schalter:  An/Aus-Schalter
- Taste:     Tastenkappe (Hotkeys)
- Navigation: Seitenleiste mit Symbol, aktivem Eintrag und leisen Aktivitätspunkten
"""
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .ui import F, Text, schrift

TUERKIS, BLAU = QColor("#22D3EE"), QColor("#3B82F6")


def qf(hexfarbe, alpha: int = 255) -> QColor:
    c = QColor(hexfarbe if isinstance(hexfarbe, QColor) else "#" + str(hexfarbe).lstrip("#"))
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def heller(c: QColor, f: float) -> QColor:
    """f > 0 heller, f < 0 dunkler (Anteil 0..1)."""
    if f >= 0:
        return QColor(int(c.red() + (255 - c.red()) * f), int(c.green() + (255 - c.green()) * f),
                      int(c.blue() + (255 - c.blue()) * f), c.alpha())
    f = -f
    return QColor(int(c.red() * (1 - f)), int(c.green() * (1 - f)), int(c.blue() * (1 - f)), c.alpha())


def verlauf_rahmen(r: QRectF, a1: int = 220, a2: int = 160) -> QBrush:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, qf(TUERKIS, a1))
    g.setColorAt(1, qf(BLAU, a2))
    return QBrush(g)


def glas(p: QPainter, r: QRectF, rund: float, hover: bool = False, aktiv: bool = False, akzent=None) -> None:
    """Glas-Fläche: leichter Verlauf, feiner Rand; aktiv/hover = Verlaufsrahmen."""
    g = QLinearGradient(0, r.top(), 0, r.bottom())
    g.setColorAt(0, QColor(33, 37, 46) if hover else QColor(29, 32, 40))
    g.setColorAt(1, QColor(23, 25, 31) if hover else QColor(21, 23, 28))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(r, rund, rund)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if aktiv:
        if akzent is not None:
            p.setPen(QPen(qf(akzent, 200), 1.4))
        else:
            p.setPen(QPen(verlauf_rahmen(r), 1.4))
    elif hover:
        p.setPen(QPen(verlauf_rahmen(r, 150, 100), 1.2))
    else:
        p.setPen(QPen(QColor(255, 255, 255, 16), 1))
    p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rund, rund)


def pfeil_rechts(p: QPainter, c: QPointF, gr: float, farbe: QColor, breite: float = 1.6) -> None:
    p.setPen(QPen(farbe, breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPolyline([QPointF(c.x() - gr * 0.35, c.y() - gr * 0.7), QPointF(c.x() + gr * 0.35, c.y()),
                    QPointF(c.x() - gr * 0.35, c.y() + gr * 0.7)])


class Knopf(Text):
    """Abgerundeter Knopf: Fläche in bg mit leichtem Verlauf, Hover hellt auf, gedrückt dunkelt ab.
    Gleiche Schnittstelle wie Text (setzen, farbe, geklickt) – so kann jede Seite ihn ohne Umbau nutzen."""

    def __init__(self, *a, rund: float = 9, **k):
        self._bg, self._hover, self._druck, self._rund = None, False, False, rund
        super().__init__(*a, **k)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def farbe(self, fg, bg=None) -> None:
        key = (fg, bg)
        if key == self._farbe:
            return
        self._farbe = key
        self._bg = bg
        self.setStyleSheet(f"color: #{fg}; background: transparent;")
        self.update()

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:
        self._hover = self._druck = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e) -> None:
        self._druck = True
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        self._druck = False
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, e) -> None:
        if self._bg:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            rund = min(self._rund, r.height() / 2)
            c = qf(self._bg)
            aus = self._farbe and self._farbe[0] in (F.AUS, F.LEISE)          # ausgegraut: kein Hover
            if self._druck and not aus:
                c = heller(c, -0.12)
            elif self._hover and not aus:
                c = heller(c, 0.10)
            g = QLinearGradient(0, r.top(), 0, r.bottom())
            g.setColorAt(0, heller(c, 0.05))
            g.setColorAt(1, heller(c, -0.06))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, rund, rund)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 34 if (self._hover and not aus) else 18), 1))
            p.drawRoundedRect(r, rund, rund)
            p.end()
        super().paintEvent(e)


class Karte(QWidget):
    """Glas-Fläche für einen Bereich. titel/symbol optional (oben links), klickbar = Hover + › rechts oben."""
    geklickt = Signal()

    def __init__(self, eltern, x, y, w, h, titel: str = "", symbol: str = "", akzent=None, klickbar: bool = False,
                 rund: float = 14):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.titel, self.symbol, self.akzent, self.klickbar, self.rund = titel, symbol, akzent, klickbar, rund
        self.rechts = ""                                   # kleiner Text rechts im Kopf (z. B. „läuft“)
        self.rechts_farbe = F.GEDIMMT
        self.aktiv = False
        self._hover = False
        if klickbar:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def kopf_hoehe(self) -> int:
        return 44 if self.titel else 0

    def setzen(self, titel=None, rechts=None, rechts_farbe=None, aktiv=None) -> None:
        neu = False
        for name, wert in (("titel", titel), ("rechts", rechts), ("rechts_farbe", rechts_farbe), ("aktiv", aktiv)):
            if wert is not None and getattr(self, name) != wert:
                setattr(self, name, wert)
                neu = True
        if neu:
            self.update()

    def enterEvent(self, e) -> None:
        if self.klickbar:
            self._hover = True
            self.update()

    def leaveEvent(self, e) -> None:
        if self._hover:
            self._hover = False
            self.update()

    def mousePressEvent(self, e) -> None:
        if self.klickbar and e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()

    def malen_kopf(self, p: QPainter) -> float:
        x = 16.0
        if not self.titel:
            if self.klickbar:
                pfeil_rechts(p, QPointF(self.width() - 16, self.height() / 2), 6,
                             QColor(255, 255, 255, 200 if (self._hover or self.aktiv) else 100))
            return 0.0
        cy = 23.0
        if self.symbol:
            d = 26.0
            k = QRectF(x, cy - d / 2, d, d)
            ak = qf(self.akzent or "22D3EE")
            g = QLinearGradient(k.topLeft(), k.bottomRight())
            g.setColorAt(0, qf(ak, 70))
            g.setColorAt(1, qf(ak, 28))
            p.setPen(QPen(qf(ak, 90), 1))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(k, 8, 8)
            p.setFont(schrift(10.5))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(k, int(Qt.AlignmentFlag.AlignCenter), self.symbol)
            x += d + 10
        p.setFont(schrift(10.5, 700))
        p.setPen(QColor("#EEF2F6"))
        rb = self.width() - x - (40 if self.klickbar else 16)
        if self.rechts:
            fr = schrift(8.5, 600)
            wr = QFontMetricsF(fr).horizontalAdvance(self.rechts) + 4
            rb -= wr + 8
        p.drawText(QRectF(x, cy - 11, max(10.0, rb), 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(schrift(10.5, 700)).elidedText(self.titel, Qt.TextElideMode.ElideRight, max(10.0, rb)))
        if self.rechts:
            p.setFont(schrift(8.5, 600))
            p.setPen(qf(self.rechts_farbe))
            xr = self.width() - (40 if self.klickbar else 16) - wr
            p.drawText(QRectF(xr, cy - 11, wr, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                       self.rechts)
        if self.klickbar:
            pfeil_rechts(p, QPointF(self.width() - 22, cy), 7, QColor(255, 255, 255, 200 if self._hover else 110))
        return 44.0

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        glas(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), self.rund, self._hover, self.aktiv, None)
        self.malen_kopf(p)
        self.malen_inhalt(p)
        p.end()

    def malen_inhalt(self, p: QPainter) -> None:
        pass


class Kachel(Karte):
    """Klickbare Karte mit Vorschau: zeilen = [(Wert, Bezeichnung, Farbe)] – große Werte, darunter klein der Name."""

    def __init__(self, eltern, x, y, w, h, titel, symbol="", akzent=None, unter: str = ""):
        super().__init__(eltern, x, y, w, h, titel, symbol, akzent, klickbar=True)
        self.unter = unter
        self.zeilen = []
        self.abzeichen = ""                                # z. B. „⏸ pausiert“
        self.gedimmt = False

    def vorschau(self, zeilen, unter=None, abzeichen=None, gedimmt=None) -> None:
        neu = [(str(w), str(b), f) for w, b, f in zeilen]
        geaendert = neu != self.zeilen
        self.zeilen = neu
        for name, wert in (("unter", unter), ("abzeichen", abzeichen), ("gedimmt", gedimmt)):
            if wert is not None and getattr(self, name) != wert:
                setattr(self, name, wert)
                geaendert = True
        if geaendert:
            self.update()

    def malen_inhalt(self, p: QPainter) -> None:
        if self.gedimmt:
            p.setOpacity(0.55)
        x, y = 16.0, 52.0
        w = self.width() - 32.0
        if self.unter:
            f = schrift(9)
            p.setFont(f)
            p.setPen(QColor("#8C97A6"))
            r = QFontMetricsF(f).boundingRect(QRectF(0, 0, w, 200), int(Qt.TextFlag.TextWordWrap), self.unter)
            p.drawText(QRectF(x, y - 4, w, r.height() + 2), int(Qt.TextFlag.TextWordWrap), self.unter)
            y += r.height() + 10
        if self.zeilen:
            n = len(self.zeilen)
            spalten = min(n, 3 if w > 230 else 2)
            sb = w / spalten
            fw, fb = schrift(14, 700), schrift(8, 600)
            for i, (wert, bez, farbe) in enumerate(self.zeilen):
                sx = x + (i % spalten) * sb
                sy = y + (i // spalten) * 52
                gr = 14.0                                  # lange Werte: kleiner statt abgeschnitten
                f_ = fw
                while QFontMetricsF(f_).horizontalAdvance(wert) > sb - 10 and gr > 9:
                    gr -= 0.5
                    f_ = schrift(gr, 700)
                p.setFont(f_)
                p.setPen(qf(farbe or "EEF2F6"))
                p.drawText(QRectF(sx, sy, sb - 8, 24), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                           QFontMetricsF(f_).elidedText(wert, Qt.TextElideMode.ElideRight, sb - 8))
                p.setFont(fb)
                p.setPen(QColor("#6F7884"))
                p.drawText(QRectF(sx, sy + 24, sb - 8, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                           bez.upper())
        if self.abzeichen:
            p.setOpacity(1.0)
            f = schrift(8, 700)
            fm = QFontMetricsF(f)
            pause = self.abzeichen.startswith("⏸")
            text = self.abzeichen.lstrip("⏸").strip()
            bw = fm.horizontalAdvance(text) + 18 + (12 if pause else 0)
            r = QRectF(16, self.height() - 16 - 22, bw, 22)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(r, 11, 11)
            tx = r.left() + 9
            if pause:                                       # zwei kleine Balken statt Emoji
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#AAB2BD"))
                p.drawRoundedRect(QRectF(tx, r.center().y() - 4, 2.5, 8), 1, 1)
                p.drawRoundedRect(QRectF(tx + 5, r.center().y() - 4, 2.5, 8), 1, 1)
                tx += 13
            p.setFont(f)
            p.setPen(QColor("#AAB2BD"))
            p.drawText(QRectF(tx, r.top(), r.right() - tx, r.height()),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)


class Schalter(QWidget):
    """An/Aus-Schalter (Pille mit Knopf), Klick schaltet um und sendet umgeschaltet(bool)."""
    umgeschaltet = Signal(bool)

    def __init__(self, eltern, x, y, w=40, h=22, wert=False):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.wert = bool(wert)
        self._pos = 1.0 if self.wert else 0.0
        self._uhr = QTimer(self)
        self._uhr.timeout.connect(self._tick)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setzen(self, wert: bool) -> None:
        wert = bool(wert)
        if wert != self.wert:
            self.wert = wert
            if self.isVisible():
                self._uhr.start(16)
            else:                                          # noch nicht zu sehen: gleich am Ziel, keine Animation
                self._pos = 1.0 if wert else 0.0
                self.update()

    def _tick(self) -> None:
        ziel = 1.0 if self.wert else 0.0
        self._pos += (ziel - self._pos) * 0.35
        if abs(ziel - self._pos) < 0.02:
            self._pos = ziel
            self._uhr.stop()
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.setzen(not self.wert)
            self.umgeschaltet.emit(self.wert)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        h = r.height()
        a = self._pos
        p.setPen(QPen(QColor(255, 255, 255, int(40 * (1 - a))), 1))
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(r, h / 2, h / 2)
        if a > 0:
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, qf(TUERKIS, int(255 * a)))
            g.setColorAt(1, qf(BLAU, int(255 * a)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, h / 2, h / 2)
        kd = h - 6
        kx = r.left() + 3 + (r.width() - kd - 6) * a
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QRectF(kx, r.top() + 4, kd, kd))
        p.setBrush(QColor("#FFFFFF") if a > 0.5 else QColor("#B7BEC8"))
        p.drawEllipse(QRectF(kx, r.top() + 3, kd, kd))
        p.end()


class Taste(QWidget):
    """Tastenkappe: z. B. „F10“ oder „⇧ F12“ – leicht erhaben, mit Schatten-Kante unten."""

    def __init__(self, eltern, x, y, w, h, text: str, akzent=None):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.text, self.akzent = text, akzent
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def setzen(self, text: str) -> None:
        if text != self.text:
            self.text = text
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        unten = r.adjusted(0, 3, 0, 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(8, 10, 14))
        p.drawRoundedRect(unten, 8, 8)
        kappe = r.adjusted(0, 0, 0, -3)
        g = QLinearGradient(0, kappe.top(), 0, kappe.bottom())
        g.setColorAt(0, QColor(58, 63, 76))
        g.setColorAt(1, QColor(40, 44, 54))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(kappe, 8, 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(qf(self.akzent, 150) if self.akzent else QColor(255, 255, 255, 30), 1))
        p.drawRoundedRect(kappe.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        gr = 11.0 if len(self.text) <= 4 else 9.0
        f = schrift(gr, 700)
        fm = QFontMetricsF(f)
        while fm.horizontalAdvance(self.text) > kappe.width() - 10 and gr > 7:
            gr -= 0.5
            f = schrift(gr, 700)
            fm = QFontMetricsF(f)
        p.setFont(f)
        p.setPen(QColor("#F2F5F8"))
        p.drawText(kappe, int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()


class Navigation(QWidget):
    """Seitenleiste: eintraege = [(schlüssel, text, symbol)], None = kleiner Abstand. Aktiver Eintrag als Glas-Pille
    mit Verlaufsstrich links, rechts ein leiser Punkt, wenn dort gerade etwas läuft."""
    gewaehlt = Signal(str)

    def __init__(self, eltern, x, y, w, eintraege, zeile: int = 38):
        super().__init__(eltern)
        self.eintraege = list(eintraege)
        self.zeile = zeile
        self.aktiv = ""
        self.punkte = {}                                   # schlüssel -> Farbe (hex) oder ""
        self._hover = None
        h = sum(zeile if e else 12 for e in self.eintraege)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)

    def setzen(self, aktiv: str, punkte: dict) -> None:
        if aktiv != self.aktiv or punkte != self.punkte:
            self.aktiv, self.punkte = aktiv, dict(punkte)
            self.update()

    def _rechtecke(self):
        y = 0
        for e in self.eintraege:
            if e is None:
                y += 12
                continue
            yield e, QRectF(0, y, self.width(), self.zeile - 4)
            y += self.zeile

    def _treffer(self, pos):
        for e, r in self._rechtecke():
            if r.contains(pos):
                return e[0]
        return None

    def mouseMoveEvent(self, e) -> None:
        h = self._treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()

    def mousePressEvent(self, e) -> None:
        k = self._treffer(e.position())
        if k and e.button() == Qt.MouseButton.LeftButton:
            self.gewaehlt.emit(k)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        for (k, text, symbol), r in self._rechtecke():
            aktiv, hover = k == self.aktiv, k == self._hover
            if aktiv:
                glas(p, r.adjusted(0.5, 0.5, -0.5, -0.5), 10, False, False)
                g = QLinearGradient(0, r.top(), 0, r.bottom())
                g.setColorAt(0, TUERKIS)
                g.setColorAt(1, BLAU)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawRoundedRect(QRectF(r.left() + 1, r.top() + 9, 3, r.height() - 18), 1.5, 1.5)
            elif hover:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 10))
                p.drawRoundedRect(r, 10, 10)
            p.setFont(schrift(11))
            p.setPen(QColor("#FFFFFF") if aktiv else QColor(200, 206, 214, 170 if hover else 120))
            p.drawText(QRectF(r.left() + 12, r.top(), 24, r.height()), int(Qt.AlignmentFlag.AlignCenter), symbol)
            p.setFont(schrift(10, 700 if aktiv else 600))
            p.setPen(QColor("#F2F5F8") if aktiv else QColor("#C5CCD5") if hover else QColor("#8D96A3"))
            p.drawText(QRectF(r.left() + 44, r.top(), r.width() - 64, r.height()),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
            farbe = self.punkte.get(k)
            if farbe:
                c = qf(farbe)
                m = QPointF(r.right() - 16, r.center().y())
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qf(c, 60))
                p.drawEllipse(m, 6, 6)
                p.setBrush(c)
                p.drawEllipse(m, 3, 3)
        p.end()


class Marke(QWidget):
    """Kleines Logo oben links: abgerundetes Quadrat im Verlauf mit „G“."""

    def __init__(self, eltern, x, y, d=26):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(d), int(d))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, TUERKIS)
        g.setColorAt(1, BLAU)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 8, 8)
        p.setFont(schrift(r.height() * 0.42, 800))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), "G")
        p.end()


def beschriften(karte: QWidget, x, y, w, h, text="", **k) -> Text:
    """Text auf einer Karte (Kind der Karte, durchsichtig für die Maus – Klicks gehen an die Karte)."""
    t = Text(karte, x, y, w, h, text, **k)
    t.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return t


class TastenKachel(QWidget):
    """Ein Hotkey als Kachel: Tastenkappe oben mittig, darunter die Funktion (bis 2 Zeilen)."""

    def __init__(self, eltern, x, y, w, h, taste: str, text: str):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.taste, self.text, self.gedimmt = taste, text, False

    def dimmen(self, an: bool) -> None:
        if an != self.gedimmt:
            self.gedimmt = an
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        glas(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), 12)
        if self.gedimmt:
            p.setOpacity(0.42)
        w, h = self.width(), self.height()
        f = schrift(11 if len(self.taste) <= 4 else 9.5, 700)
        fm = QFontMetricsF(f)
        kw = max(54.0, min(w - 24.0, fm.horizontalAdvance(self.taste) + 28))
        klein = h < 110                                   # kleine Kachel: Kappe flacher, Text rückt hoch
        kh = 30.0 if klein else 36.0
        kappe = QRectF((w - kw) / 2, 10 if klein else 14, kw, kh)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 8, 12))
        p.drawRoundedRect(kappe.adjusted(0, 3, 0, 3), 8, 8)
        g = QLinearGradient(0, kappe.top(), 0, kappe.bottom())
        g.setColorAt(0, QColor(62, 68, 82))
        g.setColorAt(1, QColor(42, 46, 57))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(kappe, 8, 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1))
        p.drawRoundedRect(kappe.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        p.setFont(f)
        p.setPen(QColor("#F2F5F8"))
        p.drawText(kappe, int(Qt.AlignmentFlag.AlignCenter), self.taste)
        ft = schrift(8.5 if klein else 9.5, 600)
        p.setFont(ft)
        p.setPen(QColor("#C3CAD3"))
        p.drawText(QRectF(8, kappe.bottom() + (8 if klein else 12), w - 16, h - kappe.bottom() - 10),
                   int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop) | int(Qt.TextFlag.TextWordWrap), self.text)
        p.end()
