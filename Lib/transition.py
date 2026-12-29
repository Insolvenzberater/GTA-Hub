"""Weicher Übergang beim Maximieren und Verkleinern (Wunsch 29.12.: „die Inhalte des Hubs springen“).
Der Hub baut sein Fenster in der neuen Größe neu auf. Hier gleitet jedes Teil (Knopf, Kachel, Liste …) vom alten an seinen neuen
Platz: aufnehmen(altes Fenster), neues Fenster bauen, Uebergang(neu, …) legt sich darüber und verschwindet am Ende."""
import time

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap, QRegion
from PySide6.QtWidgets import QWidget

from .ui import F

DAUER = 0.26
RAND = 18                       # so breit sind Rahmen und runde Ecken höchstens


def _bild(w: QWidget, teil: QRect) -> QPixmap:
    """Wie w.grab(), aber ohne den Fenstergrund hinter durchsichtigen Teilen"""
    dpr = w.devicePixelRatioF()
    b = QPixmap(round(teil.width() * dpr), round(teil.height() * dpr))
    b.setDevicePixelRatio(dpr)
    b.fill(Qt.GlobalColor.transparent)
    w.render(b, QPoint(0, 0), QRegion(teil), QWidget.RenderFlag.DrawChildren)
    return b


def _malen(p: QPainter, r: QRectF, bild: QPixmap, gestreckt: bool) -> None:
    """bild in r: gestreckt oder so, dass Schrift ihre Größe behält (nur vor dem rechten und unteren Rand wird ergänzt bzw. gekürzt)."""
    d = bild.devicePixelRatio()
    b, h = bild.width() / d, bild.height() / d
    if gestreckt or min(b, h) < 4:                         # feine Linien haben keinen Rand
        p.drawPixmap(r, bild, QRectF(bild.rect()))
        return

    def teile(ist: float, soll: float) -> list:            # (Quelle ab, breit, Ziel ab, breit)
        rand = min(RAND, ist / 2, soll / 2)
        links = min(ist, soll) - rand
        aus = [(0, links, 0, links), (ist - rand, rand, soll - rand, rand)]
        if soll - ist > 0.01:
            aus.append((links - 1, 1, links, soll - ist))
        return aus
    for x, xb, zx, zb in teile(b, r.width()):
        for y, yh, zy, zh in teile(h, r.height()):
            p.drawPixmap(QRectF(r.x() + zx, r.y() + zy, zb, zh), bild, QRectF(x * d, y * d, xb * d, yh * d))


def aufnehmen(fenster, behaelter: type, ohne: tuple = ()) -> dict:
    """{(Art, laufende Nummer): (Platz, Bild, wächst als Ganzes?)} aller sichtbaren Teile, hinten zuerst. behaelter = Klasse, deren Kinder einzeln zählen"""
    aus, nummer = {}, {}

    def sammeln(eltern, wo: QPoint, pfad: tuple):
        for w in eltern.children():
            if not isinstance(w, QWidget) or w.isHidden() or w.isWindow() or isinstance(w, (Uebergang, *ohne)) or w.width() < 1 or w.height() < 1:
                continue
            art = pfad + (type(w).__name__,)
            nr = nummer[art] = nummer.get(art, -1) + 1
            if isinstance(w, behaelter):
                sammeln(w, wo + w.pos(), art + (nr,))
            else:
                teil = w.gleitteil() if hasattr(w, "gleitteil") else w.rect()
                aus[art + (nr,)] = QRectF(teil.translated(wo + w.pos())), _bild(w, teil), getattr(w, "WAECHST", False)
    sammeln(fenster, QPoint(0, 0), ())
    return aus


class Uebergang(QWidget):
    def __init__(self, fenster, alt: dict, neu: dict, versatz: QPoint):
        """versatz = wo das alte Fenster lag, gemessen vom neuen aus"""
        super().__init__(fenster)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(fenster.rect())
        weg = QPointF(versatz)
        self.teile = [(alt[k][0].translated(weg) if k in alt else None, r, alt[k][1] if k in alt else None, b, ganz) for k, (r, b, ganz) in neu.items()]
        self.teile += [(r.translated(weg), None, b, None, False) for k, (r, b, _) in alt.items() if k not in neu]
        self.v, self.seit = 0.0, None
        self.uhr = QTimer(self)
        self.uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self.uhr.timeout.connect(self._weiter)
        self.raise_()
        self.show()

    def los(self) -> None:
        self.uhr.start(7)

    def _weiter(self) -> None:
        jetzt = time.perf_counter()
        self.seit = self.seit or jetzt                     # zählt ab dem ersten Bild, nicht ab dem Bauen
        t = min(1.0, (jetzt - self.seit) / DAUER)
        self.v = 1 - (1 - t) ** 3
        if t >= 1.0:
            self.uhr.stop()
            self.hide()
            self.deleteLater()
        else:
            self.update()

    def paintEvent(self, e) -> None:
        p, v = QPainter(self), self.v
        p.fillRect(self.rect(), QColor("#" + F.BG))
        for von, nach, alt, neu, ganz in self.teile:
            if von is None or nach is None:                # gibt es nur in einer der beiden Größen: ein- bzw. ausblenden
                r, bild, deckt = (nach, neu, v) if von is None else (von, alt, 1 - v)
                p.setOpacity(deckt)
                p.drawPixmap(r, bild, QRectF(bild.rect()))
                continue
            r = QRectF(*(a + (b - a) * v for a, b in zip(von.getRect(), nach.getRect())))
            if von.size() == nach.size():                  # nur verschoben: das neue Bild genügt
                p.setOpacity(1.0)
                p.drawPixmap(r.topLeft(), neu)
                continue
            p.setOpacity(1.0 - v ** 3)                     # erst zum Schluss weg, sonst wird es in der Mitte blass
            _malen(p, r, alt, ganz)
            p.setOpacity(v)
            _malen(p, r, neu, ganz)
        p.end()
