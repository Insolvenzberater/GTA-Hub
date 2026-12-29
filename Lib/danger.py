"""Alles, was den Nutzer sein GTA-Konto kosten kann, sieht auch so aus: roter Knopf mit Warndreieck und das Warnfenster
vor dem Freischalten der Skripte (Wunsch 29.12.). Kein Look einer Fehlermeldung – es ist ja nichts kaputt."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QDialog

from .language import ue
from .startparts import LINKS, StartKnopf, _Flaeche
from .ui import F, Text, dunkel, schrift

HELL, ROT, TIEF = QColor(255, 122, 110), QColor(239, 68, 68), QColor(127, 16, 28)


def _ton(farbe: QColor, a: int) -> QColor:
    return QColor(farbe.red(), farbe.green(), farbe.blue(), a)


def _verlauf(r: QRectF, a: int = 255) -> QLinearGradient:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, _ton(HELL, a))
    g.setColorAt(1, _ton(ROT, a))
    return g


def dreieck(p: QPainter, r: QRectF) -> None:
    """Warndreieck mit runden Ecken, das Ausrufezeichen ist ausgespart."""
    w, h = r.width(), r.height()
    f = QPainterPath(QPointF(r.center().x(), r.top() + h * 0.10))
    f.lineTo(r.right() - w * 0.08, r.bottom() - h * 0.10)
    f.lineTo(r.left() + w * 0.08, r.bottom() - h * 0.10)
    f.closeSubpath()
    p.setPen(QPen(_verlauf(r), w * 0.14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(_verlauf(r))
    p.drawPath(f)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(28, 6, 10))
    b = w * 0.115
    p.drawRoundedRect(QRectF(r.center().x() - b / 2, r.top() + h * 0.34, b, h * 0.29), b / 2, b / 2)
    p.drawEllipse(QPointF(r.center().x(), r.top() + h * 0.755), b * 0.62, b * 0.62)


class GefahrKnopf(_Flaeche):
    """Roter Knopf mit Warndreieck, so breit wie sein Text."""

    def __init__(self, eltern, x, y, h: int, text: str, gr: float = 9):
        super().__init__(eltern, x, y, QFontMetricsF(schrift(gr, 700)).horizontalAdvance(text) + 46, h)
        self.text, self.gr = text, gr

    def paintEvent(self, e) -> None:
        p, w, h = self._maler(), float(self.width()), float(self.height())
        r = QRectF(0.75, 0.75, w - 1.5, h - 1.5)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, _ton(ROT, 150 if self._hover else 92))
        g.setColorAt(1, _ton(TIEF, 230 if self._hover else 170))
        p.setPen(QPen(_verlauf(r, 255 if self._hover else 210), 1.3))
        p.setBrush(g)
        p.drawRoundedRect(r, 8, 8)
        dreieck(p, QRectF(11, h / 2 - 8, 16, 15))
        p.setFont(schrift(self.gr, 700))
        p.setPen(QColor(255, 236, 234))
        p.drawText(QRectF(34, 0, w - 34, h), LINKS, self.text)
        p.end()


class FreischaltDialog(QDialog):
    """Warnung vor den Skripten. exec() ist nur wahr, wenn der rote Knopf geklickt wurde – Enter und Esc schalten nichts frei."""
    BREIT, RAND, STREIFEN = 580, 26, 12

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setWindowTitle(ue("Skripte freischalten"))
        x, w = self.RAND, self.BREIT - 2 * self.RAND

        def text(xx, yy, breite, inhalt, **stil) -> int:
            t = Text(self, xx, yy, breite, None, inhalt, umbruch=True, **stil)
            t.resize(t.width(), max(t.height(), t.heightForWidth(t.width())))
            return yy + t.height()
        y = self.STREIFEN + 24
        self.zeichen = QRectF(x, y, 62, 58)
        y = text(x + 82, y - 1, w - 82, ue("Bann-Gefahr"), groesse=18, gewicht=800, fg="FF8A7E") + 2
        y = text(x + 82, y, w - 82, ue("Damit kannst du dein GTA-Konto verlieren."), groesse=11, gewicht=600, fg=F.WEISS)
        y = max(y, int(self.zeichen.bottom())) + 20
        self.felder, b = [], (w - 24) / 3
        unten = y
        for i, (titel, satz) in enumerate(((ue("Zurückgesetzt"), ue("Geld, Autos und Fortschritt weg")),
                                           (ue("Gesperrt"), ue("Eine Zeit lang kein GTA Online")),
                                           (ue("Für immer gebannt"), ue("Das Konto ist verloren")))):
            fx = x + i * (b + 12)
            z = text(int(fx + 14), y + 12, int(b - 24), titel, groesse=10.5, gewicht=700, fg="FF9C92")
            unten = max(unten, text(int(fx + 14), z + 2, int(b - 24), satz, groesse=9, fg=F.TEXT) + 12)
            self.felder.append([fx, y, b])
        self.felder = [QRectF(fx, fy, fb, unten - fy) for fx, fy, fb in self.felder]
        y = unten + 18
        for satz in (ue("AFK, Cashflow, Arena-Grind und Bot spielen GTA Online, während du nicht davor sitzt. Anti-Save ist ein "
                        "Exploit. Beides verstößt gegen Rockstars Nutzungsbedingungen."),
                     ue("Der Hub kann einen Bann nicht verhindern, und niemand kann ihn rückgängig machen. Du nutzt die "
                        "Skripte auf eigenes Risiko.")):
            y = text(x, y, w, satz, groesse=10, fg=F.TEXT) + 10
        y = text(x, y, w, ue("Alles andere im Hub funktioniert auch ohne sie."), groesse=10, fg=F.LEISE) + 22
        self.frei = GefahrKnopf(self, x, y, 38, ue("Auf eigenes Risiko freischalten"), 10)
        self.frei.geklickt.connect(self.accept)
        self.nein = StartKnopf(self, 0, y, 38, 10)
        self.nein.setzen(ue("Lieber nicht"), "ok")
        self.nein.move(self.BREIT - x - self.nein.width(), y)
        self.nein.geklickt.connect(self.reject)
        self.setFixedSize(self.BREIT, y + 38 + 24)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(13, 7, 9))
        g = QRadialGradient(QPointF(self.zeichen.center()), w * 0.75)          # Glut hinter dem Warndreieck
        g.setColorAt(0, _ton(ROT, 92))
        g.setColorAt(0.45, _ton(TIEF, 62))
        g.setColorAt(1, _ton(TIEF, 0))
        p.fillRect(self.rect(), g)
        p.save()                                                                # Absperrband oben
        p.setClipRect(QRectF(0, 0, w, self.STREIFEN))
        p.fillRect(QRectF(0, 0, w, self.STREIFEN), QColor(30, 8, 11))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_ton(ROT, 230))
        for x in range(-20, w + 20, 28):
            s = QPainterPath(QPointF(x, self.STREIFEN))
            s.lineTo(x + self.STREIFEN, 0)
            s.lineTo(x + self.STREIFEN + 14, 0)
            s.lineTo(x + 14, self.STREIFEN)
            p.drawPath(s)
        p.restore()
        dreieck(p, self.zeichen)
        for r in self.felder:
            p.setPen(QPen(_verlauf(r, 130), 1))
            p.setBrush(_ton(ROT, 26))
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_ton(ROT, 150), 1.5))
        p.drawRect(QRectF(0.75, 0.75, w - 1.5, h - 1.5))
        p.end()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)
