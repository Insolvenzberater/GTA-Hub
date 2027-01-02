"""1.1.84 (Wunsch 23.12.): Smileys im Ingame-Chat auswählen und mitschicken.

Die Tafel steht über der T-Eingabe und zeigt alle gesammelten Server-Smileys (data\\Emojis). Sie nimmt nie den Fokus –
geschrieben wird weiter im Feld. Klick oder Tab setzt das Smiley ein, Mausrad blättert, Esc macht sie zu.
1.1.104 (Wunsch 24.12.): Weiß der Hub noch nicht, was dein Konto verschicken darf, wackeln erst ein paar Smileys mit einer
Ladeschnecke; danach steht gleich die endgültige Liste da – ohne Nitro-Smileys, außer du hast Nitro."""
import math
import random
import re

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QConicalGradient, QCursor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from Lib import emojilist, emojis, clock
from Lib.chatoverlay import TUERKIS, _T, _Zeiger, farbe_a, gta_schrift, text_malen

from Lib.language import ue

LADEN_MAX = 25000                        # ms: dann kommt die Liste auf jeden Fall
LADEN_MIN = 700                          # ms: kürzer würde es nur aufblitzen
TAUSCH = 420                             # ms: so schnell höchstens kommt der nächste neue in die Reihe
WACKLER = 6                              # so viele Smileys wackeln
UEBERGANG = 260                          # ms: Wackel-Smileys blenden aus, die Liste ein
ZEILEN = 5.4                             # so viele Reihen sind auf einmal zu sehen (die halbe zeigt: es geht weiter)


def gesicht_malen(p: QPainter, r: QRectF, stift: QPen) -> None:
    """Kleines Smiley-Gesicht als Linien (Knopf im Eingabefeld)."""
    p.setPen(stift)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(r)
    b = r.width()
    m = QPainterPath(QPointF(r.left() + b * 0.27, r.top() + b * 0.58))
    m.quadTo(QPointF(r.center().x(), r.top() + b * 0.92), QPointF(r.right() - b * 0.27, r.top() + b * 0.58))
    p.drawPath(m)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(stift.brush())
    for x in (0.34, 0.66):
        p.drawEllipse(QPointF(r.left() + b * x, r.top() + b * 0.38), b * 0.065, b * 0.085)


def verlauf(x0: float, x1: float, alpha: int = 255) -> QBrush:
    g = QLinearGradient(x0, 0, x1, 0)
    for ort, f in ((0, TUERKIS), (0.5, "9D86F0"), (1, "E0559F")):
        g.setColorAt(ort, farbe_a(f, alpha))
    return QBrush(g)


class SmileyKnopf(QWidget):
    """Rechts im Eingabefeld: Tafel auf/zu."""

    def __init__(self, eltern, geklickt):
        super().__init__(eltern)
        self._geklickt, self.offen, self._drauf = geklickt, False, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def enterEvent(self, e) -> None:
        self._drauf = True
        self.update()

    def leaveEvent(self, e) -> None:
        self._drauf = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._geklickt()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        b = min(self.width(), self.height())
        k = b * (0.68 if self._drauf else 0.62)
        r = QRectF((self.width() - k) / 2, (self.height() - k) / 2, k, k)
        an = self.offen or self._drauf
        pinsel = verlauf(r.left(), r.right()) if an else QBrush(QColor(205, 212, 224, 215))
        self._form(p, r, QPen(pinsel, max(1.4, b * 0.062), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.end()

    def _form(self, p: QPainter, r: QRectF, stift: QPen) -> None:
        gesicht_malen(p, r, stift)


class SmileyTafel(_Zeiger, QWidget):
    def __init__(self, bild, gewaehlt):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("GTA Hub Smileys")
        self.setMouseTracking(True)
        self._bild, self._gewaehlt = bild, gewaehlt
        self._s, self._ab, self._ziel, self._hoehe = 1.0, 0.0, 0.0, 0.0
        self._suche, self._felder, self._koepfe = "", [], []
        self._marke = 0                          # Feld, das Tab einsetzt
        self._drauf = -1                         # Feld unter der Maus
        self._alle = []                          # Stand beim Öffnen: solange die Tafel offen ist, ändert er sich nicht
        self._gruppe = -1                        # -1 = Smileys des Servers, sonst Gruppe aus emojilist
        self._leiste_drauf = -2
        self._laedt = None                       # () -> liest der Hub noch? None = fertig
        self._laden_seit = self._fertig_um = 0.0
        self._wackler = []                       # [(Name, ab wann er aufploppt)]
        self._stand, self._gezeigt, self._tausch_um = None, 0, 0.0
        self._lade_takt = QTimer(self)
        self._lade_takt.setInterval(16)
        self._lade_takt.timeout.connect(self._lade_tick)
        self._takt = QTimer(self)                # weiches Blättern
        self._takt.setInterval(15)
        self._takt.timeout.connect(self._gleiten)
        self._blende = QPropertyAnimation(self, b"windowOpacity", self)
        self._blende.setDuration(120)
        self._blende.setEasingCurve(QEasingCurve.Type.OutCubic)

    # --- auf / zu -----------------------------------------------------------------------------------------------
    def auf(self, x: int, unten: int, b: int, s: float, oben_min: int = 0, laedt=None, stand=None) -> None:
        self._s = s
        h = round(self._kopf() + ZEILEN * self._zelle() + 8 * s)
        h = max(round(120 * s), min(h, unten - oben_min))
        self.setGeometry(x, unten - h, b, h)
        self._suche, self._ab, self._ziel, self._marke, self._drauf = "", 0.0, 0.0, 0, -1
        self._fertig_um, self._wackler, self._stand = 0.0, [], stand
        self._gezeigt, self._tausch_um = 0, 0.0
        if laedt is not None and laedt():
            self._laedt, self._laden_seit, self._alle = laedt, clock.jetzt(), []
            da = [n for n in list(emojis._laden()) if emojis.zeigbar(n)]
            eigene = [n for n in da if emojis.sendbar(n)]            # am liebsten die vom eigenen Server
            da = eigene if len(eigene) >= WACKLER else da
            self._wackler = [(n, i * 55.0) for i, n in enumerate(random.sample(da, min(len(da), WACKLER)))]
            self._lade_takt.start()
        else:
            self._laedt, self._alle = None, emojis.sendbare()
        self._gruppe = -1 if self._alle or self._laedt is not None else 0
        self._bauen()
        self._blende.stop()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._blende.setStartValue(0.0)
        self._blende.setEndValue(1.0)
        self._blende.start()

    def zu(self) -> None:
        self._takt.stop()
        self._lade_takt.stop()
        self._laedt = None
        self._blende.stop()
        self.hide()

    def suchen(self, text: str) -> None:
        if text != self._suche:
            if text:
                self._gruppe = -1                # Namen zum Suchen haben nur die Smileys des Servers
            self._suche, self._marke, self._ab, self._ziel = text, 0, 0.0, 0.0
            self._bauen()

    def auffrischen(self) -> None:
        """Fertig geladen? (Sonst bleibt die Liste, wie sie beim Öffnen war – nichts springt unter der Maus weg.)"""
        if self._laedt is not None:
            self._lade_tick()

    # --- Aufbau -------------------------------------------------------------------------------------------------
    def _kopf(self) -> float:
        return 30 * self._s

    def _zelle(self) -> float:
        return 42 * self._s

    def _spalten(self) -> int:
        return max(4, int((self.width() - self._leiste() - 20 * self._s) / self._zelle()))

    def _leiste(self) -> float:
        """Breite der Leiste rechts: Server-Smileys und die Gruppen der normalen Emojis"""
        return 38 * self._s

    def _leiste_felder(self) -> list:
        """[(Gruppe, QRectF)]"""
        b, n = self._leiste(), len(emojilist.GRUPPEN) + 1
        h = min(b, self._sicht() / n)
        x, y = self.width() - b - 5 * self._s, self._kopf() + (self._sicht() - n * h) / 2
        return [(i - 1, QRectF(x, y + i * h, b, h)) for i in range(n)]

    def gruppe_setzen(self, i: int) -> None:
        if i != self._gruppe:
            self._gruppe, self._marke, self._drauf, self._ab, self._ziel = i, 0, -1, 0.0, 0.0
            self._bauen()

    def _bauen(self) -> None:
        """self._felder = [(Name, QRectF im Inhalt)], self._koepfe = [(Text, y)]."""
        s, z, n = self._s, self._zelle(), self._spalten()
        gesamt = ue("ALLE")
        if self._gruppe < 0:
            zuletzt, alle = emojis.auswahl(self._suche, n, self._alle)
        else:
            zuletzt, alle = emojis.zuletzt_normale(n) if self._gruppe == 0 else [], emojilist.gruppe(self._gruppe)
            gesamt = ue(emojilist.GRUPPEN[self._gruppe][1])
        self._felder, self._koepfe = [], []
        links = (self.width() - self._leiste() - 6 * s - n * z) / 2
        y = 0.0
        for titel, namen in ((ue("ZULETZT"), zuletzt), (gesamt, alle)):
            if not namen:
                continue
            if titel != ue("ALLE") or zuletzt:
                self._koepfe.append((titel, y))
                y += 22 * s
            for i, name in enumerate(namen):
                self._felder.append((name, QRectF(links + (i % n) * z, y + (i // n) * z, z, z)))
            y += ((len(namen) - 1) // n + 1) * z + 4 * s
        self._hoehe = y
        self._ziel = min(self._ziel, self._max())
        self._ab = min(self._ab, self._max())
        self.update()

    def _sicht(self) -> float:
        return self.height() - self._kopf() - 7 * self._s

    def _max(self) -> float:
        return max(0.0, self._hoehe - self._sicht())

    # --- Bedienung ----------------------------------------------------------------------------------------------
    def markiert(self) -> str:
        """Name, den Tab einsetzt ("" = nichts da)."""
        return self._felder[self._marke][0] if 0 <= self._marke < len(self._felder) else ""

    def taste(self, k: str) -> None:
        """Pfeile: Markierung bewegen (über Abschnitte hinweg), Bild↑/↓: blättern."""
        if k in ("seite_hoch", "seite_runter"):
            self.rollen((-1 if k == "seite_hoch" else 1) * self._sicht() * 0.85)
            return
        gehen = list(range(len(self._felder)))
        if not gehen:
            return
        if self._marke not in gehen:
            self._marke = gehen[0]
        r = self._felder[self._marke][1]
        if k in ("links", "rechts"):
            j = gehen.index(self._marke) + (1 if k == "rechts" else -1)
            self._marke = gehen[max(0, min(len(gehen) - 1, j))]
        else:
            hin = [i for i in gehen if (self._felder[i][1].top() > r.top() + 1) == (k == "runter")
                   and abs(self._felder[i][1].top() - r.top()) > 1]
            if hin:
                nah = min(abs(self._felder[i][1].top() - r.top()) for i in hin)
                reihe = [i for i in hin if abs(abs(self._felder[i][1].top() - r.top()) - nah) < 1]
                self._marke = min(reihe, key=lambda i: abs(self._felder[i][1].left() - r.left()))
        r = self._felder[self._marke][1]
        if r.top() < self._ziel:
            self._hin(r.top() - 22 * self._s)
        elif r.bottom() > self._ziel + self._sicht():
            self._hin(r.bottom() - self._sicht() + 4 * self._s)
        self.update()

    def rollen(self, px: float) -> None:
        self._hin(self._ziel + px)

    def rad(self, delta: int) -> bool:
        """Mausrad über der Tafel -> True. Sonst gehört es dem Chat."""
        if not self.isVisible() or not self.geometry().contains(QCursor.pos()):
            return False
        self.rollen(-delta / 120 * self._zelle() * 1.5)
        return True

    def _hin(self, y: float) -> None:
        self._ziel = max(0.0, min(self._max(), y))
        if not self._takt.isActive():
            self._takt.start()

    def _gleiten(self) -> None:
        d = self._ziel - self._ab
        if abs(d) < 0.6:
            self._ab = self._ziel
            self._takt.stop()
        else:
            self._ab += d * 0.28
        self._maus(self.mapFromGlobal(QCursor.pos()))
        self.update()

    def _bei(self, pos) -> int:
        if not self.rect().contains(pos) or pos.y() < self._kopf():
            return -1
        q = QPointF(pos.x(), pos.y() - self._kopf() + self._ab)
        return next((i for i, f in enumerate(self._felder) if f[1].contains(q)), -1)

    def _maus(self, pos) -> None:
        i, g = self._bei(pos), next((k for k, r in self._leiste_felder() if r.contains(QPointF(pos))), -2)
        if i != self._drauf or g != self._leiste_drauf:
            self._drauf, self._leiste_drauf = i, g
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0 or g > -2
                           else Qt.CursorShape.ArrowCursor)
            self.update()

    def mouseMoveEvent(self, e) -> None:
        self._maus(e.position().toPoint())

    def leaveEvent(self, e) -> None:
        self._drauf, self._leiste_drauf = -1, -2
        self.update()

    def wheelEvent(self, e) -> None:
        self.rollen(-e.angleDelta().y() / 120 * self._zelle() * 1.5)

    def mousePressEvent(self, e) -> None:
        i = self._bei(e.position().toPoint())
        g = next((k for k, r in self._leiste_felder() if r.contains(e.position())), None)
        if e.button() == Qt.MouseButton.LeftButton and g is not None:
            self.gruppe_setzen(g)
        elif e.button() == Qt.MouseButton.LeftButton and i >= 0:
            self._marke = i
            self.update()
            self._gewaehlt(self._felder[i][0])

    # --- Ladebild (1.1.104) -------------------------------------------------------------------------------------
    def _lade_tick(self) -> None:
        jetzt = clock.jetzt()
        if self._laedt is not None:
            dauer = jetzt - self._laden_seit
            self._wackler_neu(dauer)
            if dauer >= LADEN_MIN and (dauer >= LADEN_MAX or not self._laedt()):
                self._laedt, self._fertig_um = None, jetzt
                self._alle = emojis.sendbare()
                self._bauen()
        elif jetzt - self._fertig_um >= UEBERGANG:
            self._fertig_um = 0.0
            self._lade_takt.stop()
        self.update()

    def _wackler_neu(self, t: float) -> None:
        """1.3.9: Frisch aufgenommene Smileys kommen nacheinander mit in die Reihe."""
        neu = self._stand()[1] if self._stand is not None else []
        if len(neu) <= self._gezeigt or t - self._tausch_um < TAUSCH:
            return
        name, self._gezeigt, self._tausch_um = neu[-1], len(neu), t
        if len(self._wackler) < WACKLER:
            self._wackler.append((name, t))
        else:                                    # der Älteste in der Reihe macht Platz
            self._wackler[min(range(WACKLER), key=lambda i: self._wackler[i][1])] = (name, t)

    def _laden_malen(self, p: QPainter, stark: float) -> None:
        """1.3.9 (Wunsch 26.12.): Smileys als Wackelköpfe – unten fest, oben schwingt der Kopf nach, dazu ein kleiner
        Hüpfer nacheinander. Darunter die Ladeschnecke mit dem, was der Hub gerade macht."""
        if stark <= 0:
            return
        s, t = self._s, clock.jetzt() - self._laden_seit
        w, oben, hoch = self.width(), self._kopf(), self._sicht()
        n, k = len(self._wackler), 44 * s
        platz = min(66 * s, (w - 40 * s) / max(1, n))
        mitte = oben + hoch * (0.40 if n else 0.44)
        dpr = self.devicePixelRatioF()
        for i, (name, ab) in enumerate(self._wackler):
            img = self._bild(name, round(k * dpr))
            if img is None:
                continue
            auf = max(0.0, min(1.0, (t - ab) / 260))             # nacheinander aufploppen
            auf = 1 - (1 - auf) ** 3
            ph = t / 1000 * 2 * math.pi * 0.95 - i * 0.75
            huepf = max(0.0, math.sin(ph)) ** 1.5 * 7 * s
            # Kopf auf der Feder: großer Schwung plus kleines schnelles Nachzittern, jeder etwas anders
            dreh = math.sin(ph * 2 + 0.6) * 15 + math.sin(ph * 5.3 + i * 1.7) * 4.5
            nick = math.sin(ph * 4 + i) * 0.035                  # nickt dabei leicht
            p.save()
            p.setOpacity(stark * auf)
            p.translate(w / 2 + (i - (n - 1) / 2) * platz, mitte + k * 0.5 - huepf)
            p.rotate(dreh)
            p.scale(1 - nick, 1 + nick)
            g = 0.6 + 0.4 * auf
            bb, bh = img.width() / dpr * g, img.height() / dpr * g
            p.drawImage(QRectF(-bb / 2, -k * 0.5 - bh / 2, bb, bh), img)
            p.restore()
        p.setOpacity(stark)
        f = gta_schrift(14.5 * s)
        fm = QFontMetricsF(f)
        text, d = self._stand()[0] if self._stand is not None else ue("Smileys werden geladen …"), 18 * s
        x = (w - d - 10 * s - fm.horizontalAdvance(re.sub(r"\d", "0", text))) / 2     # die Zahl soll nicht zappeln
        y = mitte + (62 * s if n else 0)
        kreis = QRectF(x, y - d / 2, d, d)
        dreh = -(t * 0.36) % 360
        g = QConicalGradient(kreis.center(), dreh)
        g.setColorAt(0, farbe_a(TUERKIS, 255))
        g.setColorAt(0.6, farbe_a("9D86F0", 170))
        g.setColorAt(1, farbe_a("E0559F", 0))
        stift = QPen(QBrush(g), 2.6 * s)
        stift.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(stift)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(kreis, int(dreh * 16), 270 * 16)
        text_malen(p, _T(x + d + 10 * s, y + (fm.ascent() - fm.descent()) / 2, text, f, "DCE2EA"), s, 0.7)
        p.setOpacity(1.0)

    # --- Malen --------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        s = self._s
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h, kopf = self.width(), self.height(), self._kopf()
        r = QRectF(1.5 * s, 1.5 * s, w - 3 * s, h - 3 * s)
        g = QLinearGradient(r.topLeft(), r.bottomRight())        # deckend: der Chat dahinter soll nicht durchscheinen
        g.setColorAt(0, QColor(17, 19, 28, 252))
        g.setColorAt(1, QColor(31, 21, 40, 252))
        p.setPen(QPen(verlauf(r.left(), r.right()), 1.6 * s))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 14 * s, 14 * s)
        fk, fn = gta_schrift(13 * s, "kopf"), gta_schrift(13.5 * s)
        fmk, fmn = QFontMetricsF(fk), QFontMetricsF(fn)
        base = kopf / 2 + 2 * s + (fmk.ascent() - fmk.descent()) / 2
        titel = _T(14 * s, base, ue("SMILEYS"), fk, TUERKIS, verlauf="9D86F0")
        text_malen(p, titel, s, 0.7)
        blende = 1.0
        if self._gruppe < 0 and (self._laedt is not None or self._fertig_um):
            blende = 0.0 if self._laedt is not None else min(1.0, (clock.jetzt() - self._fertig_um) / UEBERGANG)
            self._laden_malen(p, 1.0 - blende)
        # rechts: Name unter der Maus, sonst der markierte
        i = self._drauf if self._drauf >= 0 else self._marke
        if 0 <= i < len(self._felder) and self._gruppe < 0:
            platz = w - 14 * s - (titel.x + titel.breite + 14 * s)
            name = fmn.elidedText(self._felder[i][0], Qt.TextElideMode.ElideRight, platz)
            text_malen(p, _T(w - 14 * s - fmn.horizontalAdvance(name), base, name, fn,
                             "DCE2EA"), s, 0.7)
        p.setClipRect(QRectF(3 * s, kopf, w - 6 * s, self._sicht()))
        p.translate(0, kopf - self._ab)
        p.setOpacity(blende)
        dpr = self.devicePixelRatioF()
        unten = self._ab + self._sicht()
        fkl = gta_schrift(11 * s, "kopf")
        fmkl = QFontMetricsF(fkl)
        for text, y in self._koepfe:
            if y < unten and y + 22 * s > self._ab:
                text_malen(p, _T(14 * s, y + 11 * s + (fmkl.ascent() - fmkl.descent()) / 2, text, fkl, "98A2B3"), s, 0.5)
        for i, (name, f) in enumerate(self._felder):
            if f.top() > unten or f.bottom() < self._ab:
                continue
            innen = f.adjusted(2 * s, 2 * s, -2 * s, -2 * s)
            if i == self._marke:
                p.setPen(QPen(verlauf(innen.left(), innen.right()), 1.4 * s))
                p.setBrush(farbe_a("9D86F0", 46))
                p.drawRoundedRect(innen, 9 * s, 9 * s)
            elif i == self._drauf:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 26))
                p.drawRoundedRect(innen, 9 * s, 9 * s)
            k = round((33 if i == self._drauf else 30) * s)
            if self._gruppe >= 0:
                self._zeichen(p, name, f, k * 0.82)
                continue
            img = self._bild(name, round(k * dpr))
            if img is not None:
                bb, bh = img.width() / dpr, img.height() / dpr
                p.drawImage(QRectF(round(f.center().x() - bb / 2), round(f.center().y() - bh / 2), bb, bh), img)
        p.resetTransform()
        p.setClipping(False)
        p.setOpacity(1.0)
        self._leiste_malen(p)
        if not self._felder and self._laedt is None:
            t = ue("Kein Smiley mit diesem Namen") if self._suche else ue("Auf diesem Server gibt es keine für dich")
            text_malen(p, _T((w - self._leiste() - fmn.horizontalAdvance(t)) / 2, kopf + self._sicht() / 2, t, fn, "98A2B3"), s, 0.7)
        if self._max() > 0:                                      # schmale Laufleiste
            bahn = self._sicht() - 6 * s
            lang = max(24 * s, bahn * self._sicht() / self._hoehe)
            y = kopf + 2 * s + (bahn - lang) * self._ab / self._max()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 60))
            p.drawRoundedRect(QRectF(w - self._leiste() - 10 * s, y, 3.5 * s, lang), 1.7 * s, 1.7 * s)
        p.end()

    @staticmethod
    def _zeichen(p: QPainter, z: str, r: QRectF, px: float) -> None:
        f = QFont("Segoe UI Emoji")
        f.setPixelSize(max(8, round(px)))
        p.setFont(f)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, z)

    def _leiste_malen(self, p: QPainter) -> None:
        s = self._s
        x = self.width() - self._leiste() - 7 * s
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawLine(QPointF(x, self._kopf()), QPointF(x, self._kopf() + self._sicht() - 2 * s))
        for g, r in self._leiste_felder():
            an, drauf = g == self._gruppe, g == self._leiste_drauf
            innen = r.adjusted(3 * s, 2 * s, -3 * s, -2 * s)
            if an or drauf:
                p.setPen(QPen(verlauf(innen.left(), innen.right()), 1.3 * s) if an else Qt.PenStyle.NoPen)
                p.setBrush(farbe_a("9D86F0", 46) if an else QColor(255, 255, 255, 26))
                p.drawRoundedRect(innen, 7 * s, 7 * s)
            p.setOpacity(1.0 if an or drauf else 0.62)
            k = min(r.width(), r.height()) * 0.56
            if g < 0:
                kreis = QRectF(r.center().x() - k / 2, r.center().y() - k / 2, k, k)
                gesicht_malen(p, kreis, QPen(verlauf(kreis.left(), kreis.right()), max(1.3, 1.5 * s)))
            else:
                self._zeichen(p, emojilist.GRUPPEN[g][0], r, k)
            p.setOpacity(1.0)
