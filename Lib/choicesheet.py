"""Wunsch 20.12.: Auswahl-Karten direkt im Hub-Fenster statt Windows-Menüs (QMenu).

Menüs sind eigene Popup-Fenster: sie können am Bildschirmrand abgeschnitten werden, flackern beim Neuaufbau und
fühlen sich fremd an. Diese Karten sind ein Teil des Hub-Fensters, im Stil der Commend-Meldung (dunkles Glas,
Verlaufsrahmen Türkis → Blau), blenden weich ein und lassen sich mit Klick daneben, ✕ oder Esc schließen.

- ListenAuswahl: schlanke Liste unter einem Feld (z. B. die gespeicherten Discord-Kanäle).
"""

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import clock
from .ui import schrift

from .ui import AKZENT_WAHL
NACHT = AKZENT_WAHL == "nacht"
if NACHT:                                                 # 1.1.15: Töne-Karte in Nachtgrün
    TUERKIS, BLAU = QColor("#15EBC6"), QColor("#14C5A0")
    ARTEN = (("neu", "NEUE NACHRICHT", "jede neue Nachricht im Kanal", QColor("#15EBC6")),
             ("erwaehnt", "ERWÄHNUNG / ANTWORT", "@dich oder eine Antwort an dich", QColor("#5EEAD4")),
             ("gesuch", "SUCHT HILFE", "LF3, need help …", QColor("#F5B642")))
else:
    TUERKIS, BLAU = QColor("#22D3EE"), QColor("#3B82F6")
    ARTEN = (("neu", "NEUE NACHRICHT", "jede neue Nachricht im Kanal", QColor("#22D3EE")),
             ("erwaehnt", "ERWÄHNUNG / ANTWORT", "@dich oder eine Antwort an dich", QColor("#60A5FA")),
             ("gesuch", "SUCHT HILFE", "LF3, need help …", QColor("#F5B642")))


def _glas(p: QPainter, r: QRectF, rund: float, rahmen: float = 1.6, schein: bool = True) -> None:
    """Dunkle Glas-Karte mit Verlaufsrahmen (wie Commend-Meldung / HubHinweis)."""
    if schein:                                            # leiser Schatten / Schein drumherum
        for i, a in ((10, 18), (6, 26), (3, 34)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, a))
            p.drawRoundedRect(r.adjusted(-i, -i + 4, i, i + 4), rund + i, rund + i)
    g = QLinearGradient(0, r.top(), 0, r.bottom())
    g.setColorAt(0, QColor(5, 30, 29, 253) if NACHT else QColor(30, 35, 46, 252))
    g.setColorAt(1, QColor(0, 4, 6, 253) if NACHT else QColor(15, 18, 25, 252))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(r, rund, rund)
    rg = QLinearGradient(r.left(), r.top(), r.right(), r.bottom())
    rg.setColorAt(0, _mit(TUERKIS, 200))
    rg.setColorAt(1, _mit(BLAU, 110))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QBrush(rg), rahmen))
    p.drawRoundedRect(r, rund, rund)


def _mit(c: QColor, a: int) -> QColor:
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c


class _Blatt(QWidget):
    """Grundlage: deckt das ganze Hub-Fenster ab, blendet weich ein/aus, Klick daneben / Esc schließt."""
    EIN, AUS = 170, 130
    ABDUNKELN = 150

    def __init__(self, eltern: QWidget):
        super().__init__(eltern)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._a, self._seit, self._zu = 0.0, 0.0, False
        self._hover = None
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)   # 1.1.3: gleichmäßige Bilder (grober Takt ruckelt)
        self._uhr.timeout.connect(self._tick)
        self.hide()

    # --- auf / zu -------------------------------------------------------------------------------------------
    def zeigen(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self._zu, self._seit = False, clock.jetzt()
        self.show()
        self.raise_()
        self.setFocus()
        self._uhr.start(16)
        self.update()

    def schliessen(self) -> None:
        if self._zu or not self.isVisible():
            return
        self._zu, self._seit = True, clock.jetzt()
        self._uhr.start(16)

    def _tick(self) -> None:
        t = clock.jetzt() - self._seit
        if self._zu:
            self._a = max(0.0, 1 - t / self.AUS)
            if self._a <= 0:
                self._uhr.stop()
                self.hide()
                self.zu()
                return
        else:
            self._a = 1 - (1 - min(1.0, t / self.EIN)) ** 3
            if t >= self.EIN:
                self._uhr.stop()
        self.update(self.neu_malen())

    def neu_malen(self):
        """Fläche, die sich beim Ein-/Ausblenden ändert (Unterklassen: kleiner = flüssiger)."""
        return self.rect()

    def zu(self) -> None:
        """Nach dem Ausblenden (für Unterklassen)."""

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.schliessen()
            return
        super().keyPressEvent(e)

    def karte(self) -> QRectF:
        raise NotImplementedError

    def treffer(self, pos: QPointF):
        return None

    def klick(self, ziel) -> None:
        pass

    def mouseMoveEvent(self, e) -> None:
        h = self.treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h is not None else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()

    def mousePressEvent(self, e) -> None:
        if self._zu:
            return
        pos = e.position()
        if not self.karte().contains(pos):
            self.schliessen()
            return
        ziel = self.treffer(pos)
        if ziel is not None:
            self.klick(ziel)
            self.update()

    def resizeEvent(self, e) -> None:
        self.update()


class ListenAuswahl(_Blatt):
    """Schlanke Liste unter einem Feld (ersetzt das Dropdown-Menü). eintraege: [(text, wert, aktiv)]."""
    ABDUNKELN = 0
    EIN, AUS = 200, 140

    def neu_malen(self):
        # 1.1.3: nur die Liste neu malen, nicht das ganze Hub-Fenster darunter – das machte das Aufklappen ruckelig
        return self.karte().adjusted(-8, -14, 8, 14).toAlignedRect()

    def mouseMoveEvent(self, e) -> None:
        h = self.treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h is not None else Qt.CursorShape.ArrowCursor)
            self.update(self.neu_malen())

    def __init__(self, eltern: QWidget, anker: QWidget, eintraege, gewaehlt, leer_text: str = "", breit: int = 0):
        """breit: für kleine Knöpfe – so breit, rechts bündig mit dem Knopf"""
        super().__init__(eltern)
        self.breit = breit
        self.anker, self.eintraege, self.gewaehlt, self.leer_text = anker, list(eintraege), gewaehlt, leer_text
        self.zu_seit = 0.0

    def zu(self) -> None:
        self.zu_seit = clock.jetzt()
        self.deleteLater()

    def _zeile(self) -> float:
        return max(30.0, self.anker.height() - 2)

    def karte(self) -> QRectF:
        tl = self.anker.mapTo(self.parentWidget(), self.anker.rect().bottomLeft())
        n = max(1, len(self.eintraege))
        h = n * self._zeile() + 12
        b = max(self.anker.width(), self.breit)
        r = QRectF(tl.x() + self.anker.width() - b, tl.y() + 4, b, h)
        if r.bottom() > self.height() - 10:                # unten kein Platz: über dem Feld öffnen
            ob = self.anker.mapTo(self.parentWidget(), self.anker.rect().topLeft())
            r.moveBottom(ob.y() - 4)
        return r

    def treffer(self, pos: QPointF):
        r = self.karte()
        if not self.eintraege or not r.contains(pos):
            return None
        i = int((pos.y() - r.top() - 6) // self._zeile())
        return i if 0 <= i < len(self.eintraege) else None

    def klick(self, ziel) -> None:
        self.schliessen()
        self.gewaehlt(self.eintraege[ziel][1])

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(min(1.0, self._a * 1.4))
        r = self.karte()
        oben = r.top() < self.anker.mapTo(self.parentWidget(), self.anker.rect().topLeft()).y()
        sicht = QRectF(r.left() - 4, r.top() - 4, r.width() + 8, (r.height() + 8) * (0.35 + 0.65 * self._a))
        if oben:                                             # über dem Feld: wächst nach oben
            sicht.moveBottom(r.bottom() + 4)
        p.setClipRect(sicht)
        p.translate(0, (4 if oben else -4) * (1 - self._a))
        _glas(p, r, 10, 1.4)
        zh = self._zeile()
        f = schrift(9.5, 600)
        fm = QFontMetricsF(f)
        p.setFont(f)
        if not self.eintraege:
            p.setPen(QColor("#7D8794"))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.leer_text)
        for i, (text, _w, aktiv) in enumerate(self.eintraege):
            zr = QRectF(r.left() + 6, r.top() + 6 + i * zh, r.width() - 12, zh)
            if aktiv or self._hover == i:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_mit(TUERKIS, 40) if aktiv else QColor(255, 255, 255, 18))
                p.drawRoundedRect(zr, 7, 7)
            if aktiv:
                p.setBrush(TUERKIS)
                p.drawEllipse(QRectF(zr.left() + 10, zr.center().y() - 3.5, 7, 7))
            p.setPen(QColor("#FFFFFF") if aktiv else QColor("#C5CCD5") if self._hover == i else QColor("#A6AEB9"))
            tb = zr.width() - 38
            p.drawText(QRectF(zr.left() + 26, zr.top(), tb, zh), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       fm.elidedText(text, Qt.TextElideMode.ElideRight, tb))
        p.end()

