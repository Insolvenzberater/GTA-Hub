"""Teleporter-Fenster (1.9.0, Wunsch 01.01.: „nicht im Chat, ein eigenes Fenster links“): steht bei T links über GTA und zeigt alle
Ziele. Klick = los, Mausrad blättert, am Kopf lässt es sich verschieben. Zu sehen nur, wenn die Skripte freigeschaltet sind. Es nimmt nie
den Fokus – geschrieben wird weiter im Chat."""
from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QColor, QCursor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QWidget

from Lib import ini, language
from Lib.chatoverlay import _Zeiger, gta_schrift
from Lib.language import ue
from Lib.smileypanel import verlauf
from Module import teleport

LAGE = (.014, .1)                                        # links oben, Anteil des GTA-Bilds; die Minimap unten bleibt frei
BREIT, HOCH = 290, .58                                   # Breite bei 1080 Zeilen, größte Höhe als Anteil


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
        self._blende = QPropertyAnimation(self, b"windowOpacity", self)
        self._blende.setDuration(120)
        self._blende.setEasingCurve(QEasingCurve.Type.OutCubic)

    def auf(self, r, s: float) -> None:
        """r = GTA-Bild (x, y, b, h)"""
        self._s, self._ab, self._drauf, self._ziele, self._gta = s, 0.0, None, _gruppiert(teleport.ziele()), r
        h = min(self._kopf() + max(2.2 * self._zh(), self._hoch()) + 9 * s, r[3] * HOCH)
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
        self.hide()

    def rad(self, delta: int) -> bool:
        """Mausrad aus dem Maus-Hook: True, wenn die Maus über der Tafel steht"""
        if not self.isVisible() or not self.geometry().contains(QCursor.pos()):
            return False
        self.rollen(-delta / 120 * self._zh())
        return True

    def rollen(self, px: float) -> None:
        self._ab = max(0.0, min(self._hoch() - self._sicht().height(), self._ab + px))
        self.update()

    # --- Lage
    def _kopf(self) -> float:
        return 32 * self._s

    def _zh(self) -> float:
        return 40 * self._s

    def _sicht(self) -> QRectF:
        return QRectF(8 * self._s, self._kopf(), self.width() - 16 * self._s, self.height() - self._kopf() - 7 * self._s)

    def _koepfe(self, bis: int) -> int:
        """So viele Gruppen-Überschriften stehen bis einschließlich Ziel Nummer bis"""
        g = [teleport.gruppe(z) for z in self._ziele[:bis + 1]]
        return sum((i == 0 or g[i - 1] != x) and bool(x or i) for i, x in enumerate(g))

    def _hoch(self) -> float:
        return len(self._ziele) * self._zh() + self._koepfe(len(self._ziele)) * self._gh()

    def _gh(self) -> float:
        return 21 * self._s

    def feld(self, i: int) -> QRectF:
        r, s = self._sicht(), self._s
        return QRectF(r.x(), r.y() + i * self._zh() + self._koepfe(i) * self._gh() - self._ab + 2 * s, r.width(), self._zh() - 4 * s)

    def lesen_feld(self) -> QRectF:
        b = QFontMetricsF(gta_schrift(13 * self._s)).horizontalAdvance(ue("Neu einlesen")) + 18 * self._s
        return QRectF(self.width() - b - 10 * self._s, 6 * self._s, b, 22 * self._s)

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
            self.setCursor(Qt.CursorShape.ArrowCursor if d is None else Qt.CursorShape.PointingHandCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._drauf = None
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
        s, w, h = self._s, self.width(), self.height()
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(14, 16, 22, 244))
        p.drawRoundedRect(QRectF(.5, .5, w - 1, h - 1), 12 * s, 12 * s)
        weiss, grau = QColor(238, 242, 248), QColor(150, 160, 176)
        _schreiben(p, 14 * s, 22 * s, ue("TELEPORT"), gta_schrift(13 * s, "fett"), grau)
        r, an = self.lesen_feld(), self._drauf == "lesen"
        p.setPen(QPen(QColor(255, 255, 255, 110 if an else 50), 1))
        p.setBrush(QColor(255, 255, 255, 26 if an else 10))
        p.drawRoundedRect(r, 7 * s, 7 * s)
        _schreiben(p, r.x() + 9 * s, r.y() + 15.5 * s, ue("Neu einlesen"), gta_schrift(13 * s), weiss if an else grau)
        if not self._ziele:
            p.setFont(gta_schrift(14 * s))
            p.setPen(grau)
            p.drawText(self._sicht().adjusted(6 * s, 2 * s, -6 * s, 0), int(Qt.TextFlag.TextWordWrap),
                       ue("Noch keine Ziele. Der Hub liest sie aus GTA: deine eigenen Captures und die, die du gespeichert hast. Klick auf „Neu einlesen“."))
            return
        p.setClipRect(self._sicht())
        f1, f2 = gta_schrift(15.5 * s, "fett"), gta_schrift(12.5 * s)
        for i, z in enumerate(self._ziele):
            r, an = self.feld(i), self._drauf == i
            g = teleport.gruppe(z)
            if (g or i) and (i == 0 or teleport.gruppe(self._ziele[i - 1]) != g):
                _schreiben(p, r.x() + 4 * s, r.y() - 7 * s, g or ue("ANDERE"), gta_schrift(12.5 * s, "fett"), grau)
            if r.bottom() < self._kopf() or r.top() > h:
                continue
            p.setPen(QPen(verlauf(r.left(), r.right()), 1.3 * s) if an else QPen(QColor(255, 255, 255, 24), 1))
            p.setBrush(QColor(255, 255, 255, 24 if an else 9))
            p.drawRoundedRect(r, 8 * s, 8 * s)
            b = r.width() - 20 * s
            _schreiben(p, r.x() + 10 * s, r.y() + 16 * s, QFontMetricsF(f1).elidedText(teleport.name(z), Qt.TextElideMode.ElideRight, b), f1, weiss)
            _schreiben(p, r.x() + 10 * s, r.y() + 30 * s, QFontMetricsF(f2).elidedText(z["area"], Qt.TextElideMode.ElideRight, b), f2, grau)
