"""Teleporter-Fenster (1.9.0, Wunsch 01.01.: „nicht im Chat, ein eigenes Fenster links“): steht bei T links über GTA und zeigt alle
Ziele. Klick = los, Mausrad blättert, am Kopf lässt es sich verschieben. Zu sehen nur, wenn die Skripte freigeschaltet sind. Es nimmt nie
den Fokus – geschrieben wird weiter im Chat.
1.8.7 (Wunsch 01.01.: „Überschriften hervorheben, richtig geiles Design“): jede Kategorie mit Abzeichen, darunter Kacheln zu zweit.
1.8.11 (Wunsch 01.01.: „leicht wie der Chat“, „Hovern sicher und stabil“): leichtes Glas, Schrift mit Kontur und der Verlauf des
Schreibfelds, in beiden Themen gleich. Die Maus fragt das Fenster selbst ab, statt auf Windows-Meldungen zu warten (die über GTA
ausbleiben), und gezeichnet wird aus drei fertigen Bildern: Grund, Kacheln, leuchtende Kacheln."""
from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QCursor, QFontMetricsF, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from Lib import clock, ini, language, teleporticons
from Lib.chatoverlay import KARTE_DICH, TUERKIS, _T, _Zeiger, farbe_a, gta_schrift, text_malen
from Lib.language import ue
from Module import teleport

LAGE = (.014, .1)                                        # links oben, Anteil des GTA-Bilds; die Minimap unten bleibt frei
BREIT, HOCH = 350, .64                                   # Breite bei 1080 Zeilen, größte Höhe als Anteil
KOPF, KATEGORIE, KACHEL, LUECKE, LUFT = 50, 30, 42, 6, 9   # Höhen bei 1080 Zeilen; LUFT = Abstand vor der nächsten Kategorie
VIOLETT = KARTE_DICH[1]
AN, AUS, GLEITEN = 70, 160, 90                           # ms: Kachel leuchtet auf, klingt ab; das Blättern gleitet


def _verlauf(x0: float, x1: float, a: int = 255) -> QBrush:
    """Türkis – Violett – Pink wie der Rand des Schreibfelds"""
    g = QLinearGradient(x0, 0, x1, 0)
    for i, f in enumerate(KARTE_DICH):
        g.setColorAt(i / 2, farbe_a(f, a))
    return QBrush(g)


def _schreiben(p: QPainter, x: float, y: float, text: str, schrift, farbe: str, s: float, verlauf=None, kontur: float = .75) -> None:
    text_malen(p, _T(x, y, text, schrift, farbe, verlauf=verlauf), s, kontur)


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
        self._licht, self._zuletzt, self._ziel_ab = {}, 0.0, 0.0   # Kachel -> 0…1, wie hell sie gerade leuchtet
        self._bilder = None                              # (Grund, Kacheln, leuchtende Kacheln)
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._uhr.timeout.connect(self._tick)
        self._blende = QPropertyAnimation(self, b"windowOpacity", self)
        self._blende.setDuration(120)
        self._blende.setEasingCurve(QEasingCurve.Type.OutCubic)

    def auf(self, r, s: float) -> None:
        """r = GTA-Bild (x, y, b, h)"""
        self._s, self._ab, self._ziel_ab, self._drauf, self._ziele, self._gta = s, 0.0, 0.0, None, _gruppiert(teleport.ziele()), r
        self._bilder = None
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
        self._zuletzt = clock.jetzt()
        self._uhr.start(max(4, round(1000 / max(60.0, self.screen().refreshRate()))))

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
        self._ziel_ab = max(0.0, min(self._inhalt - self._sicht().height(), self._ziel_ab + px))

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
        """Was liegt hier? Die Lücken zwischen den Kacheln gehören je zur Hälfte dazu, sonst flackert es beim Hinüberfahren."""
        if self.lesen_feld().contains(pos):
            return "lesen"
        if not self._sicht().contains(pos):
            return None
        k = (LUECKE / 2 + .5) * self._s
        return next((i for i in range(len(self._ziele)) if self.feld(i).adjusted(-k, -k, k, k).contains(pos)), None)

    # --- Maus
    def _tick(self) -> None:
        """Läuft, solange das Fenster offen ist. Gezeichnet wird nur, wenn sich etwas ändert."""
        jetzt = clock.jetzt()
        ms, self._zuletzt = min(50.0, jetzt - self._zuletzt), jetzt
        if self._zug is None:
            self._maus(QPointF(self.mapFromGlobal(QCursor.pos())))
        if self._ab != self._ziel_ab:
            rest = self._ziel_ab - self._ab
            self._ab = self._ziel_ab if abs(rest) < .5 else self._ab + rest * min(1.0, ms / GLEITEN * 2.2)
            self.update()
        for i in {*self._licht, *([self._drauf] if isinstance(self._drauf, int) else [])}:
            alt = self._licht.get(i, 0.0)
            neu = min(1.0, max(.45, alt) + ms / AN) if i == self._drauf else alt - ms / AUS
            if neu != alt:
                self._licht[i] = neu
                self.update(self.feld(i).adjusted(-3, -3, 3, 3).toAlignedRect())
            if neu <= 0:
                del self._licht[i]

    def _maus(self, pos: QPointF) -> None:
        d = self._bei(pos)
        if d != self._drauf:
            if "lesen" in (d, self._drauf):
                self.update(self.lesen_feld().adjusted(-3, -3, 3, 3).toAlignedRect())
            self._drauf = d
            self.setCursor(Qt.CursorShape.ArrowCursor if d is None else Qt.CursorShape.PointingHandCursor)

    def mouseMoveEvent(self, e) -> None:
        if self._zug is not None:
            p = e.globalPosition() - self._zug
            self._hin(p.x(), p.y())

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
        if self._bilder is None:
            self._bilder = self._malen()
        grund, kacheln, hell = self._bilder
        p = QPainter(self)
        p.drawPixmap(0, 0, grund)
        self._knopf(p)
        if kacheln is None:
            return
        sicht, dpr = self._sicht(), self.devicePixelRatioF()
        oben = QPointF(0, sicht.y() - self._ab)
        p.setClipRect(QRectF(0, sicht.y(), self.width(), sicht.height()), Qt.ClipOperation.IntersectClip)
        p.drawPixmap(oben, kacheln)
        for i, v in self._licht.items():
            r = self._kacheln[i].translated(sicht.x(), 0).adjusted(-2, -2, 2, 2)
            p.setOpacity(v)
            p.drawPixmap(r.translated(oben), hell, QRectF(r.topLeft() * dpr, r.size() * dpr))
        p.setOpacity(1.0)
        p.setClipping(False)
        self._rollbalken(p, sicht)

    def _leer(self, hoch: float) -> tuple:
        """-> (Bild, Maler darauf)"""
        dpr = self.devicePixelRatioF()
        bild = QPixmap(round(self.width() * dpr), max(1, round(hoch * dpr)))
        bild.setDevicePixelRatio(dpr)
        bild.fill(Qt.GlobalColor.transparent)
        p = QPainter(bild)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        return bild, p

    def _malen(self) -> tuple:
        s = self._s
        grund, p = self._leer(self.height())
        self._glas(p)
        _schreiben(p, 14 * s, 34 * s, ue("TELEPORT"), gta_schrift(24 * s, "kopf"), TUERKIS, s, VIOLETT)
        if not self._ziele:
            p.setFont(gta_schrift(15 * s))
            p.setPen(QColor("#DCE2EA"))
            p.drawText(self._sicht().adjusted(2 * s, 4 * s, -2 * s, 0), int(Qt.TextFlag.TextWordWrap),
                       ue("Noch keine Ziele. Der Hub liest sie aus GTA: deine eigenen Captures und die, die du gespeichert hast. Klick auf „Neu einlesen“."))
            p.end()
            return grund, None, None
        p.end()
        x = self._sicht().x()
        kacheln, p = self._leer(self._inhalt + 2)
        for r, g, zahl in self._koepfe:
            self._kategorie(p, r.translated(x, 0), g, zahl)
        for r, z in zip(self._kacheln, self._ziele):
            self._kachel(p, r.translated(x, 0), z, False)
        p.end()
        hell, p = self._leer(self._inhalt + 2)
        for r, z in zip(self._kacheln, self._ziele):
            self._kachel(p, r.translated(x, 0), z, True)
        p.end()
        return grund, kacheln, hell

    def _glas(self, p: QPainter) -> None:
        """Leichtes Glas: GTA scheint durch, links etwas dichter. Der Rand ist der des Schreibfelds, nur zarter."""
        s, r = self._s, QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(0, 0, r.width(), 0)
        g.setColorAt(0, QColor(13, 16, 24, 200))
        g.setColorAt(1, QColor(24, 18, 34, 172))
        p.setBrush(QBrush(g))
        p.setPen(QPen(_verlauf(r.left(), r.right(), 120), max(1.0, 1.2 * s)))
        p.drawRoundedRect(r, 14 * s, 14 * s)

    def _knopf(self, p: QPainter) -> None:
        s, r, an = self._s, self.lesen_feld(), self._drauf == "lesen"
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(_verlauf(r.left(), r.right()) if an else QColor(255, 255, 255, 60), max(1.0, 1.2 * s)))
        p.setBrush(QColor(255, 255, 255, 30 if an else 12))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(gta_schrift(13 * s))
        p.setPen(QColor("#FFFFFF" if an else "#C9D1DC"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, ue("Neu einlesen"))

    def _kategorie(self, p: QPainter, r: QRectF, g: str, zahl: int) -> None:
        """Abzeichen, großer Name, zarte Linie und wie viele Ziele es sind"""
        s, y = self._s, r.top() + 13 * self._s
        zeichen = QRectF(r.x() + 1 * s, y - 10 * s, 20 * s, 20 * s)
        teleporticons.malen(p, zeichen.translated(0, 1.2 * s), g, QColor(0, 0, 0, 150))
        teleporticons.malen(p, zeichen, g, farbe_a(TUERKIS, 255))
        f, fz = gta_schrift(21 * s, "kopf"), gta_schrift(14 * s, "fett")
        bz = QFontMetricsF(fz).horizontalAdvance(str(zahl))
        name = QFontMetricsF(f).elidedText(g or ue("ANDERE"), Qt.TextElideMode.ElideRight, r.width() - 60 * s - bz)
        x = zeichen.right() + 8 * s
        _schreiben(p, x, y + 7.5 * s, name, f, "FFFFFF", s)
        _schreiben(p, r.right() - bz - 2 * s, y + 5 * s, str(zahl), fz, "C9D1DC", s, kontur=.5)
        x += QFontMetricsF(f).horizontalAdvance(name) + 10 * s
        ende = r.right() - bz - 11 * s
        if ende > x:
            g2 = QLinearGradient(x, 0, ende, 0)
            g2.setColorAt(0, farbe_a(TUERKIS, 130))
            g2.setColorAt(1, farbe_a(VIOLETT, 0))
            p.fillRect(QRectF(x, y - .75 * s, ende - x, max(1.0, 1.5 * s)), QBrush(g2))

    def _kachel(self, p: QPainter, r: QRectF, z: dict, hell: bool) -> None:
        s, innen = self._s, r.adjusted(.75, .75, -.75, -.75)
        if hell:                                         # dunkler Grund, damit die Schrift darunter nicht durchscheint
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 24, 38, 255))
            p.drawRoundedRect(innen, 10 * s, 10 * s)
        p.setPen(QPen(_verlauf(r.left(), r.right()), 1.6 * s) if hell else QPen(QColor(255, 255, 255, 34), 1))
        g = QLinearGradient(innen.topLeft(), innen.topRight())
        g.setColorAt(0, farbe_a(TUERKIS, 120))
        g.setColorAt(1, farbe_a(VIOLETT, 130))
        p.setBrush(QBrush(g) if hell else QColor(255, 255, 255, 17))
        p.drawRoundedRect(innen, 10 * s, 10 * s)
        x, b = r.x() + 11 * s, r.width() - (36 if hell else 20) * s
        f1, f2 = gta_schrift(16 * s, "fett"), gta_schrift(12.5 * s)
        _schreiben(p, x, r.y() + 18.5 * s, QFontMetricsF(f1).elidedText(teleport.name(z), Qt.TextElideMode.ElideRight, b), f1, "FFFFFF", s)
        _schreiben(p, x, r.y() + 33.5 * s, QFontMetricsF(f2).elidedText(z["area"], Qt.TextElideMode.ElideRight, b), f2, "F1FAFC" if hell else "D0D8E3", s, kontur=.4)
        if hell:
            m = QPointF(r.right() - 14 * s, r.center().y())
            p.setPen(QPen(QColor("#FFFFFF"), 2.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline([m + QPointF(-3 * s, -5 * s), m + QPointF(2 * s, 0), m + QPointF(-3 * s, 5 * s)])

    def _rollbalken(self, p: QPainter, sicht: QRectF) -> None:
        """Nur wenn nicht alles hineinpasst: schmaler Balken am Rand"""
        if self._inhalt <= sicht.height() + 1:
            return
        s = self._s
        h = max(24 * s, sicht.height() * sicht.height() / self._inhalt)
        y = sicht.top() + (sicht.height() - h) * self._ab / (self._inhalt - sicht.height())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe_a(TUERKIS, 150))
        p.drawRoundedRect(QRectF(sicht.right() + 4 * s, y, 3 * s, h), 1.5 * s, 1.5 * s)
