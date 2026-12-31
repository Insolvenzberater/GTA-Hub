"""1.7.0 (Wunsch 29.12.: „ein Bild-Button, sodass man ingame direkt einen Screenshot machen kann“): Kamera-Knopf im Chatfeld.

Klick: Das GTA-Bild von diesem Moment steht still, man zieht den Bereich auf, danach hängt er am Chatfeld. Das Bild kommt
direkt aus GTA – Chat und andere Overlays des Hubs sind nie mit drauf."""
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import vision, winapi
from .chatoverlay import TUERKIS, _T, _Zeiger, gta_schrift, text_malen
from .language import ue
from .smileypanel import SmileyKnopf, verlauf

BREIT_MAX = 2560                         # px: größer wird es nicht verschickt
KLEINSTES = 8                            # px: darunter war es nur ein Klick


def aufnehmen(gta: int):
    """GTA-Bild als QImage oder None (minimiert)."""
    a = vision.fenster(gta) if gta and winapi.existiert(gta) else None
    if a is None:
        return None
    h, b = a.bgra.shape[:2]
    return QImage(a.bgra.tobytes(), b, h, b * 4, QImage.Format.Format_RGB32).copy()


def verpacken(bild: QImage) -> tuple:
    """-> (PNG, DIB) für die Zwischenablage"""
    if bild.width() > BREIT_MAX:
        bild = bild.scaledToWidth(BREIT_MAX, Qt.TransformationMode.SmoothTransformation)
    bild = bild.convertToFormat(QImage.Format.Format_RGB32)

    def als(art: str) -> bytes:
        roh = QByteArray()
        puffer = QBuffer(roh)
        puffer.open(QIODevice.OpenModeFlag.WriteOnly)
        bild.save(puffer, art)
        return bytes(roh)
    return als("PNG"), als("BMP")[14:]           # BMP ohne Dateikopf = DIB


class KameraKnopf(SmileyKnopf):
    def _form(self, p: QPainter, r: QRectF, stift: QPen) -> None:
        b, w = r.width(), stift.widthF()
        g = r.adjusted(-b * 0.06, b * 0.16, b * 0.06, -b * 0.06)
        weg = QPainterPath()
        weg.addRoundedRect(g, b * 0.17, b * 0.17)
        buckel = QPainterPath()
        buckel.addRoundedRect(QRectF(r.center().x() - b * 0.2, g.top() - b * 0.14, b * 0.4, b * 0.3), b * 0.08, b * 0.08)
        p.setPen(stift)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(weg.united(buckel).simplified())
        p.drawEllipse(QPointF(g.center().x(), g.center().y() + w * 0.2), b * 0.19, b * 0.19)


class Ausschnitt(_Zeiger, QWidget):
    """Liegt über GTA: stehendes Bild, Bereich aufziehen. fertig(QImage oder None)."""

    def __init__(self, bild: QImage, rechteck, s: float, fertig):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("GTA Hub Screenshot")
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(*(int(v) for v in rechteck))
        self._bild, self._s, self._fertig, self._ab, self._bis = bild, s, fertig, None, None

    _IDC = {**_Zeiger._IDC, Qt.CursorShape.CrossCursor: 32515}

    def auf(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        winapi.aktivieren(int(self.winId()))
        self.setFocus()

    def bereich(self) -> QRectF:
        return QRectF(self._ab, self._bis).normalized().intersected(QRectF(self.rect())) if self._ab is not None else QRectF()

    def _ende(self, r) -> None:
        fertig, self._fertig = self._fertig, None
        if fertig is None:
            return
        f = self._bild.width() / max(1, self.width())
        fertig(None if r is None else self._bild.copy(QRectF(r.x() * f, r.y() * f, r.width() * f, r.height() * f).toRect()))
        self.close()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self._ab = self._bis = e.position()
            self.update()
        else:
            self._ende(None)

    def mouseMoveEvent(self, e) -> None:
        if self._ab is not None:
            self._bis = e.position()
            self.update()

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton or self._ab is None:
            return
        self._bis = e.position()
        r = self.bereich()
        if min(r.width(), r.height()) >= KLEINSTES:
            self._ende(r)
        else:
            self._ab = self._bis = None
            self.update()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self._ende(None)
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._ende(QRectF(self.rect()))

    def focusOutEvent(self, e) -> None:                    # Alt+Tab: nicht über allem stehen bleiben
        super().focusOutEvent(e)
        self._ende(None)

    def paintEvent(self, e) -> None:
        p, s, alles = QPainter(self), self._s, QRectF(self.rect())
        p.drawImage(alles, self._bild)
        r = self.bereich()
        dunkel = QPainterPath()
        dunkel.addRect(alles)
        if not r.isEmpty():
            innen = QPainterPath()
            innen.addRect(r)
            dunkel = dunkel.subtracted(innen)
        p.fillPath(dunkel, QColor(4, 8, 12, 125))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not r.isEmpty():
            p.setPen(QPen(verlauf(r.left(), r.right()), max(1.5, 1.8 * s)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r)
        f = gta_schrift(17 * s)
        fm, t = QFontMetricsF(f), ue("Bereich aufziehen  ·  Enter = ganzes Bild  ·  Esc = abbrechen")
        b = fm.horizontalAdvance(t)
        k = QRectF((alles.width() - b) / 2 - 18 * s, 26 * s, b + 36 * s, fm.height() + 14 * s)
        if not r.intersects(k):
            p.setPen(QPen(QColor("#" + TUERKIS), 1.4 * s))
            p.setBrush(QColor(14, 17, 24, 232))
            p.drawRoundedRect(k, k.height() / 2, k.height() / 2)
            text_malen(p, _T(k.left() + 18 * s, k.center().y() + (fm.ascent() - fm.descent()) / 2, t, f, "F1F4F8"), s, 0.7)
        p.end()
