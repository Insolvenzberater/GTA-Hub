"""Liste der Job-Warp-Bots auf der Seite „Skripte“: Reihenfolge von oben nach unten, dann rechts weiter. Der Pfeil setzt einen
Bot einen Platz nach vorne, der Stift ändert den Namen (nur hier in der Liste), das Kreuz nimmt ihn heraus."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QWidget

from .cards import paar_verlauf, qf
from .language import ue
from .ui import F, schrift


class WarpListe(QWidget):
    hoch = Signal(str)
    weg = Signal(str)
    benannt = Signal(str, str)                           # (Nummer, neuer Name)
    REIHEN = 4                                           # je Spalte; zwei Spalten fassen die ganze Liste

    def __init__(self, eltern, x, y, w, h, gr: float = 9.5):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.bots, self.gr, self.jetzt, self._unter = [], gr, -1, None
        self._stift, self._wen = QLineEdit(self), ""
        self._stift.setMaxLength(30)
        self._stift.setFont(schrift(gr, 600))
        self._stift.setStyleSheet(f"QLineEdit {{ background: rgba(255,255,255,18); color: {F.WEISS}; border: 1px solid rgba(255,255,255,70);"
                                  " border-radius: 6px; padding: 0 6px; }")
        self._stift.editingFinished.connect(self._fertig)
        self._stift.hide()

    def setzen(self, bots: list, jetzt: int = -1) -> None:
        """jetzt = Platz, den der Hub gerade versucht (-1 = läuft nicht)"""
        if (bots, jetzt) != (self.bots, self.jetzt):
            self.bots, self.jetzt, self._unter = bots, jetzt, None
            self.update()

    def feld(self, i: int) -> QRectF:
        zh, sb = self.height() / self.REIHEN, (self.width() - 12) / 2 if len(self.bots) > self.REIHEN else self.width() + 1
        return QRectF(i // self.REIHEN * (sb + 12) + 1, i % self.REIHEN * zh + 2, sb - 2, zh - 4)

    def knoepfe(self, i: int) -> dict:
        r = self.feld(i)
        d = min(24.0, r.height() - 4)
        y = r.center().y() - d / 2
        k = {"weg": QRectF(r.right() - d - 4, y, d, d), "stift": QRectF(r.right() - 2 * d - 8, y, d, d)}
        if i:
            k["hoch"] = QRectF(r.right() - 3 * d - 12, y, d, d)
        return k

    def _bei(self, pos):
        return next(((i, a) for i in range(len(self.bots)) for a, r in self.knoepfe(i).items() if r.contains(pos)), None)

    def mouseMoveEvent(self, e) -> None:
        u = self._bei(e.position())
        if u != self._unter:
            self._unter = u
            self.setCursor(Qt.CursorShape.PointingHandCursor if u else Qt.CursorShape.ArrowCursor)
            self.setToolTip({"hoch": ue("Einen Platz nach vorne"), "stift": ue("Umbenennen"), "weg": ue("Aus der Liste nehmen")}[u[1]] if u else "")
            self.update()

    def leaveEvent(self, e) -> None:
        self._unter = None
        self.update()

    def mouseReleaseEvent(self, e) -> None:
        u = self._bei(e.position())
        if u and e.button() == Qt.MouseButton.LeftButton:
            if u[1] == "stift":
                self._umbenennen(u[0])
            else:
                (self.hoch if u[1] == "hoch" else self.weg).emit(self.bots[u[0]]["id"])

    def _umbenennen(self, i: int) -> None:
        r = self.feld(i)
        self._wen = self.bots[i]["id"]
        self._stift.setText(self.bots[i]["label"])
        self._stift.setGeometry(round(r.x() + 26), round(r.y() + 2), round(self._platz(i)), round(r.height() - 4))
        self._stift.show()
        self._stift.setFocus()
        self._stift.selectAll()
        self.update()

    def _fertig(self) -> None:
        """Enter oder Klick daneben"""
        wen, self._wen = self._wen, ""
        self._stift.hide()
        self.update()
        if wen:
            self.benannt.emit(wen, self._stift.text())

    def _platz(self, i: int) -> float:
        return min(q.x() for q in self.knoepfe(i).values()) - self.feld(i).x() - 36

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f, fn = schrift(self.gr, 600), schrift(self.gr - 1, 700)
        if not self.bots:
            p.setFont(schrift(self.gr, 500))
            p.setPen(qf(F.GEDIMMT))
            p.drawText(QRectF(0, 0, self.width(), self.height()), int(Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
                       ue("Noch kein Bot in der Liste. Kopiere die Adresse eines Steam-Profils und klick auf „Kopierten Link einfügen“. Mehrere auf einmal gehen auch."))
            return
        m = QFontMetricsF(f)
        for i, b in enumerate(self.bots):
            r = self.feld(i)
            an = i == self.jetzt
            p.setPen(QPen(paar_verlauf(r, 210, 170), 1.3) if an else QPen(QColor(255, 255, 255, 30), 1))
            p.setBrush(QColor(255, 255, 255, 16 if an else 8))
            p.drawRoundedRect(r, 8, 8)
            p.setFont(fn)
            p.setPen(qf(F.WEISS if an else F.LEISE))
            p.drawText(QRectF(r.x(), r.y(), 28, r.height()), int(Qt.AlignmentFlag.AlignCenter), str(i + 1))
            k = self.knoepfe(i)
            platz = self._platz(i)
            p.setFont(f)
            p.setPen(qf(F.TEXT))
            if b["id"] != self._wen:                     # sonst steht hier gerade das Textfeld
                p.drawText(QRectF(r.x() + 30, r.y(), platz, r.height()), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                           m.elidedText(b["label"], Qt.TextElideMode.ElideRight, platz))
            for a, q in k.items():
                self._knopf(p, q, a, self._unter == (i, a))

    @staticmethod
    def _knopf(p, q: QRectF, a: str, hover: bool) -> None:
        p.setBrush(Qt.BrushStyle.NoBrush)
        if hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 26))
            p.drawRoundedRect(q, 6, 6)
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(qf(F.WEISS if hover else F.GEDIMMT), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        c, d = q.center(), 4.0
        if a == "hoch":
            p.drawPolyline([QPointF(c.x() - d, c.y() + 2), QPointF(c.x(), c.y() - 2.4), QPointF(c.x() + d, c.y() + 2)])
        elif a == "stift":
            p.drawPolygon([QPointF(c.x() - 4.6, c.y() + 4.6), QPointF(c.x() - 3.6, c.y() + 1.4), QPointF(c.x() + 2.4, c.y() - 4.6),
                           QPointF(c.x() + 4.6, c.y() - 2.4), QPointF(c.x() - 1.4, c.y() + 3.6)])
        else:
            p.drawLine(QPointF(c.x() - d + .5, c.y() - d + .5), QPointF(c.x() + d - .5, c.y() + d - .5))
            p.drawLine(QPointF(c.x() + d - .5, c.y() - d + .5), QPointF(c.x() - d + .5, c.y() + d - .5))
