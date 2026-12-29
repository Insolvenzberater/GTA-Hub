"""Bausteine der Seite „Skripte“ (1.4.9, Wunsch 27.12.: „es soll klar sein, was die Starter sind“): Nur der StartKnopf ist hell
gefüllt. Alles andere ist so groß wie sein Text – nichts wird in die Breite gezogen."""
import time
import weakref

from PySide6.QtCore import QCoreApplication, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .cards import paar_verlauf, qf, symbol_malen
from .ui import A, F, schrift

LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
OBEN = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
MITTE = int(Qt.AlignmentFlag.AlignCenter)
GOLD = "F2C565"


def umbrechen(fm: QFontMetricsF, text: str, breite: float, zeilen: int) -> list:
    """Text in höchstens so viele Zeilen; was nicht passt, endet mit …"""
    rest, aus = text.split(), []
    while rest and len(aus) < zeilen:
        z = rest.pop(0)
        while rest and fm.horizontalAdvance(z + " " + rest[0]) <= breite:
            z += " " + rest.pop(0)
        if rest and len(aus) == zeilen - 1:
            z, rest = fm.elidedText(z + " " + " ".join(rest), Qt.TextElideMode.ElideRight, breite), []
        aus.append(z)
    return aus


class _Flaeche(QWidget):
    """Klickbare, selbst gemalte Fläche."""
    geklickt = Signal()

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self._hover = self._druck = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:
        self._hover = self._druck = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._druck = True
            self.update()
            self.geklickt.emit()

    def mouseReleaseEvent(self, e) -> None:
        self._druck = False
        self.update()

    def _maler(self) -> QPainter:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        return p


def kreisel(p: QPainter, r: QRectF, dick: float = 2.0, w: QWidget = None) -> None:
    """Ladekreis im Farbverlauf: blasser Ring, darauf ein Bogen, der sich dreht. w = Teil, das sich mit dreht() bewegt."""
    if w is not None:
        w._dreh_feld = r.adjusted(-dick, -dick, dick, dick).toAlignedRect()      # nur das wird für jedes Bild neu gezeichnet
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 34), dick))
    p.drawEllipse(r)
    p.setPen(QPen(paar_verlauf(r), dick, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawArc(r, int(-time.monotonic() * 360 * 0.9 % 360 * 16), 100 * 16)
    p.setPen(Qt.PenStyle.NoPen)


_drehende = weakref.WeakSet()            # Teile, die sich gerade bewegen
_dreh_uhr = None


def _dreh_bild() -> None:
    for w in list(_drehende):
        try:
            if w.isVisible() and not w.window().isMinimized():
                feld = getattr(w, "_dreh_feld", None)
                w.update(feld) if feld else w.update()
        except RuntimeError:                 # das Fenster wurde neu gebaut
            _drehende.discard(w)
    if not _drehende:
        _dreh_uhr.stop()


def dreht(w: QWidget, an: bool) -> None:
    """Solange an: das Teil so oft neu zeichnen, wie der Monitor Bilder zeigt (1.5.3, vorher 30/s). Nur, wenn man es sieht.
    Eine Uhr für alle: So landet alles Bewegte im selben Bild und kostet nur einmal."""
    global _dreh_uhr
    if not an:
        _drehende.discard(w)                 # die Uhr hält beim nächsten Bild selbst an
        return
    _drehende.add(w)
    if _dreh_uhr is None:
        _dreh_uhr = QTimer(QCoreApplication.instance())
        _dreh_uhr.setTimerType(Qt.TimerType.PreciseTimer)
        _dreh_uhr.timeout.connect(_dreh_bild)
    schirm = w.screen()
    takt = int(1000 / max(60.0, min(240.0, schirm.refreshRate() if schirm else 60.0)))
    if not _dreh_uhr.isActive() or _dreh_uhr.interval() != takt:
        _dreh_uhr.start(takt)


class Fortschritt(QWidget):
    """Schmaler Balken im Farbverlauf. quelle() -> Prozent wird für jedes Bild gefragt, so füllt er sich ohne Sprünge."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.ist, self.quelle = 0.0, None

    def setzen(self, quelle=None) -> None:
        """quelle = None: steht still und ist leer"""
        self.quelle = quelle
        dreht(self, quelle is not None)
        self.update()

    def paintEvent(self, e) -> None:
        self.ist = max(0.0, min(1.0, self.quelle() / 100)) if self.quelle else 0.0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor(*A.RGB, 60), 1))
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        b = r.width() * self.ist
        if b >= r.height():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(paar_verlauf(r, quer=True))
            p.drawRoundedRect(QRectF(r.x(), r.y(), b, r.height()), r.height() / 2, r.height() / 2)
        p.end()


class StartKnopf(_Flaeche):
    """Der eine Knopf, der ein Skript startet: hell gefüllt (Mint -> Türkis), dunkle Schrift, Dreieck. Läuft es, wird er zu
    „Stoppen“ (dunkel, roter Rand). So breit wie sein Text; rechts = Kante, an der er rechtsbündig bleibt."""

    def __init__(self, eltern, x, y, h: int, gr: float = 11, breit: int = 0):
        super().__init__(eltern, x, y, 160, h)
        self.text, self.art, self.gr, self.breit = "", "start", gr, breit

    def setzen(self, text: str, art: str = "start") -> None:
        """art: "start" | "stopp" | "aus" (geht gerade nicht) | "warten" (arbeitet noch, Ladekreis) | "ok" (hell, ohne Dreieck)"""
        if (text, art) == (self.text, self.art):
            return
        self.text, self.art = text, art
        b = QFontMetricsF(schrift(self.gr, 800)).horizontalAdvance(text) + self.height() * 1.5 + (0 if art == "ok" else 14)
        self.resize(max(self.breit, int(b)), self.height())
        dreht(self, art == "warten")
        self.setCursor(Qt.CursorShape.ArrowCursor if art in ("aus", "warten") else Qt.CursorShape.PointingHandCursor)
        self.update()

    def paintEvent(self, e) -> None:
        p, w, h = self._maler(), float(self.width()), float(self.height())
        r = QRectF(1, 1, w - 2, h - 2)
        rund = min(12.0, h / 2)
        if self.art in ("start", "ok"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(paar_verlauf(r, quer=True))
            p.drawRoundedRect(r, rund, rund)
            if self._hover or self._druck:
                p.setBrush(QColor(0, 0, 0, 40) if self._druck else QColor(255, 255, 255, 46))
                p.drawRoundedRect(r, rund, rund)
            farbe = QColor("#04211D")
        elif self.art == "stopp":
            p.setPen(QPen(QColor(248, 113, 113, 235 if self._hover else 175), 1.4))
            p.setBrush(QColor(127, 29, 29, 150 if self._hover else 95))
            p.drawRoundedRect(r, rund, rund)
            farbe = QColor("#FECACA")
        else:
            p.setPen(QPen(QColor(255, 255, 255, 24), 1))
            p.setBrush(QColor(255, 255, 255, 8))
            p.drawRoundedRect(r, rund, rund)
            farbe = qf(F.TEXT if self.art == "warten" else F.AUS)
        f = schrift(self.gr, 800)
        tw = QFontMetricsF(f).horizontalAdvance(self.text)
        d = -10 if self.art == "ok" else h * 0.27
        x = (w - tw - d - 10) / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe)
        if self.art == "warten":
            kreisel(p, QRectF(x, h / 2 - d * 0.55, d * 1.1, d * 1.1), w=self)
        elif self.art == "stopp":
            p.drawRoundedRect(QRectF(x, h / 2 - d * 0.45, d * 0.9, d * 0.9), 2, 2)
        elif self.art != "ok":
            t = QPainterPath(QPointF(x, h / 2 - d * 0.56))
            t.lineTo(x + d * 0.95, h / 2)
            t.lineTo(x, h / 2 + d * 0.56)
            t.closeSubpath()
            p.setPen(QPen(farbe, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(t)
        p.setFont(f)
        p.setPen(farbe)
        p.drawText(QRectF(x + d + 10, 0, tw + 6, h), LINKS, self.text)
        p.end()


class Klein(_Flaeche):
    """Alles, was kein Starter ist: kleiner, ruhiger Knopf, so breit wie sein Text."""

    def __init__(self, eltern, x, y, h: int, text: str, symbol: str = "", gr: float = 9):
        f = QFontMetricsF(schrift(gr, 600))
        super().__init__(eltern, x, y, f.horizontalAdvance(text) + 26 + (20 if symbol else 0), h)
        self.text, self.symbol, self.gr, self.geht, self.hell = text, symbol, gr, True, False

    def beschriften(self, text: str, hell: bool = False) -> None:
        """hell: Hier wartet etwas auf einen Klick (z. B. ein Update)"""
        if (text, hell) != (self.text, self.hell):
            self.text, self.hell = text, hell
            b = QFontMetricsF(schrift(self.gr, 600)).horizontalAdvance(text) + 26 + (20 if self.symbol else 0)
            self.resize(int(b), self.height())
            self.update()

    def setzen(self, geht: bool) -> None:
        if geht != self.geht:
            self.geht = geht
            self.setCursor(Qt.CursorShape.PointingHandCursor if geht else Qt.CursorShape.ArrowCursor)
            self.update()

    def paintEvent(self, e) -> None:
        p, w, h = self._maler(), float(self.width()), float(self.height())
        hv = self._hover and self.geht
        p.setPen(QPen(QColor(255, 255, 255, 90 if hv else 46 if self.geht else 20), 1))
        p.setBrush(QColor(255, 255, 255, 22 if hv else 9 if self.geht else 4))
        r = QRectF(0.5, 0.5, w - 1, h - 1)
        if self.hell and self.geht:
            p.setPen(QPen(paar_verlauf(r, 210, 170), 1.2))
            p.setBrush(QColor(*A.RGB, 80 if hv else 52))
        p.drawRoundedRect(r, 8, 8)
        farbe, x = qf(F.AUS if not self.geht else F.WEISS if hv or self.hell else F.TEXT), 13.0
        if self.symbol:
            symbol_malen(p, QRectF(x - 2, 0, 18, h), self.symbol, 13, farbe)
            x += 20
        p.setFont(schrift(self.gr, 600))
        p.setPen(farbe)
        p.drawText(QRectF(x, 0, w - x, h), LINKS, self.text)
        p.end()


class Gruppe(QWidget):
    """Hintergrund für zusammengehörige Zeilen: ruhiges Feld mit Überschrift und feinen Linien zwischen den Zeilen."""

    def __init__(self, eltern, x, y, w, kopf: int, zeile: int, anzahl: int, titel: str = "", gr: float = 9, gefahr: bool = False):
        super().__init__(eltern)
        self.kopf, self.zeile, self.anzahl, self.titel, self.gr, self.gefahr = kopf, zeile, anzahl, titel, gr, gefahr
        self.setGeometry(int(x), int(y), int(w), kopf + zeile * anzahl)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, e) -> None:
        p, w, h = QPainter(self), float(self.width()), float(self.height())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(239, 68, 68, 120) if self.gefahr else QColor(255, 255, 255, 26), 1))
        p.setBrush(QColor(239, 68, 68, 20) if self.gefahr else QColor(255, 255, 255, 9))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)
        if self.titel:
            p.setFont(schrift(self.gr, 700))
            p.setPen(QColor(255, 156, 146) if self.gefahr else QColor(*A.RGB))
            p.drawText(QRectF(14, 4, w - 28, self.kopf - 4), LINKS, self.titel)
        p.setPen(QPen(QColor(255, 255, 255, 16), 1))
        for i in range(1, self.anzahl):
            y = self.kopf + i * self.zeile + 0.5
            p.drawLine(QPointF(14, y), QPointF(w - 14, y))
        p.end()


class Chip(_Flaeche):
    """Kleiner Schalter zum Antippen, so breit wie sein Text: links ein Kästchen mit Haken (an) oder leer (aus)."""
    umgeschaltet = Signal(bool)

    def __init__(self, eltern, x, y, h: int, text: str, an: bool = False, symbol: str = "", gr: float = 9):
        super().__init__(eltern, x, y, 10, h)
        self.text, self.an, self.symbol, self.gr, self.frage, self.fest = text, an, symbol, gr, False, False
        self._breite()
        self.geklickt.connect(self._um)

    def _breite(self) -> None:
        b = 10 + 14 + 8 + (20 if self.symbol else 0) + QFontMetricsF(schrift(self.gr, 600)).horizontalAdvance(self.text) + 14
        self.resize(int(b) + 1, self.height())

    def _um(self) -> None:
        if not self.fest and not self.frage:
            self.umgeschaltet.emit(not self.an)

    def setzen(self, an: bool, frage: bool = False, fest: bool = False) -> None:
        """frage: dafür fehlt noch etwas (ein Klick erklärt es) · fest: gerade nicht zu ändern"""
        if (bool(an), frage, fest) != (self.an, self.frage, self.fest):
            self.an, self.frage, self.fest = bool(an), frage, fest
            self.setCursor(Qt.CursorShape.ArrowCursor if fest else Qt.CursorShape.PointingHandCursor)
            self.update()

    def paintEvent(self, e) -> None:
        p, w, h = self._maler(), float(self.width()), float(self.height())
        r, an = QRectF(0.75, 0.75, w - 1.5, h - 1.5), self.an and not self.frage
        hv = self._hover and not self.fest
        p.setOpacity(0.55 if self.fest else 1.0)
        p.setPen(QPen(paar_verlauf(r, 210, 170), 1.2) if an else QPen(QColor(255, 255, 255, 80 if hv else 38), 1))
        p.setBrush(QColor(*A.RGB, 34) if an else QColor(255, 255, 255, 18 if hv else 8))
        p.drawRoundedRect(r, h / 2, h / 2)
        k = QRectF(11, h / 2 - 7, 14, 14)
        if self.frage:                                     # noch nicht eingerichtet: „?“ statt Kästchen
            p.setPen(QPen(qf(F.TUERKIS), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(k)
            p.setFont(schrift(8, 800))
            p.drawText(k, MITTE, "?")
        else:
            p.setPen(QPen(paar_verlauf(k), 1.2) if an else QPen(QColor(255, 255, 255, 120 if hv else 80), 1.2))
            p.setBrush(paar_verlauf(k) if an else QBrush(Qt.BrushStyle.NoBrush))
            p.drawRoundedRect(k, 4, 4)
            if an:
                p.setPen(QPen(QColor("#04211D"), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPolyline([QPointF(k.left() + 3.4, k.center().y() + 0.2), QPointF(k.left() + 6, k.center().y() + 2.8),
                                QPointF(k.right() - 3, k.center().y() - 3)])
        x = k.right() + 8
        if self.symbol:
            symbol_malen(p, QRectF(x - 2, 0, 18, h), self.symbol, 13, qf(F.TUERKIS if an else F.GEDIMMT))
            x += 20
        p.setFont(schrift(self.gr, 600))
        p.setPen(qf(F.WEISS if an or hv else F.TEXT))
        p.drawText(QRectF(x, 0, w - x, h), LINKS, self.text)
        p.end()


class NachtChip(Chip):
    """Lüfter bzw. Licht: gleiche Schnittstelle wie NachtWahl (bereit, an, unter, hilfe)."""

    def setzen(self, bereit: bool, an: bool = False, unter: str = "", hilfe: str = "") -> None:
        super().setzen(an, frage=not bereit)
        self.setToolTip(unter if bereit else f"{unter} – {hilfe}")


class Wahl(QWidget):
    """Eins von mehreren, zusammenhängend: jedes Feld so breit wie sein Text, das gewählte leuchtet."""
    gewaehlt = Signal(object)

    def __init__(self, eltern, x, y, h: int, felder, gr: float = 9, rand: int = 13):
        """felder = [(Kennung, Text)]"""
        super().__init__(eltern)
        self.setMouseTracking(True)
        self.gr, self.wahl, self.fest, self._hover, self.felder = gr, None, False, None, []
        fm, lx = QFontMetricsF(schrift(gr, 700)), 3.0
        for k, text in felder:
            b = max(fm.horizontalAdvance(text) + 2 * rand, h * 1.15)
            self.felder.append((k, text, lx, b))
            lx += b
        self.setGeometry(int(x), int(y), int(lx + 3) + 1, int(h))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setzen(self, k, fest: bool = False) -> None:
        if (k, fest) != (self.wahl, self.fest):
            self.wahl, self.fest = k, fest
            self.setCursor(Qt.CursorShape.ArrowCursor if fest else Qt.CursorShape.PointingHandCursor)
            self.update()

    def _bei(self, x: float):
        return next((k for k, _t, lx, b in self.felder if lx <= x < lx + b), None)

    def mitte(self, k) -> QPointF:
        return next(QPointF(lx + b / 2, self.height() / 2) for kk, _t, lx, b in self.felder if kk == k)

    def mouseMoveEvent(self, e) -> None:
        k = self._bei(e.position().x())
        if k != self._hover:
            self._hover = k
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()

    def mousePressEvent(self, e) -> None:
        k = self._bei(e.position().x())
        if e.button() == Qt.MouseButton.LeftButton and k is not None and k != self.wahl and not self.fest:
            self.gewaehlt.emit(k)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        h = float(self.height())
        p.setOpacity(0.55 if self.fest else 1.0)
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(QColor(0, 0, 0, 80))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, h - 1), 9, 9)
        p.setFont(schrift(self.gr, 700))
        for k, text, x, b in self.felder:
            r, an = QRectF(x, 3, b, h - 6), k == self.wahl
            if an:
                p.setPen(QPen(paar_verlauf(r, 210, 170), 1.2))
                p.setBrush(QColor(*A.RGB, 52))
                p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
            elif k == self._hover and not self.fest:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 16))
                p.drawRoundedRect(r, 7, 7)
            p.setPen(qf(F.WEISS if an else F.TEXT if k == self._hover else F.GEDIMMT))
            p.drawText(r, MITTE, text)
        p.end()


class WahlKarte(_Flaeche):
    """Große Auswahl „Was soll GTA machen?“: runder Punkt, Titel, Schildchen, zwei Zeilen Erklärung, ganz unten der Stand."""

    def __init__(self, eltern, x, y, w, h, titel: str, schild: str, gold: bool, unter: str, symbol: str, gr: float = 12):
        super().__init__(eltern, x, y, w, h)
        self.titel, self.schild, self.gold, self.unter, self.symbol, self.gr = titel, schild, gold, unter, symbol, gr
        self.an, self.fest, self.stand = False, False, ""

    def setzen(self, an: bool, stand: str = "", fest: bool = False) -> None:
        if (an, stand, fest) != (self.an, self.stand, self.fest):
            self.an, self.stand, self.fest = an, stand, fest
            self.setCursor(Qt.CursorShape.ArrowCursor if fest else Qt.CursorShape.PointingHandCursor)
            self.update()

    def paintEvent(self, e) -> None:
        p, w, h = self._maler(), float(self.width()), float(self.height())
        r, hv = QRectF(1, 1, w - 2, h - 2), self._hover and not self.fest
        p.setOpacity(0.45 if self.fest and not self.an else 1.0)
        p.setPen(QPen(paar_verlauf(r, 255, 220), 1.8) if self.an else QPen(QColor(255, 255, 255, 80 if hv else 34), 1))
        if self.an:
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor(*A.RGB, 52))
            g.setColorAt(1, QColor(*A.RGB, 14))
            p.setBrush(QBrush(g))
        else:
            p.setBrush(QColor(255, 255, 255, 14 if hv else 6))
        p.drawRoundedRect(r, 12, 12)
        d = min(40.0, h * 0.46)
        k = QRectF(16, (h - d) / 2, d, d)                   # Symbol links
        p.setPen(QPen(paar_verlauf(k, 150, 90), 1) if self.an else QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(paar_verlauf(k, 60, 24) if self.an else QColor(255, 255, 255, 8))
        p.drawRoundedRect(k, 10, 10)
        symbol_malen(p, k, self.symbol, d * 0.5, paar_verlauf(k) if self.an else qf(F.GEDIMMT))
        o = QRectF(w - 34, 14, 18, 18)                      # runder Auswahlpunkt rechts oben
        p.setPen(QPen(paar_verlauf(o), 1.6) if self.an else QPen(QColor(255, 255, 255, 90), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(o)
        if self.an:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(paar_verlauf(o))
            p.drawEllipse(o.center(), 4.6, 4.6)
        x, b = k.right() + 14, w - k.right() - 14 - 18
        f1, f2, f3 = schrift(self.gr, 800), schrift(8.5 if h < 90 else 9, 500), schrift(8, 700)
        m1, m2, m3 = QFontMetricsF(f1), QFontMetricsF(f2), QFontMetricsF(f3)
        platz = 2 if h >= m1.height() + 2 * m2.height() + 12 else 1
        breit = m1.horizontalAdvance(self.titel) + 10 + m3.horizontalAdvance(self.schild) + 16 < b - 22
        if self.schild and not breit:                       # schmale Karte: Das Schildchen wird zur letzten Zeile
            platz = 1
        zeilen = umbrechen(m2, self.unter, b, platz)
        stand = self.schild + ("  ·  " + self.stand if self.stand else "") if self.schild and not breit else self.stand if h >= m1.height() + (len(zeilen) + 1) * m2.height() + 16 else ""
        y = (h - m1.height() - len(zeilen) * m2.height() - (m2.height() + 3 if stand else 0)) / 2
        p.setFont(f1)
        p.setPen(qf(F.WEISS if self.an or hv else F.TEXT))
        p.drawText(QRectF(x, y, b, m1.height()), LINKS, self.titel)
        if self.schild and breit:
            sx, sb = x + m1.horizontalAdvance(self.titel) + 10, m3.horizontalAdvance(self.schild) + 16
            s = QRectF(sx, y + (m1.height() - 17) / 2 + 0.5, sb, 17)
            c = qf(GOLD if self.gold else F.TUERKIS)
            p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 150), 1))
            p.setBrush(QColor(c.red(), c.green(), c.blue(), 26))
            p.drawRoundedRect(s, 8.5, 8.5)
            p.setFont(f3)
            p.setPen(c)
            p.drawText(s, MITTE, self.schild)
        y += m1.height()
        p.setFont(f2)
        p.setPen(qf(F.TEXT if self.an else F.GEDIMMT))
        for z in zeilen:
            p.drawText(QRectF(x, y, b, m2.height()), LINKS, z)
            y += m2.height()
        if stand:
            p.setPen(qf(GOLD if self.gold else F.TUERKIS))
            p.drawText(QRectF(x, y + 3, b, m2.height()), LINKS, m2.elidedText(stand, Qt.TextElideMode.ElideRight, b))
        p.end()


class Ablauf(QWidget):
    """„So läuft es ab“: nummerierte Schritte nebeneinander. Läuft das Skript, leuchtet der Schritt, in dem es gerade ist."""

    def __init__(self, eltern, x, y, w, h, gr: float = 9.5):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.schritte, self.jetzt, self.gr, self.arbeitet = (), 0, gr, False

    def setzen(self, schritte, jetzt: int = 0, arbeitet: bool = False) -> None:
        """schritte = ((Titel, Erklärung), …), jetzt = 1… (0 = läuft nicht), arbeitet = der Hub macht gerade etwas (Ladekreis)"""
        if (tuple(schritte), jetzt, arbeitet) != (self.schritte, self.jetzt, self.arbeitet):
            self.schritte, self.jetzt, self.arbeitet = tuple(schritte), jetzt, arbeitet
            dreht(self, arbeitet)
            self.update()

    def paintEvent(self, e) -> None:
        if not self.schritte:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n, w, h = len(self.schritte), float(self.width()), float(self.height())
        sb, d = w / n, 22.0
        f1, f2 = schrift(self.gr, 700), schrift(self.gr - 1.2, 500)
        m1, m2 = QFontMetricsF(f1), QFontMetricsF(f2)
        for i, (titel, unter) in enumerate(self.schritte):
            x, nr = i * sb, i + 1
            an, war = nr == self.jetzt, nr < self.jetzt
            k = QRectF(x + 1, 1, d, d)
            if i < n - 1:                                   # Linie zum nächsten Schritt
                p.setPen(QPen(paar_verlauf(QRectF(x, 0, sb, 4), 200, 200) if war else QBrush(QColor(255, 255, 255, 34)), 1.4))
                p.drawLine(QPointF(k.right() + 7, k.center().y()), QPointF(x + sb - 7, k.center().y()))
            if an and self.arbeitet:
                kreisel(p, k.adjusted(1, 1, -1, -1), 2.4, self)
            p.setPen(Qt.PenStyle.NoPen if an and self.arbeitet else QPen(paar_verlauf(k), 1.5) if an or war else QPen(QColor(*A.RGB, 130), 1.2))
            p.setBrush(QColor(*A.RGB, 0) if an and self.arbeitet else paar_verlauf(k) if an else QColor(*A.RGB, 40 if war else 14))
            p.drawEllipse(k)
            if war:
                p.setPen(QPen(paar_verlauf(k), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                c = k.center()
                p.drawPolyline([QPointF(c.x() - 4.2, c.y() + 0.3), QPointF(c.x() - 1.2, c.y() + 3.4), QPointF(c.x() + 4.4, c.y() - 3.4)])
            else:
                p.setFont(schrift(9, 800))
                p.setPen(QColor("#04211D") if an and not self.arbeitet else qf(F.TUERKIS))
                p.drawText(k, MITTE, str(nr))
            b, y = sb - 16, k.bottom() + 5
            p.setFont(f1)
            p.setPen(qf(F.WEISS if an or not self.jetzt else F.GEDIMMT))
            p.drawText(QRectF(x + 1, y, b, m1.height()), LINKS, m1.elidedText(titel, Qt.TextElideMode.ElideRight, b))
            y += m1.height()
            p.setFont(f2)
            p.setPen(qf(F.TEXT if an else F.GEDIMMT))
            for z in umbrechen(m2, unter, b, max(1, int((h - y + 2) // m2.height()))):
                p.drawText(QRectF(x + 1, y, b, m2.height()), LINKS, z)
                y += m2.height()
        p.end()
