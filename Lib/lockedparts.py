"""Seite „Overlay“, solange kein Discord-Kanal eingerichtet ist (Wunsch 01.01.: „alles, was Discord benötigt, ist noch nicht
betretbar“): die Discord-Module nebeneinander, blass und mit Schloss. Nur zum Ansehen, der Knopf darunter richtet ein."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .cards import qf
from .ui import F, schrift


def schloss_malen(p: QPainter, r: QRectF, farbe: QColor) -> None:
    b = r.width()
    k = QRectF(r.x() + b * .14, r.y() + b * .44, b * .72, b * .5)
    p.setPen(QPen(farbe, max(1.3, b * .1), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    w = QPainterPath(QPointF(k.x() + b * .14, k.top()))
    w.lineTo(k.x() + b * .14, r.y() + b * .3)
    w.arcTo(QRectF(k.x() + b * .14, r.y() + b * .06, k.width() - b * .28, b * .48), 180, -180)
    w.lineTo(k.right() - b * .14, k.top())
    p.drawPath(w)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(farbe)
    p.drawRoundedRect(k, b * .1, b * .1)


class GesperrteModule(QWidget):
    def __init__(self, eltern, x, y, w, h, module, gr: float = 10):
        """module = ((Titel, was es macht, Taste), …)"""
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.module, self.gr = module, gr

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n, luecke = len(self.module), 10.0
        b = (self.width() - luecke * (n - 1)) / n
        ft, fu = schrift(self.gr, 700), schrift(self.gr - 1.5, 500)
        for i, (titel, was, taste) in enumerate(self.module):
            r = QRectF(i * (b + luecke) + .5, .5, b - 1, self.height() - 1)
            p.setPen(QPen(QColor(255, 255, 255, 26), 1, Qt.PenStyle.DashLine))
            p.setBrush(QColor(0, 0, 0, 46))
            p.drawRoundedRect(r, 10, 10)
            schloss_malen(p, QRectF(r.x() + 12, r.y() + 11, 15, 15), qf(F.LEISE))
            p.setFont(fu)
            p.setPen(qf(F.LEISE))
            tb = QFontMetricsF(fu).horizontalAdvance(taste)
            p.drawText(QRectF(r.right() - tb - 12, r.y() + 9, tb + 2, 20), int(Qt.AlignmentFlag.AlignVCenter), taste)
            p.setFont(ft)
            p.setPen(qf(F.GEDIMMT))
            platz = b - 36 - tb - 20
            p.drawText(QRectF(r.x() + 36, r.y() + 9, platz, 20), int(Qt.AlignmentFlag.AlignVCenter),
                       QFontMetricsF(ft).elidedText(titel, Qt.TextElideMode.ElideRight, platz))
            p.setFont(fu)
            p.setPen(qf(F.LEISE))
            p.drawText(QRectF(r.x() + 12, r.y() + 34, b - 24, r.height() - 38), int(Qt.TextFlag.TextWordWrap), was)
