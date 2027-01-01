"""Alles, was den Nutzer sein GTA-Konto kosten kann, sieht auch so aus: roter Knopf mit Warndreieck und das Warnfenster
vor dem Aktivieren der Skripte (Wunsch 29.12.). Kein Look einer Fehlermeldung – es ist ja nichts kaputt."""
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


class SkripteDialog(QDialog):
    """Vor dem Aktivieren der Skripte: erst, was sie tun, dann, was dem Konto passieren kann. exec() ist nur wahr, wenn der
    rote Knopf geklickt wurde – Enter und Esc aktivieren nichts."""
    BREIT, RAND, STREIFEN = 580, 26, 12

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setWindowTitle(ue("Skripte aktivieren"))
        x, w, innen = self.RAND, self.BREIT - 2 * self.RAND, 18

        def text(xx, yy, breite, inhalt, **stil) -> int:
            t = Text(self, xx, yy, breite, None, inhalt, umbruch=True, **stil)
            t.resize(t.width(), max(t.height(), t.heightForWidth(t.width())))
            return yy + t.height()
        y = text(x, self.STREIFEN + 20, w, ue("Skripte aktivieren"), groesse=17, gewicht=800, fg=F.WEISS) + 4
        y = text(x, y, w, ue("Skripte spielen GTA Online automatisch für dich weiter, auch wenn du nicht am PC sitzt. "
                             "Danach findest du sie links im Menü unter „Skripte“."), groesse=10, fg=F.TEXT) + 16

        oben, y = y, y + 14                                                     # Was sie tun
        for name, satz in (("AFK", ue("Hält dich online, damit GTA dich nicht rauswirft")),
                           ("Cashflow", ue("Sammelt regelmäßig das Geld aus deinen Unternehmen ein")),
                           (ue("Arena-Grind"), ue("Spielt mit 2 oder 3 Accounts Arena-Runden für Arena-Punkte")),
                           ("Bot", ue("Lässt einen Zweit-Account auf einem anderen PC mitspielen")),
                           ("Anti-Save", ue("Verhindert das Speichern, um ein Heist-Finale zu wiederholen")),
                           (ue("Job-Warp"), ue("Setzt dich über einen Spielfehler direkt an einem Job ab"))):
            Text(self, x + innen, y, 104, 20, name, groesse=10, gewicht=700, fg=F.WEISS, mitte=True)
            y = max(y + 20, text(x + innen + 108, y + 1, w - 2 * innen - 108, satz, groesse=9.5, fg=F.TEXT)) + 7
        self.tun = QRectF(x, oben, w, y + 7 - oben)

        oben, y = y + 7 + 12, y + 7 + 12 + 16                                   # Was passieren kann
        self.zeichen = QRectF(x + innen, y + 2, 42, 39)
        tx, tb = x + innen + 60, w - 2 * innen - 60
        y = text(tx, y - 2, tb, ue("Dein Konto kann dafür gebannt werden"), groesse=12, gewicht=800, fg="FF9C92") + 4
        y = text(tx, y, tb, ue("Automatisches Spielen und Exploits wie Anti-Save verstoßen gegen Rockstars Nutzungsbedingungen. "
                               "Rockstar kann deinen Fortschritt zurücksetzen, dein Konto zeitweise sperren oder für immer bannen."),
                 groesse=9.5, fg=F.TEXT) + 6
        y = text(tx, y, tb, ue("Der Hub kann das weder verhindern noch rückgängig machen."), groesse=9.5, gewicht=700, fg=F.WEISS) + 16
        self.gefahr = QRectF(x, oben, w, y - oben)

        y += 18
        self.frei = GefahrKnopf(self, x, y, 38, ue("Auf eigenes Risiko aktivieren"), 10)
        self.frei.geklickt.connect(self.accept)
        self.nein = StartKnopf(self, 0, y, 38, 10)
        self.nein.setzen(ue("Abbrechen"), "ok")
        self.nein.move(self.BREIT - x - self.nein.width(), y)
        self.nein.geklickt.connect(self.reject)
        self.setFixedSize(self.BREIT, y + 38 + 24)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(13, 7, 9))
        g = QRadialGradient(QPointF(self.zeichen.center()), w * 0.8)            # Glut hinter dem Warndreieck
        g.setColorAt(0, _ton(ROT, 70))
        g.setColorAt(0.45, _ton(TIEF, 52))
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
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(self.tun.adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        p.setPen(QPen(_verlauf(self.gefahr, 170), 1.2))
        p.setBrush(_ton(ROT, 34))
        p.drawRoundedRect(self.gefahr.adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        dreieck(p, self.zeichen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_ton(ROT, 150), 1.5))
        p.drawRect(QRectF(0.75, 0.75, w - 1.5, h - 1.5))
        p.end()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)
