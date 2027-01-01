"""Teleporter-Fenster (1.9.0, Wunsch 01.01.: „nicht im Chat, ein eigenes Fenster links“): steht bei T links über GTA und zeigt alle
Ziele. Klick = los, Mausrad blättert, am Kopf lässt es sich verschieben. Zu sehen nur, wenn die Skripte freigeschaltet sind. Es nimmt nie
den Fokus – geschrieben wird weiter im Chat.
1.8.7 (Wunsch 01.01.: „Überschriften hervorheben, richtig geiles Design“): Glas und Rahmen wie die Commend-Karte, jede Kategorie mit
Abzeichen, darunter Kacheln zu zweit. Die Kachel unter der Maus leuchtet im Hub-Verlauf auf."""
from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QCursor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from Lib import clock, ini, language, teleporticons
from Lib.chatoverlay import BLAU, KARTE_GLAS, KARTE_NACHT, PETROL, PETROL2, TUERKIS, _Zeiger, farbe_a, gta_schrift
from Lib.language import ue
from Module import teleport

LAGE = (.014, .1)                                        # links oben, Anteil des GTA-Bilds; die Minimap unten bleibt frei
BREIT, HOCH = 350, .64                                   # Breite bei 1080 Zeilen, größte Höhe als Anteil
KOPF, KATEGORIE, KACHEL, LUECKE, LUFT = 50, 30, 42, 6, 9   # Höhen bei 1080 Zeilen; LUFT = Abstand vor der nächsten Kategorie
F1, F2 = (PETROL, PETROL2) if KARTE_NACHT else (TUERKIS, BLAU)
WEISS, GRAU, DUNKEL = QColor(240, 245, 250), QColor(158, 170, 184), QColor(4, 20, 18)
LEUCHTEN = 110                                           # ms: so lange blendet eine Kachel auf und ab


def _verlauf(r: QRectF, a: int = 255, b: int | None = None) -> QBrush:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, farbe_a(F1, a))
    g.setColorAt(1, farbe_a(F2, a if b is None else b))
    return QBrush(g)


def _misch(a: QColor, b: QColor, k: float) -> QColor:
    return QColor(*(round(x + (y - x) * k) for x, y in zip(a.getRgb(), b.getRgb())))


def _schreiben(p: QPainter, x: float, y: float, text: str, schrift, farbe) -> None:
    p.setFont(schrift)
    p.setPen(farbe)
    p.drawText(QPointF(x, y), text)


def _gruppiert(ziele: list) -> list:
    """Gleiche Art beieinander („MC - …“, „CEO - …“), sonst in der Reihenfolge aus GTA. Was keine Art hat, kommt zuletzt."""
    arten = list(dict.fromkeys(teleport.gruppe(z) for z in ziele))
    return sorted(ziele, key=lambda z: (not teleport.gruppe(z), arten.index(teleport.gruppe(z))))


class OrtTafel(_Zeiger, QWidget):
    def __init__(self, gewaehlt):
        """gewaehlt(Ziel) – None = Jobliste neu einlesen"""
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("GTA Hub Teleporter")
        self.setMouseTracking(True)
        self._gewaehlt, self._ziele, self._s, self._ab, self._drauf = gewaehlt, [], 1.0, 0.0, None
        self._gta, self._zug = (0, 0, 1920, 1080), None
        self._koepfe, self._kacheln, self._inhalt = [], [], 0.0
        self._licht, self._zuletzt = {}, 0.0             # Kachel -> 0…1, wie hell sie gerade leuchtet
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._uhr.timeout.connect(self._tick)
        self._blende = QPropertyAnimation(self, b"windowOpacity", self)
        self._blende.setDuration(120)
        self._blende.setEasingCurve(QEasingCurve.Type.OutCubic)

    def auf(self, r, s: float) -> None:
        """r = GTA-Bild (x, y, b, h)"""
        self._s, self._ab, self._drauf, self._ziele, self._gta = s, 0.0, None, _gruppiert(teleport.ziele()), r
        self._licht.clear()
        self._legen()
        h = min(self._kopf() + max(96 * s, self._inhalt) + 12 * s, r[3] * HOCH)
        ax, ay = self._lage()
        self.resize(round(BREIT * s), round(h))
        self._hin(r[0] + ax * r[2], r[1] + ay * r[3])
        self._blende.stop()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._blende.setStartValue(0.0)
        self._blende.setEndValue(1.0)
        self._blende.start()

    @staticmethod
    def _lage() -> tuple:
        try:
            x, y = (float(v) for v in ini.lesen(language.INI, "Teleporter", "Lage", "").split(","))
            return x, y
        except ValueError:
            return LAGE

    def _hin(self, x: float, y: float) -> None:
        """Immer ganz im GTA-Bild"""
        gx, gy, gb, gh = self._gta
        self.move(round(max(gx, min(gx + gb - self.width(), x))), round(max(gy, min(gy + gh - self.height(), y))))

    def zu(self) -> None:
        self._blende.stop()
        self._uhr.stop()
        self.hide()

    def rad(self, delta: int) -> bool:
        """Mausrad aus dem Maus-Hook: True, wenn die Maus über der Tafel steht"""
        if not self.isVisible() or not self.geometry().contains(QCursor.pos()):
            return False
        self.rollen(-delta / 120 * (KACHEL + LUECKE) * self._s)
        return True

    def rollen(self, px: float) -> None:
        self._ab = max(0.0, min(self._inhalt - self._sicht().height(), self._ab + px))
        self.update()

    # --- Lage
    def _kopf(self) -> float:
        return KOPF * self._s

    def _sicht(self) -> QRectF:
        return QRectF(12 * self._s, self._kopf(), self.width() - 24 * self._s, self.height() - self._kopf() - 12 * self._s)

    def _legen(self) -> None:
        """Kategorien und Kacheln anordnen: zu zweit nebeneinander, eine übrige nimmt die ganze Breite"""
        s, b, y = self._s, (BREIT - 24) * self._s, 0.0
        self._koepfe, self._kacheln = [], []
        gruppen = {}
        for z in self._ziele:
            gruppen.setdefault(teleport.gruppe(z), []).append(z)
        halb = (b - LUECKE * s) / 2
        for g, ziele in gruppen.items():
            y += LUFT * s if y else 0
            if g or len(gruppen) > 1:
                self._koepfe.append((QRectF(0, y, b, KATEGORIE * s), g, len(ziele)))
                y += KATEGORIE * s
            for i in range(len(ziele)):
                allein = i % 2 == 0 and i == len(ziele) - 1
                self._kacheln.append(QRectF((halb + LUECKE * s) * (i % 2), y, b if allein else halb, KACHEL * s))
                if i % 2 or allein:
                    y += (KACHEL + LUECKE) * s
            y -= LUECKE * s
        self._inhalt = y

    def _hier(self, r: QRectF) -> QRectF:
        sicht = self._sicht()
        return r.translated(sicht.x(), sicht.y() - self._ab)

    def feld(self, i: int) -> QRectF:
        return self._hier(self._kacheln[i])

    def lesen_feld(self) -> QRectF:
        b = QFontMetricsF(gta_schrift(13 * self._s)).horizontalAdvance(ue("Neu einlesen")) + 20 * self._s
        return QRectF(self.width() - b - 12 * self._s, 13 * self._s, b, 25 * self._s)

    def _bei(self, pos):
        if self.lesen_feld().contains(pos):
            return "lesen"
        return next((i for i in range(len(self._ziele)) if self._sicht().contains(pos) and self.feld(i).contains(pos)), None)

    # --- Maus
    def mouseMoveEvent(self, e) -> None:
        if self._zug is not None:
            p = e.globalPosition() - self._zug
            self._hin(p.x(), p.y())
            return
        d = self._bei(e.position())
        if d != self._drauf:
            self._drauf = d
            self._leuchten()
            self.setCursor(Qt.CursorShape.ArrowCursor if d is None else Qt.CursorShape.PointingHandCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._drauf = None
        self._leuchten()

    def _leuchten(self) -> None:
        if not self._uhr.isActive():
            self._zuletzt = clock.jetzt()
            self._uhr.start(max(4, round(1000 / max(60.0, self.screen().refreshRate()))))
        self.update()

    def _tick(self) -> None:
        jetzt = clock.jetzt()
        k, self._zuletzt = (jetzt - self._zuletzt) / LEUCHTEN, jetzt
        for i in {*self._licht, *([self._drauf] if isinstance(self._drauf, int) else [])}:
            self._licht[i] = max(0.0, min(1.0, self._licht.get(i, 0.0) + (k if i == self._drauf else -k)))
        self._licht = {i: v for i, v in self._licht.items() if v > 0}
        if all(v == 1 and i == self._drauf for i, v in self._licht.items()):
            self._uhr.stop()
        self.update()

    def mousePressEvent(self, e) -> None:
        d = self._bei(e.position())
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if d is not None:
            self._gewaehlt(None if d == "lesen" else self._ziele[d])
        elif e.position().y() < self._kopf():            # am Kopf ziehen
            self._zug = e.globalPosition() - QPointF(self.pos())

    def mouseReleaseEvent(self, e) -> None:
        if self._zug is not None:
            self._zug = None
            gx, gy, gb, gh = self._gta
            ini.schreiben(language.INI, "Teleporter", "Lage", f"{(self.x() - gx) / gb:.4f},{(self.y() - gy) / gh:.4f}")

    # --- Bild
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self._s
        self._glas(p)
        self._titel(p)
        sicht = self._sicht()
        if not self._ziele:
            p.setFont(gta_schrift(15 * s))
            p.setPen(GRAU)
            p.drawText(sicht.adjusted(2 * s, 4 * s, -2 * s, 0), int(Qt.TextFlag.TextWordWrap),
                       ue("Noch keine Ziele. Der Hub liest sie aus GTA: deine eigenen Captures und die, die du gespeichert hast. Klick auf „Neu einlesen“."))
            return
        p.setClipRect(sicht.adjusted(-2 * s, 0, 2 * s, 0))
        for r, g, zahl in self._koepfe:
            r = self._hier(r)
            if r.bottom() > sicht.top() and r.top() < sicht.bottom():
                self._kategorie(p, r, g, zahl)
        for i, z in enumerate(self._ziele):
            r = self.feld(i)
            if r.bottom() > sicht.top() and r.top() < sicht.bottom():
                self._kachel(p, r, z, self._licht.get(i, 0.0))
        p.setClipping(False)
        self._rollbalken(p, sicht)

    def _glas(self, p: QPainter) -> None:
        """Wie die Commend-Karte: dunkles Glas, Schein von oben links, Rahmen im Hub-Verlauf"""
        s, r = self._s, QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(*KARTE_GLAS[0][:3], 250))
        g.setColorAt(1, QColor(*KARTE_GLAS[1][:3], 250))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 16 * s, 16 * s)
        g = QLinearGradient(0, 0, r.width() * .5, 150 * s)
        g.setColorAt(0, farbe_a(F1, 52))
        g.setColorAt(1, farbe_a(F1, 0))
        p.setBrush(QBrush(g))
        p.setPen(QPen(_verlauf(r, 235, 150), max(1.5, 2 * s)))
        p.drawRoundedRect(r, 16 * s, 16 * s)

    def _titel(self, p: QPainter) -> None:
        s, f = self._s, gta_schrift(25 * self._s, "kopf")
        b = QFontMetricsF(f).horizontalAdvance(ue("TELEPORT"))
        form = QPainterPath()
        form.addText(QPointF(14 * s, 34 * s), f, ue("TELEPORT"))
        p.fillPath(form, _verlauf(QRectF(14 * s, 14 * s, b, 22 * s)))
        r, an = self.lesen_feld(), self._drauf == "lesen"
        p.setPen(QPen(farbe_a(F1, 230 if an else 90), max(1.0, 1.2 * s)))
        p.setBrush(farbe_a(F1, 50 if an else 14))
        p.drawRoundedRect(r, 8 * s, 8 * s)
        p.setFont(gta_schrift(13 * s))
        p.setPen(WEISS if an else GRAU)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, ue("Neu einlesen"))

    def _kategorie(self, p: QPainter, r: QRectF, g: str, zahl: int) -> None:
        """Abzeichen, großer Name, Linie bis zum Rand und wie viele Ziele es sind"""
        s, y = self._s, r.top() + 13 * self._s
        kreis = QRectF(r.x(), y - 12 * s, 24 * s, 24 * s)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_verlauf(kreis))
        p.drawRoundedRect(kreis, 7 * s, 7 * s)
        teleporticons.malen(p, kreis.adjusted(4.5 * s, 4.5 * s, -4.5 * s, -4.5 * s), g, DUNKEL)
        f, fz = gta_schrift(21 * s, "kopf"), gta_schrift(14 * s, "fett")
        bz = QFontMetricsF(fz).horizontalAdvance(str(zahl))
        name = QFontMetricsF(f).elidedText(g or ue("ANDERE"), Qt.TextElideMode.ElideRight, r.width() - 60 * s - bz)
        x = kreis.right() + 9 * s
        _schreiben(p, x, y + 7.5 * s, name, f, WEISS)
        _schreiben(p, r.right() - bz - 2 * s, y + 5 * s, str(zahl), fz, farbe_a(F1, 255))
        x += QFontMetricsF(f).horizontalAdvance(name) + 10 * s
        ende = r.right() - bz - 11 * s
        if ende > x:
            g2 = QLinearGradient(x, 0, ende, 0)
            g2.setColorAt(0, farbe_a(F1, 150))
            g2.setColorAt(1, farbe_a(F2, 20))
            p.fillRect(QRectF(x, y - .75 * s, ende - x, max(1.0, 1.5 * s)), QBrush(g2))

    def _kachel(self, p: QPainter, r: QRectF, z: dict, licht: float) -> None:
        s = self._s
        innen = r.adjusted(.75, .75, -.75, -.75)
        p.setPen(QPen(QColor(255, 255, 255, 46), 1))
        p.setBrush(QColor(255, 255, 255, 20))
        p.drawRoundedRect(innen, 9 * s, 9 * s)
        if licht:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_verlauf(r, round(255 * licht)))
            p.drawRoundedRect(r, 9 * s, 9 * s)
        x, b = r.x() + 11 * s, r.width() - 20 * s - 16 * s * licht
        f1, f2 = gta_schrift(16 * s, "fett"), gta_schrift(12.5 * s)
        _schreiben(p, x, r.y() + 18.5 * s, QFontMetricsF(f1).elidedText(teleport.name(z), Qt.TextElideMode.ElideRight, b), f1, _misch(WEISS, DUNKEL, licht))
        _schreiben(p, x, r.y() + 33.5 * s, QFontMetricsF(f2).elidedText(z["area"], Qt.TextElideMode.ElideRight, b), f2, _misch(GRAU, DUNKEL, licht))
        if licht:                                        # Pfeil gleitet von links herein
            m = QPointF(r.right() - 13 * s - 6 * s * (1 - licht), r.center().y())
            farbe = QColor(DUNKEL)
            farbe.setAlphaF(licht)
            p.setPen(QPen(farbe, 2.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([m + QPointF(-3 * s, -5 * s), m + QPointF(2 * s, 0), m + QPointF(-3 * s, 5 * s)])

    def _rollbalken(self, p: QPainter, sicht: QRectF) -> None:
        """Nur wenn nicht alles hineinpasst: schmaler Balken am Rand"""
        if self._inhalt <= sicht.height() + 1:
            return
        s = self._s
        h = max(24 * s, sicht.height() * sicht.height() / self._inhalt)
        y = sicht.top() + (sicht.height() - h) * self._ab / (self._inhalt - sicht.height())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe_a(F1, 170))
        p.drawRoundedRect(QRectF(sicht.right() + 4 * s, y, 3 * s, h), 1.5 * s, 1.5 * s)
