"""„Wo steht dein Mechaniker?“ (Wunsch 29.12.): fragt beim ersten Anfordern, wie oft der Hub in den Handy-Kontakten hoch muss,
und erklärt warum. Danach über den Knopf „Mechaniker“ auf der Seite Autos zu ändern."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QDialog

from Module import cars
from . import ini, language
from .cards import Knopf, paar_verlauf, symbol_malen
from .language import ue
from .startparts import StartKnopf
from .ui import A, F, Text, dunkel, schrift

MITTE = int(Qt.AlignmentFlag.AlignCenter)
LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def gefragt() -> bool:
    return ini.lesen(language.INI, "Autos", "MechanikerGefragt", "0") == "1"


class MechanikerDialog(QDialog):
    """exec() ist wahr, wenn gespeichert wurde. anfordern = danach geht es gleich mit dem Auto weiter"""
    BREIT, RAND, HANDY = 600, 26, QRectF(26, 28, 156, 292)
    REIHEN = 8

    def __init__(self, eltern, anfordern: bool = False):
        super().__init__(eltern)
        self.setWindowTitle(ue("Mechaniker"))
        self.n = cars.hoch()
        x = int(self.HANDY.right()) + 28
        w = self.BREIT - x - self.RAND

        def text(y, inhalt, **stil) -> int:
            t = Text(self, x, y, w, None, inhalt, umbruch=True, **stil)
            t.resize(t.width(), max(t.height(), t.heightForWidth(t.width())))
            return y + t.height()
        y = text(26, ue("Wo steht dein Mechaniker?"), groesse=16, gewicht=800, fg=F.WEISS) + 8
        y = text(y, ue("Der Hub ruft ihn über dein GTA-Handy an. Dort gibt es keine Suche, er geht die Kontakte also mit „Hoch“ durch. "
                       "Bei jedem steht der Mechaniker woanders, je nachdem, welche Kontakte du schon hast."), groesse=9.5, fg=F.TEXT) + 12
        y = text(y, ue("So zählst du: In GTA das Handy öffnen, auf Kontakte gehen und „Hoch“ drücken, bis der Mechaniker "
                       "markiert ist."), groesse=9.5, fg=F.TEXT) + 18
        text(y, ue("SO OFT HOCH"), groesse=8, gewicht=600, fg=F.LEISE)
        y += 20
        self.minus = Knopf(self, x, y, 40, 40, "−", groesse=13, gewicht=700, fg=F.TEXT, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.zahl = Text(self, x + 46, y, 64, 40, "", groesse=15, gewicht=800, fg=F.WEISS, ausrichtung="mitte", mitte=True)
        self.plus = Knopf(self, x + 116, y, 40, 40, "+", groesse=13, gewicht=700, fg=F.TEXT, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.minus.geklickt.connect(lambda: self.setzen(self.n - 1))
        self.plus.geklickt.connect(lambda: self.setzen(self.n + 1))
        y += 40 + 14
        y = text(y, ue("Verschieben sich deine Kontakte, änderst du es hier: Knopf „Mechaniker“ unter „Anfordern“."), groesse=9, fg=F.GEDIMMT)
        y = max(y + 20, int(self.HANDY.bottom()) - 38)
        self.ja = StartKnopf(self, x, y, 38, 10)
        self.ja.setzen(ue("Speichern und anfordern") if anfordern else ue("Speichern"), "ok")
        self.ja.geklickt.connect(self.speichern)
        self.nein = Knopf(self, x + self.ja.width() + 10, y, 100, 38, ue("Abbrechen"), groesse=10, gewicht=700, fg=F.TEXT, bg=F.BTN_NORM,
                          ausrichtung="mitte", mitte=True)
        self.nein.geklickt.connect(self.reject)
        self.setFixedSize(self.BREIT, y + 38 + 26)
        self.setzen(self.n)

    def setzen(self, n: int) -> None:
        self.n = max(0, min(30, n))
        self.zahl.setzen(f"{self.n}×")
        self.update()

    def speichern(self) -> None:
        cars.hoch_setzen(self.n)
        ini.schreiben(language.INI, "Autos", "MechanikerGefragt", "1")
        self.accept()

    def keyPressEvent(self, e) -> None:
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Plus):
            self.setzen(self.n + 1)
        elif e.key() in (Qt.Key.Key_Down, Qt.Key.Key_Minus):
            self.setzen(self.n - 1)
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.speichern()
        else:
            super().keyPressEvent(e)

    def reihe(self) -> int:
        """In welcher Zeile der gezeichneten Liste er steht: „Hoch“ springt vom ersten Kontakt ans Ende und geht von dort aufwärts."""
        return 0 if self.n == 0 else max(2, self.REIHEN - self.n)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.fillRect(self.rect(), QColor("#" + F.BG))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(*A.RGB, 40))
        p.drawRoundedRect(QRectF(self.zahl.geometry()), 9, 9)
        h = self.HANDY
        p.setPen(QPen(paar_verlauf(h, 200, 110), 1.6))
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(h, 20, 20)
        s = h.adjusted(9, 12, -9, -12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 120))
        p.drawRoundedRect(s, 11, 11)
        p.setFont(schrift(8.5, 700))
        p.setPen(QColor("#" + F.GEDIMMT))
        p.drawText(QRectF(s.x() + 12, s.y() + 6, s.width() - 24, 20), LINKS, ue("Kontakte"))
        oben, hoch, er = s.y() + 32, (s.height() - 38) / self.REIHEN, self.reihe()
        for i in range(self.REIHEN):
            r = QRectF(s.x() + 6, oben + i * hoch, s.width() - 12, hoch - 4)
            if i == er:
                p.setPen(QPen(paar_verlauf(r), 1.2))
                p.setBrush(QColor(*A.RGB, 60))
                p.drawRoundedRect(r, 7, 7)
                symbol_malen(p, QRectF(r.x() + 4, r.y(), 20, r.height()), "📞", 12, QColor("#" + F.WEISS))
                p.setFont(schrift(8.5, 700))
                p.setPen(QColor("#" + F.WEISS))
                p.drawText(QRectF(r.x() + 28, r.y(), r.width() - 30, r.height()), LINKS, ue("Mechaniker"))
                continue
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 26))
            p.drawEllipse(QPointF(r.x() + 14, r.center().y()), 6, 6)
            p.setBrush(QColor(255, 255, 255, 34 if i == 0 else 20))
            p.drawRoundedRect(QRectF(r.x() + 28, r.center().y() - 3, r.width() * (0.42 + 0.09 * (i * 3 % 4)), 6), 3, 3)
        p.end()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)
