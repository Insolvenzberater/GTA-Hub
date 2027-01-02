"""Seite „Benachrichtigungen“ (2.0): jeder Ton des Hubs als eine Zeile. Die Welle ist der echte Ton, ein Klick darauf spielt ihn ab.
Daneben: welcher Ton, wie laut, an oder aus. Unten meldet sich der Hub, sobald deine Arbeiter wieder losgeschickt werden können."""
import math
import os
import random
import time
import wave

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFileDialog, QWidget

from Module import cashflow, channel

from . import filedrop, layout, sounds
from .cards import Schalter, paar_verlauf, symbol_malen
from .choicesheet import ListenAuswahl
from .language import ue
from .layout import AKZENT, Seite, je
from .log import protokoll
from .startparts import Klein
from .ui import F, schrift

# Art -> (Name, Symbol, Farbe)
ARTEN = {"neu": ("Neue Nachricht", "💬", "34D399"), "erwaehnt": ("Du wirst erwähnt", "@", "22D3EE"), "gesuch": ("Jemand sucht Hilfe", "👥", "60A5FA"),
         "einladung": ("Einladung in GTA", "🎮", "A78BFA"), "arbeiter": ("Arbeiter wieder bereit", "⏱", "FBBF24")}
BALKEN = 84                                              # so viele Striche hat eine Welle


def _qf(f: str, a: int = 255) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


_wellen = {}


def welle(schluessel: str) -> list:
    """Lautstärke-Verlauf eines Tons, 0 bis 1 je Strich. MP3 kann Python nicht lesen: dort eine feste, zum Namen passende Form."""
    if schluessel not in _wellen:
        h = []
        try:
            with wave.open(sounds.datei(schluessel), "rb") as w:
                roh = np.frombuffer(w.readframes(w.getnframes()), np.int16 if w.getsampwidth() == 2 else np.uint8).astype(np.float32)
                roh = np.abs(roh.reshape(-1, w.getnchannels()).mean(axis=1) - (0 if w.getsampwidth() == 2 else 128))
            lauf = np.flatnonzero(roh > roh.max() * .01)
            roh = roh[:lauf[-1] + 1] if len(lauf) else roh
            h = [float(x.max()) for x in np.array_split(roh, BALKEN)]
        except (OSError, EOFError, wave.Error, ValueError, IndexError):
            z = random.Random(schluessel)
            h = [(.25 + .75 * z.random()) * math.sin(math.pi * (i + 1) / (BALKEN + 1)) ** .6 for i in range(BALKEN)]
        m = max(h) or 1
        _wellen[schluessel] = [(x / m) ** .6 for x in h]
    return _wellen[schluessel]


class TonZeile(QWidget):
    """Eine Zeile: Symbol, Name, Welle, Auswahl, Lautstärke"""
    geaendert = Signal()
    RAND = 18

    def __init__(self, seite, x, y, w, h, art: str):
        super().__init__(seite)
        self.setGeometry(x, y, w, h)
        self.setMouseTracking(True)
        self.seite, self.art = seite, art
        self.name, self.symbol, self.farbe = ue(ARTEN[art][0]), ARTEN[art][1], ARTEN[art][2]
        self.spielt = 0.0                                # Beginn des Abspielens (0 = steht)
        self.aktiv, self.zieht, self.drauf = True, False, ""
        self.unter = ""
        self.ziehen = False                              # eine Tondatei schwebt gerade darüber
        self.setAcceptDrops(True)
        self.schalter = Schalter(self, w - self.RAND - 40, (h - 22) // 2)
        self.schalter.umgeschaltet.connect(self._um)
        self.uhr = QTimer(self)
        self.uhr.setInterval(16)
        self.uhr.timeout.connect(self._lauf)
        klein = je(True, False)
        rechts = w - self.RAND - 40 - je(12, 26)
        lb = je(74, 150)
        self.regler = QRectF(rechts - lb, h / 2 - 9, lb, 18)
        wb = je(112, 210)
        self.wahl = QRectF(self.regler.x() - je(12, 30) - wb, h / 2 - je(14, 17), wb, je(28, 34))
        self.anker = QWidget(self)                       # daran klappt die Liste auf
        self.anker.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.anker.setGeometry(self.wahl.toRect())
        nb = je(150, 250)
        self.namen = QRectF(self.RAND + (0 if klein else 54), 0, nb - (0 if klein else 20), h)
        x0 = self.namen.right() + je(8, 12)
        self.bild = QRectF(x0, h * .16, max(30, self.wahl.x() - je(12, 30) - x0), h * .68)

    def _um(self, an: bool) -> None:
        sounds.stumm_setzen(self.art, not an)
        if an:
            self.hoeren()
        self.akt()

    def akt(self) -> None:
        self.aktiv = not sounds.stumm(self.art)
        self.schalter.setzen(self.aktiv)
        self.update()

    def hoeren(self) -> None:
        sounds.spielen(sounds.wahl(self.art), self.art)
        self.spielt = time.monotonic()
        self.dauer = sounds.dauer(sounds.wahl(self.art))
        self.uhr.start()

    def _lauf(self) -> None:
        if time.monotonic() - self.spielt > self.dauer:
            self.spielt = 0.0
            self.uhr.stop()
        self.update()

    # --- Maus -------------------------------------------------------------------------------------------------------
    def _wo(self, pos) -> str:
        return "regler" if self.regler.adjusted(-8, -8, 8, 8).contains(pos) else "wahl" if self.wahl.contains(pos) else \
            "bild" if self.bild.contains(pos) or self.namen.contains(pos) else ""

    def mouseMoveEvent(self, e) -> None:
        if self.zieht:
            return self._laut(e.position().x())
        wo = self._wo(e.position())
        if wo != self.drauf:
            self.drauf = wo
            self.setCursor(Qt.CursorShape.PointingHandCursor if wo else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self.drauf = ""
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        wo = self._wo(e.position())
        if wo == "regler":
            self.zieht = True
            self._laut(e.position().x())
        elif wo == "wahl":
            self.waehlen()
        elif wo == "bild":
            self.hoeren()

    def mouseReleaseEvent(self, e) -> None:
        if self.zieht:
            self.zieht = False
            self.hoeren()

    def _laut(self, x: float) -> None:
        r = self.regler
        sounds.lautstaerke_setzen(self.art, round(max(0, min(1, (x - r.x()) / r.width())) * 100))
        self.update()

    # --- Auswahl ----------------------------------------------------------------------------------------------------
    def waehlen(self) -> None:
        jetzt = sounds.wahl(self.art)
        eintraege = [(sounds.ton_name(s), ("ton", s), s == jetzt) for s in (*sounds.TOENE, *(k for k, _n in sounds.eigene_toene(self.art)))]
        eintraege.append(("＋  " + ue("Eigener Ton …"), ("neu", ""), False))
        if jetzt.startswith(sounds.EIGEN_VOR):
            eintraege.append(("✕  " + ue("{1} löschen", sounds.ton_name(jetzt)), ("weg", jetzt), False))
        ListenAuswahl(self.window(), self.anker, eintraege, self._gewaehlt).zeigen()

    def _gewaehlt(self, ziel) -> None:
        was, s = ziel
        if was == "weg":
            sounds.eigen_loeschen(s)
        elif was == "neu":
            s = self._datei()
        if was != "weg" and s:
            self._nehmen(s)
        self.akt()

    def _nehmen(self, s: str) -> None:
        sounds.wahl_setzen(self.art, s)
        sounds.stumm_setzen(self.art, False)
        self.hoeren()
        self.akt()

    # --- Tondateien hineinziehen
    def ablegen(self, pfade: list) -> None:
        self.ziehen = False
        neu = [s for s in (self._hinzu(d) for d in pfade if os.path.splitext(d)[1].lower() in sounds.EIGEN_ENDUNGEN) if s]
        if neu:
            self._nehmen(neu[-1])
        self.update()

    def dragEnterEvent(self, e) -> None:
        if filedrop.dateien(e, sounds.EIGEN_ENDUNGEN):
            e.acceptProposedAction()
            self.ziehen = True
            self.update()

    def dragLeaveEvent(self, e) -> None:
        self.ziehen = False
        self.update()

    def dropEvent(self, e) -> None:
        e.acceptProposedAction()
        self.ablegen(filedrop.dateien(e, sounds.EIGEN_ENDUNGEN))

    def _datei(self) -> str:
        pfad, _f = QFileDialog.getOpenFileName(self.window(), ue("Eigenen Ton hinzufügen"), os.path.expanduser("~"), ue("Töne") + " (*.wav *.mp3)")
        return self._hinzu(pfad) if pfad else ""

    def _hinzu(self, pfad: str) -> str:
        try:
            return sounds.eigen_hinzufuegen(pfad, self.art)
        except Exception as e:
            protokoll(f"Ton: Datei ging nicht ({e!r})")
            return ""

    # --- Malen ------------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        an = self.aktiv
        r = QRectF(.5, .5, w - 1, h - 1)
        g = QLinearGradient(0, 0, w, 0)                  # die Zeile trägt leise die Farbe ihres Tons
        g.setColorAt(0, _qf(self.farbe, 30 if an else 0))
        g.setColorAt(.5, _qf(self.farbe, 6 if an else 0))
        g.setColorAt(1, QColor(255, 255, 255, 5))
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(QColor(255, 255, 255, 6))
        p.drawRoundedRect(r, 13, 13)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, 13, 13)
        if self.ziehen:
            p.setPen(QPen(_qf(self.farbe), 2))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 12, 12)
        if not je(True, False):
            k = QRectF(self.RAND, h / 2 - 19, 38, 38)
            p.setBrush(_qf(self.farbe, 46 if an else 16))
            p.drawEllipse(k)
            farbe = _qf(self.farbe if an else F.AUS)
            if self.symbol == "@":
                p.setFont(schrift(14, 700))
                p.setPen(farbe)
                p.drawText(k.adjusted(0, -2, 0, -2), int(Qt.AlignmentFlag.AlignCenter), "@")
            else:
                symbol_malen(p, k, self.symbol, 17, farbe)
        links, mitte = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter
        fn, fu = schrift(je(9.5, 11.5), 700), schrift(je(8, 9))
        n = self.namen
        p.setFont(fn)
        p.setPen(_qf(F.WEISS if an else F.LEISE))
        if self.unter:
            hn = QFontMetricsF(fn).height()
            p.drawText(QRectF(n.x(), h / 2 - hn, n.width(), hn), int(links | mitte), self.name)
            p.setFont(fu)
            p.setPen(_qf(self.farbe))
            p.drawText(QRectF(n.x(), h / 2 + 2, n.width(), 16), int(links | mitte), self.unter)
        else:
            p.drawText(n, int(links | mitte), self.name)
        self._welle_malen(p, an)
        self._wahl_malen(p, an)
        self._regler_malen(p, an)
        p.end()

    def _welle_malen(self, p, an: bool) -> None:
        b = self.bild
        werte = welle(sounds.wahl(self.art))
        n = min(len(werte), max(8, int(b.width() / 5)))
        weite = b.width() / n
        weit = (time.monotonic() - self.spielt) / self.dauer if self.spielt else -1
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(n):
            v = max(werte[int(i * len(werte) / n):max(int(i * len(werte) / n) + 1, int((i + 1) * len(werte) / n))])
            hh = max(2.4, v * b.height())
            gespielt = weit >= 0 and i / n <= weit
            a = 255 if gespielt else (150 if self.drauf == "bild" else 105) if an else 34
            p.setBrush(_qf(self.farbe if an else F.LEISE, a))
            p.drawRoundedRect(QRectF(b.x() + i * weite, b.center().y() - hh / 2, max(1.6, weite - 2), hh), 1.2, 1.2)

    def _wahl_malen(self, p, an: bool) -> None:
        r = self.wahl.adjusted(.5, .5, -.5, -.5)
        hv = self.drauf == "wahl"
        p.setBrush(QColor(255, 255, 255, 18 if hv else 8))
        p.setPen(QPen(paar_verlauf(r, 220, 220, quer=True), 1.2) if hv else QPen(QColor(255, 255, 255, 30), 1))
        p.drawRoundedRect(r, 9, 9)
        f = schrift(je(8.5, 9.5), 600)
        p.setFont(f)
        p.setPen(_qf(F.TEXT if an else F.LEISE))
        t = QFontMetricsF(f).elidedText(sounds.ton_name(sounds.wahl(self.art)), Qt.TextElideMode.ElideRight, r.width() - 36)
        p.drawText(r.adjusted(12, 0, -24, 0), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), t)
        from .cards import chevron_unten
        chevron_unten(p, QPointF(r.right() - 14, r.center().y()), 4.5, QColor(220, 228, 236, 170))

    def _regler_malen(self, p, an: bool) -> None:
        r, v = self.regler, sounds.lautstaerke(self.art) / 100
        schiene = QRectF(r.x(), r.center().y() - 2, r.width(), 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(schiene, 2, 2)
        p.setBrush(_qf(self.farbe if an else F.LEISE, 230 if an else 80))
        p.drawRoundedRect(QRectF(schiene.x(), schiene.y(), schiene.width() * v, 4), 2, 2)
        k = 7.5 if self.drauf == "regler" or self.zieht else 6.2
        p.setBrush(_qf(F.WEISS if an else F.LEISE))
        p.drawEllipse(QPointF(schiene.x() + schiene.width() * v, schiene.center().y()), k, k)


class BenachrichtigungsSeite(Seite):
    def __init__(self, f):
        super().__init__(f)
        self.f = f
        self.titel(ue("Benachrichtigungen"), akzent=AKZENT["crew"])
        L = layout
        x, y, zh, lu = L.CX - self.OX, L.OBEN + je(48, 70), je(62, 84), je(7, 10)
        self.zeilen = {}

        def gruppe(titel: str, arten, rechts=None):
            nonlocal y
            h = je(22, 28)
            self.text(x + self.OX, y, 400, h, titel, groesse=je(11, 13), gewicht=800, fg=F.WEISS, mitte=True)
            if rechts is not None:
                rechts.move(int(x + L.GW - TonZeile.RAND - rechts.width()), int(y + (h - rechts.height()) // 2))
            y += h + je(6, 10)
            for a in arten:
                self.zeilen[a] = TonZeile(self, x, y, L.GW, zh, a)
                y += zh + lu
            y += je(8, 22)
        self.alle = Schalter(self, 0, 0)
        self.alle.umgeschaltet.connect(self._alle_klick)
        gruppe("Chat", ("neu", "erwaehnt", "gesuch"), self.alle)
        gruppe("GTA", ("einladung",))
        ch = je(28, 32)
        self.los = Klein(self, 0, 0, ch, ue("Gerade losgeschickt"), gr=je(8.5, 9.5))
        self.los.setToolTip(ue("In {1} Minuten sagt dir der Hub Bescheid", cashflow.INTERVALL // 60000))
        self.los.geklickt.connect(self._los_klick)
        gruppe(ue("Erinnerung"), ("arbeiter",), self.los)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        filedrop.als_admin(self.window(), self._abgelegt)

    def _abgelegt(self, pfade: list, pos) -> None:
        z = next((z for z in self.zeilen.values() if z.isVisible() and z.rect().contains(z.mapFrom(self.window(), pos))), None)
        if z:
            z.ablegen(pfade)

    def _alle_klick(self, an: bool) -> None:
        channel.ton_setzen(an)
        self.f.aktualisieren()

    def _los_klick(self) -> None:
        if cashflow.erinnerung:
            cashflow.erinnerung_aus()
        else:
            cashflow.selbst_gemacht()
        self.f.aktualisieren()

    def akt(self) -> None:
        self.alle.setzen(channel.ton_an())
        um = cashflow.erinnerung
        self.los.beschriften(ue("Erinnerung aus") if um else ue("Gerade losgeschickt"))
        self.los.move(int(layout.CX - self.OX + layout.GW - TonZeile.RAND - self.los.width()), self.los.y())
        rest = max(0, math.ceil((um - time.time()) / 60)) if um else 0
        for a, z in self.zeilen.items():
            z.unter = ue("noch {1} min", rest) if a == "arbeiter" and um else ""
            z.akt()
