"""Schritte eines Ablaufs auf der Seite Debug (1.4.11, Wunsch 27.12.: „kein Fenster im Fenster, kein Aufklappen“):
alles liegt offen untereinander, direkt auf dem Feld. Links wählt man den Bereich, hier stehen seine Folgen.
Zeile = dict: art "titel" | "kopf" | "schritt" | "wert" | "system", name … (gebaut in fenster.db_fuellen)."""
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QFrame, QScrollArea, QToolTip, QWidget

from .gtaoptionen import GOLD, LINKS, MITTE, RECHTS
from .karten import zeile_malen
from .sprache import ue
from .ui import A, F, schrift


class _Inhalt(QWidget):
    def __init__(self, liste):
        super().__init__()
        self.l, self.felder, self._hover = liste, [], -1
        self.setMouseTracking(True)

    def legen(self, breite: int) -> None:
        l, y, self.felder = self.l, 0.0, []
        for i, z in enumerate(l.zeilen):
            art = z["art"]
            if art == "titel":
                h, ein, luft = l.hoch + 6.0, 0, 4
            elif art in ("kopf", "wert"):
                y += 8 if art == "kopf" and i > 1 else 0
                h, ein, luft = l.hoch + 2.0, 0, 2
            else:
                h, ein, luft = float(l.hoch - 2), 14, 2
            self.felder.append(QRectF(1 + ein, y, breite - 10.0 - ein, h))
            y += h + luft
        self.setFixedSize(int(breite), max(10, int(y) + 2))

    def kasten(self, i: int) -> QRectF:
        """Das Ankreuzkästchen der Zeile (leer, wo es keins gibt)"""
        r = self.felder[i]
        return QRectF(r.left() + 9, r.center().y() - 7, 14, 14) if self.l.zeilen[i]["art"] in ("kopf", "wert", "schritt") else QRectF()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i, (z, r) in enumerate(zip(self.l.zeilen, self.felder)):
            if r.intersects(QRectF(e.rect())):
                self._zeile(p, i, z, r)
        p.end()

    def _text(self, p, r: QRectF, text: str, farbe: str, gr: float, dick: int = 500, wo: int = LINKS) -> float:
        f = schrift(gr, dick)
        fm = QFontMetricsF(f)
        p.setFont(f)
        p.setPen(QColor("#" + farbe))
        text = fm.elidedText(text, Qt.TextElideMode.ElideRight, max(0.0, r.width()))
        p.drawText(r, wo, text)
        return fm.horizontalAdvance(text)

    def _zeile(self, p, i: int, z: dict, r: QRectF) -> None:
        l, gr, art = self.l, self.l.gr, z["art"]
        if art == "titel":
            w = self._text(p, r.adjusted(8, 0, -90, 0), z["name"], F.WEISS, gr + 3, 700)
            self._text(p, r.adjusted(20 + w, 2, -90, 2), z["zusatz"], F.GEDIMMT, gr)
            self._text(p, r.adjusted(0, 0, -10, 0), z["zeit"], A.H1, gr + 1, 700, RECHTS)
            return
        haken, gewaehlt = l.haken.get(i, 0), i == l.wahl
        if art == "kopf" and not gewaehlt and i != self._hover:     # Überschrift einer Folge: Linie statt Kasten
            p.setPen(QPen(QColor(*A.RGB, 70), 1))
            p.drawLine(QPointF(r.left() + 4, r.bottom()), QPointF(r.right() - 4, r.bottom()))
        else:
            zeile_malen(p, r, 7, i == self._hover, A.H1 if gewaehlt else None)
        if haken == 2 and art != "kopf":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(74, 222, 128, 30))
            p.drawRoundedRect(r, 7, 7)
        if i == l.lauf:                                             # geht gerade an GTA
            p.setPen(QPen(QColor("#" + F.GRUEN), 1.6))
            p.setBrush(QColor(74, 222, 128, 46))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 7, 7)
        k = self.kasten(i)
        if not k.isEmpty():
            self._kaestchen(p, k, haken)
        x, ende = r.left() + 34, r.right() - 12
        if art == "kopf":
            w = self._text(p, QRectF(x, r.top(), ende - x - 150, r.height()), z["name"], F.WEISS, gr + 0.5, 700)
            self._geaendert(p, z, x + w + 12, r)
            self._text(p, QRectF(x, r.top(), ende - x, r.height()), z["rechts"], F.GEDIMMT, gr - 0.5, 600, RECHTS)
            return
        sp = self.spalten(r)
        if art in ("wert", "system"):
            farbe = F.TUERKIS if art == "system" else F.TEXT
            w = self._text(p, QRectF(x if art == "wert" else r.left() + 12, r.top(), sp[3] - x - 14, r.height()), z["name"], farbe, gr, 600)
            self._geaendert(p, z, (x if art == "wert" else r.left() + 12) + w + 12, r, sp[3])
            self._text(p, QRectF(sp[3], r.top(), ende - sp[3], r.height()), ue("{1} ms", z["pause"]),
                       F.TUERKIS if art == "system" else F.ORANGE, gr, 700)
            return
        self._text(p, QRectF(r.left() + 26, r.top(), 24, r.height()), str(z["nr"]), F.LEISE, gr - 1, 600, RECHTS)
        t = QRectF(sp[0], r.center().y() - (r.height() - 6) / 2, l.taste, r.height() - 6)
        wartet = not z["taste"]                                     # Taste als Kappe wie bei den Hotkeys, Warten orange
        p.setPen(QPen(QColor(251, 146, 60, 110) if wartet else QColor(*A.RGB, 110), 1))
        p.setBrush(QColor(251, 146, 60, 20) if wartet else QColor(*A.RGB, 28))
        p.drawRoundedRect(t, 6, 6)
        self._text(p, t.adjusted(4, 0, -4, 0), z["taste"] or ue("warten"), F.ORANGE if wartet else "F2F5F8", gr, 700, MITTE)
        if not wartet:
            self._text(p, QRectF(sp[1], r.top(), sp[2] - sp[1] - 6, r.height()), f"{z['mal']}×", F.WEISS if z["mal"] > 1 else F.LEISE, gr, 600)
            self._text(p, QRectF(sp[2], r.top(), sp[3] - sp[2] - 6, r.height()), ue("{1} ms halten", z["halten"]), F.GEDIMMT, gr)
        self._text(p, QRectF(sp[3], r.top(), ende - sp[3], r.height()), ue("{1} ms warten", z["pause"]) if wartet
                   else ue("{1} ms Pause", z["pause"]), F.ORANGE if wartet else F.TEXT, gr, 600)

    def _geaendert(self, p, z: dict, x: float, r: QRectF, bis: float = 0) -> None:
        if z.get("neu") and (not bis or x + 60 < bis):
            self._text(p, QRectF(x, r.top() + 1, 90, r.height()), ue("geändert"), GOLD, self.l.gr - 1.5, 600)

    def spalten(self, r: QRectF) -> tuple:
        """x von Taste, Anzahl, Halten, Pause; auf breiten Fenstern nicht über die ganze Zeile zerrissen"""
        x = r.left() + 60
        a = x + self.l.taste + 14
        b = min(190.0, (r.right() - a - 8) / 2.55)
        return x, a, a + b * 0.45, a + b * 1.5

    @staticmethod
    def _kaestchen(p, k: QRectF, haken: int) -> None:
        """0 leer · 1 einige Schritte · 2 alle"""
        p.setPen(QPen(QColor("#" + F.GRUEN) if haken else QColor(255, 255, 255, 80), 1.3))
        p.setBrush(QColor(74, 222, 128, 60) if haken else QColor(255, 255, 255, 8))
        p.drawRoundedRect(k, 4, 4)
        p.setPen(QPen(QColor("#FFFFFF"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        c = k.center()
        if haken == 2:
            p.drawPolyline([QPointF(c.x() - 3.4, c.y() + 0.2), QPointF(c.x() - 0.9, c.y() + 2.8), QPointF(c.x() + 3.6, c.y() - 2.8)])
        elif haken:
            p.drawLine(QPointF(c.x() - 3, c.y()), QPointF(c.x() + 3, c.y()))

    # --- Maus
    def _unter(self, pos) -> int:
        return next((i for i, r in enumerate(self.felder) if self.l.zeilen[i]["art"] != "titel" and r.contains(pos)), -1)

    def mouseMoveEvent(self, e) -> None:
        i = self._unter(e.position())
        if i != self._hover:
            self._hover = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()
            t = self.l.zeilen[i].get("tipp") if i >= 0 else ""
            QToolTip.showText(e.globalPosition().toPoint(), t, self) if t else QToolTip.hideText()

    def leaveEvent(self, e) -> None:
        self._hover = -1
        self.update()

    def mousePressEvent(self, e) -> None:
        i = self._unter(e.position())
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if i >= 0 and self.kasten(i).adjusted(-9, -10, 7, 10).contains(e.position()):
            self.l.gehakt.emit(i)
        else:
            self.l.waehlen(-1 if i == self.l.wahl else i)


class SchrittListe(QScrollArea):
    gewaehlt = Signal()
    gehakt = Signal(int)

    def __init__(self, eltern, x, y, w, h, hoch: int, taste: int, gr: float):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.hoch, self.taste, self.gr = hoch, float(taste), gr
        self.zeilen, self.wahl, self.haken, self.lauf = [], -1, {}, -1
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet("QScrollArea { background: transparent; }"
                           "QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }"
                           "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
                           "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
                           f"QScrollBar::handle:vertical {{ background: #{F.LINIE}; border-radius: 3px; min-height: 24px; margin: 1px; }}")
        self.inhalt = _Inhalt(self)
        self.setWidget(self.inhalt)
        self.viewport().setAutoFillBackground(False)
        self.inhalt.setAutoFillBackground(False)

    def setzen(self, zeilen: list, wahl: int = -1, oben: bool = False) -> None:
        self.zeilen, self.wahl, self.lauf = zeilen, wahl, -1
        self.inhalt.legen(self.width() - 8)
        self.inhalt.update()
        if oben:
            self.verticalScrollBar().setValue(0)

    def waehlen(self, i: int) -> None:
        if i != self.wahl:
            self.wahl = i
            self.inhalt.update()
            self.gewaehlt.emit()

    def ankreuzen(self, haken: dict) -> None:
        if haken != self.haken:
            self.haken = haken
            self.inhalt.update()

    def laeuft(self, i: int) -> None:
        """Diese Zeile geht gerade an GTA (-1 = keine)"""
        if i != self.lauf:
            self.lauf = i
            self.inhalt.update()
            self.hinrollen(i)

    def hinrollen(self, i: int) -> None:
        if 0 <= i < len(self.inhalt.felder):
            r = self.inhalt.felder[i]
            self.ensureVisible(10, int(r.center().y()), 0, int(r.height()) + 4)

    def mitte(self, i: int, kasten: bool = False) -> QPoint:
        """Punkt zum Anklicken (Tests)"""
        return (self.inhalt.kasten(i) if kasten else self.inhalt.felder[i]).center().toPoint()
