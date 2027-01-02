"""Seite „Konten“: je Steam-Konto eine Karte wie ein Ausweis. Groß steht, wer es ist und wie lange es schon spielt, unten der
Knopf zum Wechseln. Was ein Wechsel bedeutet, fragt der Hub erst nach dem Klick."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen

from Module import accounts

from . import layout
from .cards import KONTO, Karte, avatar_malen, qf
from .language import ue
from .layout import AKZENT, GAP, Seite, je
from .startparts import Klein, StartKnopf
from .ui import F, schrift

LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


class Ausweis(Karte):
    """Ein Konto: Avatar, Name, Stand, Spielstunden, Steam-Name, zuletzt gespielt"""
    umbenennen = Signal()
    wechseln = Signal()
    RAND = 22

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern, x, y, w, h, rund=18)
        self.thema = KONTO["thema"]
        self.k, self.stand = None, ("", F.GEDIMMT)
        self.setMouseTracking(True)
        self._am_namen = False
        kh = je(36, 42)
        self.knopf = StartKnopf(self, self.RAND, h - self.RAND - kh, kh, je(9.5, 10.5), breit=w - 2 * self.RAND)
        self.knopf.geklickt.connect(self.wechseln)
        self.leise = Klein(self, self.RAND, h - self.RAND - kh, kh, " ", gr=je(9, 10))
        self.leise.geklickt.connect(self.wechseln)

    def zeigen(self, k: dict, stand: tuple, knopf: str, hell: bool, geht: bool, aktiv: bool) -> None:
        if (k, stand, aktiv) != (self.k, self.stand, self.aktiv):
            self.k, self.stand, self.aktiv = k, stand, aktiv
            self.setToolTip(ue("Steam-Anmeldename: {1}", k["login"]))
            self.update()
        self.knopf.setVisible(hell)
        self.leise.setVisible(not hell and bool(knopf))
        if hell:
            self.knopf.setzen(knopf, "ok")
        elif knopf:
            self.leise.beschriften(knopf)
            self.leise.setzen(geht)

    def _name_feld(self) -> QRectF:
        x = self.RAND + je(52, 64) + 14
        return QRectF(x, self.RAND - 2, self.width() - x - self.RAND, je(28, 32))

    def mouseMoveEvent(self, e) -> None:
        am = self._name_feld().contains(e.position())
        if am != self._am_namen:
            self._am_namen = am
            self.setCursor(Qt.CursorShape.PointingHandCursor if am else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._am_namen = False
        super().leaveEvent(e)
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self._name_feld().contains(e.position()):
            self.umbenennen.emit()

    def malen_inhalt(self, p: QPainter) -> None:
        k = self.k
        if not k:
            return
        R, w = self.RAND, self.width()
        d = je(52, 64)
        text, farbe = self.stand
        avatar_malen(p, QRectF(R, R, d, d), k["anzeige"], farbe if self.aktiv else None, je(18, 22))
        # Name und Stand neben dem Avatar
        n = self._name_feld()
        f = schrift(je(14, 17), 800)
        p.setFont(f)
        p.setPen(qf(F.WEISS))
        name = QFontMetricsF(f).elidedText(k["anzeige"], Qt.TextElideMode.ElideRight, n.width())
        p.drawText(n, LINKS, name)
        if self._am_namen:                                  # Klick auf den Namen benennt um: ein leiser Strich zeigt es
            tb = QFontMetricsF(f).horizontalAdvance(name)
            p.setPen(QPen(qf(KONTO["label"], 170), 1.2))
            p.drawLine(QPointF(n.x(), n.bottom() - 1), QPointF(n.x() + tb, n.bottom() - 1))
        f = schrift(je(8, 9), 700)
        tb = QFontMetricsF(f).horizontalAdvance(text)
        pille = QRectF(n.x(), n.bottom() + je(4, 7), tb + 22, je(19, 22))
        p.setPen(QPen(qf(farbe, 90), 1))
        p.setBrush(qf(farbe, 28))
        p.drawRoundedRect(pille, pille.height() / 2, pille.height() / 2)
        p.setFont(f)
        p.setPen(qf(farbe))
        p.drawText(pille, int(Qt.AlignmentFlag.AlignCenter), text)
        # Spielstunden: die große Zahl
        oben, unten = R + d + je(16, 26), self.height() - R - self.knopf.height() - je(14, 22)
        zahl = f"{k['gta_minuten'] // 60:,}".replace(",", ".") if k["gta_zuletzt"] else "0"
        f = schrift(je(24, 34), 800)
        fm = QFontMetricsF(f)
        zh = fm.height()
        r = QRectF(R, oben, w - 2 * R, zh)
        g = QLinearGradient(r.x(), 0, r.x() + max(60, fm.horizontalAdvance(zahl)), 0)
        g.setColorAt(0, qf(KONTO["ring1"]))
        g.setColorAt(1, qf(KONTO["ring2"]))
        p.setFont(f)
        p.setPen(QPen(g, 1))
        p.drawText(r, LINKS, zahl)
        zb = fm.horizontalAdvance(zahl)
        p.setFont(schrift(je(9, 11), 600))
        p.setPen(qf(F.GEDIMMT))
        p.drawText(QRectF(r.x() + zb + 8, r.y() + zh * .16, 200, zh * .8), LINKS, ue("Stunden in GTA"))
        # darunter zwei Angaben nebeneinander
        y = oben + zh + je(8, 14)
        p.setPen(QPen(QColor(255, 255, 255, 20), 1))
        p.drawLine(QPointF(R, y), QPointF(w - R, y))
        y += je(9, 15)
        b = (w - 2 * R) / 2
        for i, (was, wert) in enumerate((("Steam", k["persona"] or k["login"]), (ue("Zuletzt gespielt"), accounts.datum(k["gta_zuletzt"]) or "–"))):
            x = R + i * b
            f = schrift(je(7, 7.5), 700)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, .6)
            p.setFont(f)
            p.setPen(qf(KONTO["label"], 190))
            p.drawText(QRectF(x, y, b - 10, 14), LINKS, was.upper())
            f = schrift(je(9.5, 11), 600)
            p.setFont(f)
            p.setPen(qf(F.TEXT))
            p.drawText(QRectF(x, y + 15, b - 12, min(24, unten - y)), LINKS, QFontMetricsF(f).elidedText(str(wert), Qt.TextElideMode.ElideRight, b - 12))


class KontenSeite(Seite):
    JE_REIHE = 3

    def __init__(self, f):
        super().__init__(f)
        self.f, self.hub = f, f.hub
        self.titel(ue("Konten"), akzent=AKZENT["konten"])
        self.karten = []
        self.logins = []

    def _bauen(self, n: int) -> None:
        """So viele Karten wie Konten, drei je Reihe"""
        for k in self.karten:
            k.hide()
            k.deleteLater()
        L = layout
        oben, h = L.OBEN + je(54, 82), je(246, 320)
        if n > self.JE_REIHE and oben + 2 * h + GAP > L.HOEHE - je(14, 30):
            h = (L.HOEHE - je(14, 30) - oben - GAP) // 2
        self.karten = []
        for i in range(n):
            x = L.CX - self.OX + i % self.JE_REIHE * (L.SP + GAP)
            k = Ausweis(self, x, oben + i // self.JE_REIHE * (h + GAP), L.SP, h)
            k.umbenennen.connect(lambda i=i: self.hub.konto_klick(self.logins[i], "name"))
            k.wechseln.connect(lambda i=i: self.hub.konto_klick(self.logins[i], "knopf"))
            k.show()
            self.karten.append(k)

    def akt(self) -> None:
        alle = accounts.konten()[:2 * self.JE_REIHE]
        if len(alle) != len(self.karten):
            self._bauen(len(alle))
        self.logins = [k["login"] for k in alle]
        a = accounts.aktiv(alle) if accounts.steam_laeuft() else None
        n = accounts.naechstes()
        offen = bool(n) and not (a and a["login"] == n)
        for k, karte in zip(alle, self.karten):
            ist, soll = bool(a) and a["login"] == k["login"], offen and n == k["login"]
            stand = ((ue("Angemeldet"), F.GRUEN) if ist else (ue("Nächster Start"), F.BLAU) if soll else
                     (ue("Bereit"), F.GEDIMMT) if k["gemerkt"] else (ue("Nicht in Steam gespeichert"), F.ROT))
            knopf = (ue("Zurücknehmen") if soll else ue("Hierbleiben") if ist and offen else "" if ist else
                     ue("Wechseln") if k["gemerkt"] else ue("In Steam anmelden"))
            karte.zeigen(k, stand, knopf, hell=knopf == ue("Wechseln"), geht=True, aktiv=ist or soll)
