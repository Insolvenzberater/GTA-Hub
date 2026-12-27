"""1.3.11 (Wunsch 26.12.): kleine Zeichen links vor eingerückten Nachrichten – gehobene Hand = sucht Hilfe,
Sprechblase mit Pfeil = Antwort an dich. Gezeichnet in einem Feld von 24×24, mit feiner dunkler Kontur wie die Schrift."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen

FELD = 24.0
_formen = {}


def _strich(dick: float, *punkte) -> QPainterPath:
    """Linienzug mit runden Enden als Fläche."""
    p = QPainterPath(QPointF(*punkte[0]))
    for x in punkte[1:]:
        p.lineTo(QPointF(*x))
    return _dick(p, dick)


def _dick(p: QPainterPath, dick: float) -> QPainterPath:
    s = QPainterPathStroker()
    s.setWidth(dick)
    s.setCapStyle(Qt.PenCapStyle.RoundCap)
    s.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return s.createStroke(p)


def _hand() -> QPainterPath:
    f = QPainterPath()
    for x, oben in ((7.6, 7.2), (10.7, 4.6), (13.8, 4.9), (16.9, 7.4)):      # vier Finger
        f = f.united(_strich(2.35, (x, oben), (x, 14)))
    flaeche = QPainterPath()
    flaeche.addRoundedRect(QRectF(6.45, 11.5, 11.6, 9.6), 4.6, 4.6)
    return f.united(flaeche).united(_strich(2.5, (3.9, 12.6), (7.6, 17.4)))   # Daumen


def _antwort() -> QPainterPath:
    blase = QPainterPath()
    blase.addRoundedRect(QRectF(2.2, 3.4, 19.6, 14.2), 5, 5)
    spitze = QPainterPath(QPointF(5.6, 15))
    spitze.lineTo(5.2, 21.6)
    spitze.lineTo(12.4, 17)
    spitze.closeSubpath()
    bogen = QPainterPath(QPointF(7.6, 9.6))
    bogen.lineTo(13, 9.6)
    bogen.cubicTo(15.6, 9.6, 16.6, 11.2, 16.6, 14)
    pfeil = _dick(bogen, 1.9).united(_strich(1.9, (10.2, 6.8), (7.2, 9.6), (10.2, 12.4)))
    return blase.united(spitze).subtracted(pfeil)


def malen(p: QPainter, r: QRectF, art: str, farben: tuple) -> None:
    """art: „hand“ oder „antwort“. farben: Verlauf von links oben nach rechts unten."""
    if art not in _formen:
        _formen[art] = _hand() if art == "hand" else _antwort()
    form, k = _formen[art], r.width() / FELD
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(r.topLeft())
    p.scale(k, k)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(0, 0, 0, 130), 1.6 / k, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(form)
    g = QLinearGradient(2, 2, 22, 22)
    g.setColorAt(0, QColor("#" + farben[0]))
    g.setColorAt(1, QColor("#" + farben[1]))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(form)
    p.restore()
