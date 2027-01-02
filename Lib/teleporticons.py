"""Zeichen für das Fenster in GTA, gezeichnet in einem Feld von 24×24. Was keine bekannte Art ist, bekommt die Ortsmarke."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath

from Lib.chaticons import FELD, _dick, _strich

_formen = {}


def _kasten(x, y, b, h, rund=0.0) -> QPainterPath:
    p = QPainterPath()
    p.addRoundedRect(QRectF(x, y, b, h), rund, rund)
    return p


def _kreis(x, y, r) -> QPainterPath:
    p = QPainterPath()
    p.addEllipse(QPointF(x, y), r, r)
    return p


def _vieleck(*punkte) -> QPainterPath:
    p = QPainterPath(QPointF(*punkte[0]))
    for x in punkte[1:]:
        p.lineTo(QPointF(*x))
    p.closeSubpath()
    return p


def _marke() -> QPainterPath:
    p = QPainterPath(QPointF(12, 22))
    p.cubicTo(7, 16, 4.6, 13, 4.6, 9.4)
    p.arcTo(QRectF(4.6, 2, 14.8, 14.8), 180, -180)
    p.cubicTo(19.4, 13, 17, 16, 12, 22)
    return p.subtracted(_kreis(12, 9.4, 2.9))


def _lupe() -> QPainterPath:
    return _dick(_kreis(10, 10, 6), 2.6).united(_strich(3.2, (15, 15), (20, 20)))


def _bunker() -> QPainterPath:
    p = QPainterPath(QPointF(2, 19.5))
    p.cubicTo(2, 2.5, 22, 2.5, 22, 19.5)
    p.closeSubpath()
    return p.subtracted(_kasten(8, 12, 8, 8)).united(_kasten(9.6, 13.8, 4.8, 1.5)).united(_kasten(9.6, 16.8, 4.8, 1.5))


def _hochhaus() -> QPainterPath:
    p = _kasten(4, 3, 9.5, 18.5, 1).united(_kasten(14.8, 9, 5.7, 12.5, 1))
    for y in (6, 10, 14):
        for x in (6.2, 9.4):
            p = p.subtracted(_kasten(x, y, 1.9, 2.2))
    for y in (12, 16):
        p = p.subtracted(_kasten(16.7, y, 1.9, 2))
    return p


def _motorrad() -> QPainterPath:
    """Sportmotorrad von der Seite: spitzes Heck, Tank, Verkleidung, zwei große Räder (1.9.4, vorher eher ein Mofa)"""
    p = _vieleck((1.2, 6.6), (8.2, 8.8), (10.4, 8.8), (13, 6.4), (16.2, 6.2), (17.4, 4.2), (18.6, 4.8), (20.6, 9.4), (17.2, 11.6),
                 (15.2, 17.4), (9.4, 17.4), (7.6, 12), (4.4, 9.8))
    for rad in (5, 19):
        p = p.subtracted(_kreis(rad, 16.6, 5.5))
    for rad, halter in ((5, (10.5, 15.4)), (19, (17.8, 9.4))):
        p = p.united(_dick(_kreis(rad, 16.6, 3.6), 2.2)).united(_strich(1.7, halter, (rad, 16.6)))
    return p


def _haus() -> QPainterPath:
    dach = _dick(_vieleck((12, 3.6), (21, 11.4), (3, 11.4)), 1.4).united(_vieleck((12, 3.6), (21, 11.4), (3, 11.4)))
    return dach.united(_kasten(5.4, 11, 13.2, 10, .8)).subtracted(_kasten(10, 14.4, 4, 7))


def _auto() -> QPainterPath:
    p = _vieleck((6.4, 5.6), (17.6, 5.6), (20, 11.6), (4, 11.6)).united(_kasten(2.4, 10.8, 19.2, 7, 1.6))
    p = p.subtracted(_vieleck((7.7, 7.3), (16.3, 7.3), (17.5, 10.8), (6.5, 10.8)))
    for x in (4.4, 16.2):
        p = p.subtracted(_kasten(x, 12.8, 3.4, 1.8, .9)).united(_kasten(x, 17, 3.4, 3, .8))
    return p


def _lkw() -> QPainterPath:
    """Sattelzug nach rechts"""
    p = _kasten(1, 5.4, 13.4, 10.6, .8).united(_vieleck((15.4, 7.4), (19.4, 7.4), (23, 11.8), (23, 16), (15.4, 16)))
    p = p.united(_kasten(1, 14.6, 22, 2.4, .6)).subtracted(_vieleck((17, 9), (18.8, 9), (21, 11.8), (17, 11.8)))
    for x in (5, 10.4, 19):
        p = p.subtracted(_kreis(x, 17.6, 3)).united(_kreis(x, 17.6, 2.2))
    return p


def _flugzeug() -> QPainterPath:
    """Von oben, Nase nach oben, mit den zwei Rotoren an den Flügeln"""
    p = _kasten(10, 2, 4, 19, 2).united(_vieleck((1.6, 10), (22.4, 10), (22.4, 13), (14, 14.4), (10, 14.4), (1.6, 13)))
    p = p.united(_vieleck((7, 19), (17, 19), (17, 21.6), (7, 21.6)))
    for x in (3, 21):
        p = p.united(_kasten(x - 1.4, 7.4, 2.8, 7, 1.2)).united(_strich(1.5, (x - 2.2, 6.6), (x + 2.2, 6.6)))
    return p


def _uboot() -> QPainterPath:
    p = _kasten(3.6, 10.4, 19.4, 8, 4).united(_vieleck((9.6, 11), (10.6, 6.4), (15.4, 6.4), (16, 11))).united(_strich(1.7, (13.4, 7), (13.4, 3), (16.4, 3)))
    p = p.united(_vieleck((1, 10), (5.4, 12.6), (5.4, 16.2), (1, 18.8)))
    for x in (10.4, 14.4, 18.4):
        p = p.subtracted(_kreis(x, 14.4, 1.1))
    return p


def _labor() -> QPainterPath:
    """Erlenmeyerkolben, halb voll"""
    glas = _vieleck((9.4, 4), (14.6, 4), (14.6, 9.6), (20.6, 20.6), (3.4, 20.6), (9.4, 9.6))
    innen = _vieleck((11.2, 4), (12.8, 4), (12.8, 10.1), (14.9, 14), (9.1, 14), (11.2, 10.1))
    return _dick(glas, 1).united(glas).subtracted(innen).united(_strich(2, (8.2, 3.4), (15.8, 3.4))).subtracted(_kreis(10, 17.4, 1.1)).subtracted(_kreis(14, 16.4, .9))


def _fahrrad() -> QPainterPath:
    p = _dick(_kreis(5.6, 15.6, 4), 1.5).united(_dick(_kreis(18.4, 15.6, 4), 1.5))
    p = p.united(_strich(1.5, (5.6, 15.6), (8.8, 8.8), (15.8, 8.8), (11.4, 15.6), (5.6, 15.6)))
    p = p.united(_strich(1.5, (18.4, 15.6), (15.2, 6), (17.6, 5.4)))
    return p.united(_strich(1.5, (11.4, 15.6), (8.2, 6.6))).united(_strich(2, (6.4, 6.4), (10, 6.4)))


def _mensch() -> QPainterPath:
    p = QPainterPath(QPointF(4.4, 21))
    p.cubicTo(4.4, 10.6, 19.6, 10.6, 19.6, 21)
    p.closeSubpath()
    return p.united(_kreis(12, 7.4, 4.4))


def _garage() -> QPainterPath:
    """Haus mit offenem Rolltor, darin ein Auto"""
    p = _vieleck((12, 2.2), (23, 8), (23, 21.6), (1, 21.6), (1, 8)).subtracted(_kasten(4.4, 10.4, 15.2, 11.2))
    p = p.united(_kasten(4.4, 10.4, 15.2, 1.5)).united(_kasten(4.4, 12.9, 15.2, 1.3))
    return p.united(_vieleck((8.4, 15.6), (15.6, 15.6), (16.8, 18), (7.2, 18))).united(_kasten(6.4, 17.6, 11.2, 3, .8))


def _etage() -> QPainterPath:
    """Zwei Decks übereinander"""
    p = _kasten(2, 10.4, 20, 1.9, .6).united(_kasten(2, 20, 20, 1.9, .6))
    for y in (5.6, 15.2):
        p = p.united(_vieleck((7.6, y - 1.8), (14.6, y - 1.8), (16.8, y + 1), (5.6, y + 1))).united(_kasten(4.4, y + .6, 15.2, 3, 1))
    return p


def _kleid() -> QPainterPath:
    """T-Shirt"""
    p = _vieleck((8, 3), (1.6, 7), (4, 12), (6.4, 10.8), (6.4, 21.4), (17.6, 21.4), (17.6, 10.8), (20, 12), (22.4, 7), (16, 3))
    return p.subtracted(_kreis(12, 2.4, 3))


def _heli() -> QPainterPath:
    """Hubschrauber von der Seite, Nase rechts"""
    p = QPainterPath(QPointF(9, 9.4))
    p.cubicTo(15, 7.4, 21.6, 10, 22.4, 15)
    p.cubicTo(22.4, 17.6, 19, 18, 12, 17.6)
    p.cubicTo(9, 17, 8, 14, 1.6, 12.2)
    p.lineTo(1, 8.2)
    p.lineTo(3, 8.2)
    p.lineTo(4.4, 10.4)
    p.closeSubpath()
    p = p.subtracted(_vieleck((15.4, 10.4), (18.4, 11.4), (20.4, 14), (15.4, 14)))
    return p.united(_strich(1.7, (4.6, 4.6), (21.4, 4.6))).united(_strich(1.9, (13, 4.8), (13, 8.6))).united(_strich(1.6, (9, 20.6), (19.6, 20.6)))\
        .united(_strich(1.3, (11.4, 17.4), (11.4, 20.4))).united(_strich(1.3, (16.6, 17.4), (16.6, 20.4)))


def _neu() -> QPainterPath:
    """Kreis-Pfeil"""
    b = QPainterPath()
    b.arcMoveTo(QRectF(4, 4, 16, 16), 50)
    b.arcTo(QRectF(4, 4, 16, 16), 50, -290)
    return _dick(b, 2.6).united(_vieleck((13.4, 1.4), (20.4, 5.2), (13.8, 10)))


_ARTEN = ((("GARAGEN", "GARAGES"), _garage), (("AGENCY", "AGENTUR"), _lupe), (("BUNKER",), _bunker), (("CEO", "OFFICE", "BÜRO"), _hochhaus),
          (("MC", "CLUBHOUSE"), _motorrad), (("PROP", "PROPERTY", "HOUSE", "HAUS", "APARTMENT"), _haus),
          (("SONDERFAHRZEUGE", "SPECIAL", "#LKW"), _lkw), (("#FLUGZEUG",), _flugzeug), (("#UBOOT",), _uboot), (("#LABOR",), _labor),
          (("#AUTO",), _auto), (("#MOTORRAD",), _motorrad), (("#FAHRRAD",), _fahrrad), (("#SITZE",), _mensch), (("#GARAGE",), _garage), (("#ETAGE",), _etage),
          (("#KLEID",), _kleid), (("#HELI",), _heli), (("#NEU",), _neu), (("#MARKE",), _marke))   # „#“: kleine Zeichen in den Auto-Kacheln


def form(gruppe: str) -> QPainterPath:
    if gruppe not in _formen:
        wort = gruppe.upper().split(" ")[0]
        _formen[gruppe] = next((f for namen, f in _ARTEN if wort in namen), _marke)()
    return _formen[gruppe]


def malen(p: QPainter, r: QRectF, gruppe: str, pinsel) -> None:
    p.save()
    p.translate(r.topLeft())
    p.scale(r.width() / FELD, r.width() / FELD)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(pinsel)
    p.drawPath(form(gruppe).simplified())
    p.restore()
