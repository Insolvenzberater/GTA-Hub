"""Seite „Heists“: der Notausstieg als großer roter Knopf mit seiner Taste, daneben (nur mit aktivierten Skripten) Anti-Save
als Ablauf von oben nach unten. Die Taste selbst steht in Lib/hubkeys.py."""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetricsF, QLinearGradient, QPainter, QPen, QRadialGradient

from Module import antisave

from . import clock, hubkeys, layout, unlock
from .cards import Karte, qf
from .hubkeys import mit_tasten
from .language import ue
from .layout import AKZENT, GAP, Seite, je
from .startparts import StartKnopf, umbrechen
from .ui import F, schrift, zeilenhoehe

MITTE = int(Qt.AlignmentFlag.AlignCenter)
OBEN = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)


class Notaus(Karte):
    """Roter Pilzknopf wie an einer Maschine. Ein Klick wählt die Taste, gedrückt wird er in GTA."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern, x, y, w, h, klickbar=True, rund=18)
        self.taste = ""
        self.setToolTip(ue("Taste ändern"))

    def setzen_taste(self, t: str) -> None:
        if t != self.taste:
            self.taste = t
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        r = QRectF(.7, .7, w - 1.4, h - 1.4)
        an = 1.25 if self._hover else 1.0
        g = QRadialGradient(QPointF(w / 2, h * .42), max(w, h) * .62)
        g.setColorAt(0, QColor(190, 24, 40, min(255, int(74 * an))))
        g.setColorAt(.55, QColor(90, 10, 24, min(255, int(44 * an))))
        g.setColorAt(1, QColor(24, 6, 12, 40))
        p.setPen(QPen(QColor(248, 113, 113, 120 if self._hover else 64), 1.2))
        p.setBrush(QColor(12, 8, 12))
        p.drawRoundedRect(r, 18, 18)
        p.setBrush(g)
        p.drawRoundedRect(r, 18, 18)
        d = min(w * .58, h * .5)
        m = QPointF(w / 2, h * .40)
        p.setPen(Qt.PenStyle.NoPen)
        sch = QRadialGradient(m, d * .86)                    # Schein
        sch.setColorAt(.55, QColor(239, 68, 68, int(90 * an)))
        sch.setColorAt(1, QColor(239, 68, 68, 0))
        p.setBrush(sch)
        p.drawEllipse(m, d * .86, d * .86)
        sockel = QLinearGradient(0, m.y() - d / 2, 0, m.y() + d / 2)
        sockel.setColorAt(0, QColor("#3A3F47"))
        sockel.setColorAt(1, QColor("#14161A"))
        p.setBrush(sockel)
        p.drawEllipse(m, d / 2, d / 2)
        p.setPen(QPen(QColor(0, 0, 0, 160), 2))
        knopf = QRadialGradient(QPointF(m.x() - d * .12, m.y() - d * .18), d * .55)
        knopf.setColorAt(0, QColor("#FF6B6B"))
        knopf.setColorAt(.5, QColor("#E02535"))
        knopf.setColorAt(1, QColor("#8E1020"))
        p.setBrush(knopf)
        p.drawEllipse(m, d * .40, d * .40)
        p.setPen(Qt.PenStyle.NoPen)
        gl = QLinearGradient(0, m.y() - d * .36, 0, m.y())
        gl.setColorAt(0, QColor(255, 255, 255, 92))
        gl.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(gl)
        p.drawEllipse(QPointF(m.x(), m.y() - d * .17), d * .27, d * .17)
        t = self.taste or ue("Taste wählen")
        gr = d * .115
        while gr > 7 and QFontMetricsF(schrift(gr, 800)).horizontalAdvance(t) > d * .62:
            gr -= .5
        p.setFont(schrift(gr, 800))
        p.setPen(QColor(60, 4, 12, 170))
        p.drawText(QRectF(m.x() - d / 2, m.y() - d / 2 + 1.5, d, d), MITTE, t)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(m.x() - d / 2, m.y() - d / 2, d, d), MITTE, t)
        p.setFont(schrift(je(12, 15), 800))
        p.setPen(qf(F.WEISS))
        y = m.y() + d / 2 + h * .06
        p.drawText(QRectF(10, y, w - 20, h - y), OBEN, ue("GTA sofort schließen"))
        p.end()


class Ablauf(Karte):
    """Anti-Save: die Schritte an einer Linie, oben Stand und Knopf"""
    SCHRITTE = (
        ("Vorher", "Vorbereitungen fertig: Alt+F4, dann Esc. Danach in den Story-Modus und zurück zu GTA Online."),
        ("Einschalten", "Als Host, kurz vor der Auszahlung."),
        ("Story-Modus", "Nach der Auszahlung, sobald du wieder frei herumläufst."),
        ("F9", "Story-Modus geladen: Der Hub schaltet Anti-Save aus und fragt, ob GTA schließen soll."),
        ("Nochmal spielen", "Cayo Perico, Diamond Casino und Kortz Center brauchen davor wieder „Vorher“."))

    def __init__(self, eltern, x, y, w, h, hub):
        super().__init__(eltern, x, y, w, h, rund=18)
        self.hub, self.an = hub, False
        R = je(18, 28)
        kh = je(34, 40)
        self.knopf = StartKnopf(self, 0, R, kh, je(9.5, 10.5))
        self.knopf.geklickt.connect(lambda: hub.antisave_klick(not antisave.aktiv()))
        self.R = R

    def setzen_an(self, an: bool) -> None:
        self.an = an
        self.knopf.setzen(ue("Ausschalten") if an else ue("Einschalten"), "stopp" if an else "start")
        self.knopf.move(self.width() - self.R - self.knopf.width(), self.R)
        self.update()

    def malen_inhalt(self, p: QPainter) -> None:
        R, w, h = self.R, self.width(), self.height()
        links = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        p.setFont(schrift(je(13, 16), 800))
        p.setPen(qf(F.WEISS))
        th = zeilenhoehe(schrift(je(13, 16), 800))
        p.drawText(QRectF(R, R, w, th), links, "Anti-Save")
        p.setFont(schrift(je(8.5, 9.5), 600))
        p.setPen(qf(F.ROT if self.an else F.GEDIMMT))
        p.drawText(QRectF(R, R + th, w - 2 * R - self.knopf.width(), 20), links,
                   ue("GTA speichert nicht · {1}", clock.dauer((time.time() - antisave.seit) * 1000)) if self.an else ue("Aus"))
        oben = R + th + je(34, 44)
        platz = (h - oben - je(8, 16)) / len(self.SCHRITTE)
        kreis = je(11, 14)
        xk = R + kreis
        p.setPen(QPen(QColor(255, 255, 255, 34), 1.6))
        p.drawLine(QPointF(xk, oben + kreis), QPointF(xk, oben + platz * (len(self.SCHRITTE) - 1) + kreis))
        ft, fx = schrift(je(9.5, 11), 700), schrift(je(8.5, 9.5))
        fm = QFontMetricsF(fx)
        xt = xk + kreis + je(12, 18)
        for i, (titel, text) in enumerate(self.SCHRITTE):
            y = oben + i * platz
            jetzt = self.an and i in (2, 3)                  # eingeschaltet: das steht als Nächstes an
            p.setPen(QPen(qf(F.ROT, 230) if jetzt else QColor(255, 255, 255, 60), 1.6))
            p.setBrush(QColor("#2A1014") if jetzt else QColor("#12171C"))
            p.drawEllipse(QPointF(xk, y + kreis), kreis, kreis)
            p.setFont(schrift(je(8, 9.5), 800))
            p.setPen(qf(F.ROT if jetzt else F.TEXT))
            p.drawText(QRectF(xk - kreis, y, 2 * kreis, 2 * kreis), MITTE, str(i) if i else "•")
            p.setFont(ft)
            p.setPen(qf(F.WEISS))
            zh = QFontMetricsF(ft).height()
            p.drawText(QRectF(xt, y + kreis - zh / 2, w - xt - R, zh), links, mit_tasten(ue(titel)))
            p.setFont(fx)
            p.setPen(qf(F.GEDIMMT))
            for j, z in enumerate(umbrechen(fm, mit_tasten(ue(text)), w - xt - R, max(1, int((platz - kreis - zh / 2 - 4) // fm.height())))):
                p.drawText(QRectF(xt, y + kreis + zh / 2 + 1 + j * fm.height(), w - xt - R, fm.height()), links, z)


class HeistSeite(Seite):
    def __init__(self, f):
        super().__init__(f)
        self.f = f
        L = layout
        self.titel(ue("Heists"), akzent=AKZENT["heist"])
        oben = L.OBEN + je(54, 82)
        h = min(je(470, 590), L.HOEHE - oben - je(16, 34))
        mit = unlock.an()
        b = je(210, 420) if mit else min(L.GW, je(360, 480))
        x = L.CX - self.OX + (0 if mit else (L.GW - b) // 2)
        self.notaus = Notaus(self, x, oben, b, h if mit else min(h, je(340, 420)))
        self.notaus.geklickt.connect(lambda: f.taste_zeigen("panik"))
        self.ablauf = Ablauf(self, x + b + GAP, oben, L.GW - b - GAP, h, f.hub) if mit else None
        self.uhr = QTimer(self)                              # wie lange Anti-Save schon an ist
        self.uhr.setInterval(1000)
        self.uhr.timeout.connect(lambda: self.isVisible() and self.ablauf and self.ablauf.an and self.ablauf.update())
        self.uhr.start()

    def akt(self) -> None:
        self.notaus.setzen_taste(hubkeys.text("panik"))
        if self.ablauf:
            self.ablauf.setzen_an(antisave.aktiv())
