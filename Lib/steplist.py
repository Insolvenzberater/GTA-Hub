"""Schritte eines Ablaufs auf der Seite Makros (1.4.11, Wunsch 27.12.: „kein Fenster im Fenster, kein Aufklappen“):
alles liegt offen untereinander, direkt auf dem Feld. Links wählt man den Bereich, hier stehen seine Folgen.
1.5.0 („sieht schwammig aus“): eine klare Tabelle mit Spaltenköpfen, feinen Trennlinien und Zahlen untereinander statt
einer blassen Pille je Zeile. Linien liegen genau auf ganzen Pixeln, sonst verwischen sie.
Zeile = dict: art "titel" | "kopf" | "schritt" | "wert" | "system", name … (gebaut in window.db_fuellen)."""
from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QFrame, QScrollArea, QToolTip, QWidget

from . import custommacros
from .gtaoptions import GOLD, LINKS, MITTE, RECHTS
from .cards import kappe_malen
from .language import ue
from .startparts import Klein
from .ui import A, F, schrift


class _Inhalt(QWidget):
    def __init__(self, liste):
        super().__init__()
        self.l, self.felder, self._hover = liste, [], -1
        self.setMouseTracking(True)

    def legen(self, breite: int) -> None:
        l, y, self.felder = self.l, 0, []
        for i, z in enumerate(l.zeilen):
            art, luft = z["art"], 0
            if art == "titel":
                h = 0 if z.get("weg") else l.hoch + (24 if z.get("spalten") else 8)
            elif art == "kopf" and z.get("spalten"):       # Kopf der Tabelle: Spaltennamen, Kästchen = alle Schritte
                h = l.hoch
            elif art in ("kopf", "wert"):
                y += 10 if art == "kopf" and i > 1 else 0
                h = l.hoch + (2 if art == "kopf" else 0)
            else:
                h = l.hoch
            self.felder.append(QRectF(1, y, breite - 10, h))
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

    @staticmethod
    def _linie(p, r: QRectF, farbe: QColor) -> None:
        """Unterkante der Zeile, genau 1 Pixel"""
        p.fillRect(QRectF(int(r.left()), int(r.bottom()) - 1, int(r.width()), 1), farbe)

    def _spaltennamen(self, p, r: QRectF) -> None:
        sp, gr = self.spalten(r), self.l.gr - 1.5
        self._text(p, QRectF(sp[0], r.top(), self.l.taste, r.height()), ue("Taste"), F.GEDIMMT, gr, 700)
        for ende, name in zip(sp[1:], (ue("Anzahl"), ue("Halten"), ue("Pause"))):
            self._text(p, QRectF(ende - 90, r.top(), 90, r.height()), name, F.GEDIMMT, gr, 700, RECHTS)

    def _zeile(self, p, i: int, z: dict, r: QRectF) -> None:
        l, gr, art = self.l, self.l.gr, z["art"]
        if art == "titel":
            if z.get("weg"):
                return
            o = QRectF(r.left(), r.top(), r.width(), l.hoch + 2)
            w = self._text(p, o.adjusted(8, 0, -170, 0), z["name"], F.WEISS, gr + 3, 700)
            self._text(p, o.adjusted(20 + w, 2, -170, 2), z["zusatz"], F.GEDIMMT, gr)
            self._text(p, o.adjusted(0, 0, -12, 0), z["zeit"], A.H1, gr + (0 if z.get("kurz") else 1), 700, RECHTS)
            if z.get("spalten"):
                self._spaltennamen(p, QRectF(r.left(), o.bottom(), r.width(), r.bottom() - o.bottom()))
            return
        haken, gewaehlt, hover = l.haken.get(i, 0), i == l.wahl, i == self._hover
        ganz = QRectF(int(r.left()), int(r.top()), int(r.width()), int(r.height()) - 1)
        if art == "kopf":
            p.fillRect(ganz, QColor(*A.RGB, 38 if gewaehlt else 30 if hover else 20))
            self._linie(p, r, QColor(*A.RGB, 150))
        else:
            if haken == 2:
                p.fillRect(ganz, QColor(74, 222, 128, 26))
            elif hover and not gewaehlt:
                p.fillRect(ganz, QColor(255, 255, 255, 12))
            self._linie(p, r, QColor(255, 255, 255, 26))
        if gewaehlt or i == l.lauf:                                 # gewählt bzw. geht gerade an GTA: klarer Rahmen
            f = QColor("#" + (F.GRUEN if i == l.lauf else A.H1))
            p.setPen(QPen(f, 1))
            p.setBrush(QColor(f.red(), f.green(), f.blue(), 46 if i == l.lauf else 34))
            p.drawRoundedRect(ganz.adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)
            p.fillRect(QRectF(ganz.left(), ganz.top() + 5, 3, ganz.height() - 10), f)
        k = self.kasten(i)
        if not k.isEmpty():
            self._kaestchen(p, k, haken)
        x, ende = r.left() + 34, r.right() - 12
        if art == "kopf":
            if z.get("spalten"):
                self._spaltennamen(p, r)
                return
            w = self._text(p, QRectF(x, r.top(), ende - x - 150, r.height()), z["name"], F.WEISS, gr + 0.5, 700)
            self._geaendert(p, z, x + w + 12, r)
            self._text(p, QRectF(x, r.top(), ende - x, r.height()), z["rechts"], F.GEDIMMT, gr - 0.5, 600, RECHTS)
            return
        sp = self.spalten(r)
        if art in ("wert", "system"):
            farbe = F.TUERKIS if art == "system" else F.TEXT
            w = self._text(p, QRectF(x, r.top(), sp[3] - x - 70, r.height()), z["name"], farbe, gr, 600)
            self._geaendert(p, z, x + w + 12, r, sp[3] - 60)
            self._text(p, QRectF(sp[3] - 90, r.top(), 90, r.height()), ue("{1} ms", z["pause"]),
                       F.TUERKIS if art == "system" else F.ORANGE, gr, 700, RECHTS)
            return
        self._text(p, QRectF(r.left() + 26, r.top(), 24, r.height()), str(z["nr"]), F.GEDIMMT, gr - 1, 600, RECHTS)
        t = QRectF(int(sp[0]), int(r.top()) + 4, l.taste, int(r.height()) - 9)
        wartet = not z["taste"]                                     # Taste als Kappe wie bei den Hotkeys, Warten orange
        if wartet:
            p.setPen(QPen(QColor(251, 146, 60, 170), 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(t.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
            self._text(p, t.adjusted(4, 0, -4, 0), ue("warten"), F.ORANGE, gr, 700, MITTE)
        else:
            kappe_malen(p, t, z["taste"], gr, kante=140)
            self._text(p, QRectF(sp[1] - 60, r.top(), 60, r.height()), f"{z['mal']}×", F.WEISS if z["mal"] > 1 else F.GEDIMMT, gr,
                       700 if z["mal"] > 1 else 500, RECHTS)
            self._text(p, QRectF(sp[2] - 90, r.top(), 90, r.height()), ue("{1} ms", z["halten"]), F.TEXT, gr, 500, RECHTS)
        self._text(p, QRectF(sp[3] - 90, r.top(), 90, r.height()), ue("{1} ms", z["pause"]), F.ORANGE if wartet else F.WEISS, gr, 600, RECHTS)

    def _geaendert(self, p, z: dict, x: float, r: QRectF, bis: float = 0) -> None:
        if z.get("neu") and (not bis or x + 60 < bis):
            self._text(p, QRectF(x, r.top() + 1, 90, r.height()), ue("geändert"), GOLD, self.l.gr - 1.5, 600)

    def spalten(self, r: QRectF) -> tuple:
        """x der Taste, dann die rechten Kanten von Anzahl, Halten, Pause (Zahlen stehen genau untereinander)"""
        x = r.left() + 60
        a = x + self.l.taste
        b = min(300.0, (r.right() - 12 - a) / 2.75)
        return x, int(a + b * 0.75), int(a + b * 1.75), int(a + b * 2.75)

    @staticmethod
    def _kaestchen(p, k: QRectF, haken: int) -> None:
        """0 leer · 1 einige Schritte · 2 alle"""
        p.setPen(QPen(QColor("#" + F.GRUEN) if haken else QColor(255, 255, 255, 120), 1.2))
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


def taste_aus(e):
    """(vk, [Zusatztasten]) eines Tastendrucks; None = noch nichts Ganzes (nur Strg, Alt … oder gehalten)"""
    vk = e.nativeVirtualKey()
    if not vk or vk in custommacros.NUR_MODS or e.isAutoRepeat():
        return None
    m = e.modifiers()
    return vk, [n for n, q in (("ctrl", Qt.KeyboardModifier.ControlModifier), ("alt", Qt.KeyboardModifier.AltModifier),
                               ("shift", Qt.KeyboardModifier.ShiftModifier)) if m & q]


class TasteFaenger(Klein):
    """Knopf „Taste wählen“ (Seite Makros): klicken, Taste drücken, fertig. Esc oder ein Klick woanders bricht ab."""
    gefangen = Signal(int, list)                                    # (vk, Zusatztasten)
    wartet = Signal(bool)
    an = False

    def __init__(self, eltern, x, y, h: int, gr: float):
        super().__init__(eltern, x, y, h, "", gr=gr)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.geklickt.connect(lambda: self.warten(not self.an))

    def warten(self, an: bool) -> None:
        if an != self.an:
            self.an = an
            if an:
                self.setFocus()
            self.wartet.emit(an)

    def event(self, e) -> bool:                                     # auch Tab und Kürzel gehören jetzt hierher
        if self.an and e.type() == QEvent.Type.ShortcutOverride:
            e.accept()
            return True
        if self.an and e.type() == QEvent.Type.KeyPress:
            self.keyPressEvent(e)
            return True
        return super().event(e)

    def keyPressEvent(self, e) -> None:
        t = taste_aus(e) if self.an else None
        if not t:
            return
        self.warten(False)
        if t[0] != 0x1B:
            self.gefangen.emit(*t)

    def focusOutEvent(self, e) -> None:
        self.warten(False)
        super().focusOutEvent(e)
