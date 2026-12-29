"""Liste mit den Einstellungen von GTA (1.4.1, Wunsch 26.12.: „sortiert und übersichtlich wie in GTA, mit Reglern“): jede Zeile
trägt ihren Regler, Schalter, ihre Auswahl oder ihre zwei Tasten selbst – nichts mehr, was man erst unten suchen muss.
Zeile = dict: art "kopf" | "regler" | "an" | "wahl" | "taste", k, name, tipp … (siehe gtaseite)."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QFrame, QMenu, QScrollArea, QToolTip, QWidget

from .cards import kappe_malen, zeile_malen
from .language import ue
from .ui import A, F, schrift

LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
RECHTS = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
MITTE = int(Qt.AlignmentFlag.AlignCenter)
VIOLETT = QColor(139, 92, 246)
GOLD = "F2C46D"                                            # „so stand es vorher“


def _verlauf(r: QRectF) -> QBrush:
    g = QLinearGradient(r.left(), 0, r.right(), 0)
    g.setColorAt(0, QColor("#" + A.H1))
    g.setColorAt(1, QColor("#" + A.H2))
    return QBrush(g)


class GruppenWahl(QWidget):
    """Die Bereiche links, einer ist gewählt."""
    gewaehlt = Signal(str)

    def __init__(self, eltern, x, y, w, h, zeile: int, gr: float):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.zeile, self.gr, self.gruppen, self.wahl, self._hover = zeile, gr, [], "", -1

    def setzen(self, gruppen: list, wahl: str) -> None:
        """gruppen = [(kennung, name)] oder [(kennung, name, taste)] (Tastenkappe davor), wahl "" = keine (Suche)"""
        if (gruppen, wahl) != (self.gruppen, self.wahl):
            self.gruppen, self.wahl = list(gruppen), wahl
            self.update()

    def feld(self, i: int) -> QRectF:
        h = min(float(self.zeile), self.height() / max(1, len(self.gruppen)))
        return QRectF(1, i * h + 1, self.width() - 2, h - 3)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i, (k, name, *taste) in enumerate(self.gruppen):
            self._zeile_malen(p, i, k, name, taste, self.feld(i))
        p.end()

    def _zeile_malen(self, p, i: int, k: str, name: str, taste: list, r: QRectF) -> None:
        an = k == self.wahl
        if an:
            p.setPen(QPen(QColor(*A.RGB, 120), 1))
            p.setBrush(QColor(*A.RGB, 40))
            p.drawRoundedRect(r.toRect().adjusted(0, 0, -1, -1).toRectF().translated(0.5, 0.5), 6, 6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_verlauf(QRectF(0, 0, 6, 1)))
            p.drawRoundedRect(QRectF(r.left(), r.top() + r.height() * 0.22, 3, r.height() * 0.56), 1.5, 1.5)
        elif i == self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(r, 7, 7)
        f = schrift(self.gr, 700 if an else 500)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF") if an else QColor("#" + (F.TEXT if i == self._hover else F.GEDIMMT)))
        t = r.adjusted(12, 0, -4, 0)
        if taste:
            kw = min(58.0, max(30.0, QFontMetricsF(schrift(self.gr - 1, 700)).horizontalAdvance(taste[0]) + 12))
            rand = 4 if r.height() > 26 else 2
            kappe_malen(p, QRectF(int(t.left()), int(r.top()) + rand, int(kw), int(r.height()) - 2 * rand), taste[0] or "–", self.gr - 1, bool(taste[0]), 120)
            p.setFont(f)
            p.setPen(QColor("#FFFFFF") if an else QColor("#" + F.TEXT))
            t.setLeft(t.left() + kw + 9)
        p.drawText(t, LINKS, QFontMetricsF(f).elidedText(name, Qt.TextElideMode.ElideRight, t.width()))

    def _unter(self, pos) -> int:
        return next((i for i in range(len(self.gruppen)) if self.feld(i).contains(pos)), -1)

    def mouseMoveEvent(self, e) -> None:
        i = self._unter(e.position())
        if i != self._hover:
            self._hover = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = -1
        self.update()

    def mousePressEvent(self, e) -> None:
        i = self._unter(e.position())
        if i >= 0 and e.button() == Qt.MouseButton.LeftButton:
            self.gewaehlt.emit(self.gruppen[i][0])
        else:
            e.ignore()


class _Inhalt(QWidget):
    def __init__(self, liste, klein: bool):
        super().__init__()
        self.l, self.klein = liste, klein
        self.setMouseTracking(True)
        self.felder, self.zieht, self._hover = [], None, (-1, "")

    # --- Aufteilung
    def legen(self, breite: int) -> None:
        """Zeilen auf Spalten verteilen: ein Kopf geht über die ganze Breite, darunter läuft jede Spalte nach unten."""
        y, self.felder, block = 2.0, [], []
        spalten, h = self.l.spalten, float(self.l.hoch)
        b = (breite - 18.0 * (spalten - 1) - 10) / spalten

        def ablegen():
            nonlocal y
            je = -(-len(block) // spalten)
            for n, z in enumerate(block):
                self.felder.append((z, QRectF(1 + (n // je) * (b + 18), y + (n % je) * h, b, h - 2)))
            y += je * h
            block.clear()
        for z in self.l.zeilen:
            if z["art"] == "kopf":
                if block:
                    ablegen()
                y += 0 if y < 3 else 8
                self.felder.append((z, QRectF(1, y, breite - 10.0, 24)))
                y += 27
            else:
                block.append(z)
        if block:
            ablegen()
        self.setFixedSize(int(breite), max(int(y) + 4, 10))

    def zonen(self, z: dict, r: QRectF) -> dict:
        """{was: Rechteck} – alles, was man in dieser Zeile anklicken kann."""
        aus, m = {}, r.center().y()
        if z["art"] == "taste":
            kb, kh = self.l.kappe, min(28.0, r.height() - 6)
            x = r.right() - 24 - 2 * kb - 6
            for i in (0, 1):
                aus[f"platz{i}"] = QRectF(x + i * (kb + 6), m - kh / 2, kb, kh)
            if z.get("zurueck"):
                aus["zurueck"] = QRectF(r.right() - 22, m - 11, 22, 22)
            return aus
        if z.get("zurueck"):
            aus["zurueck"] = QRectF(r.right() - 24, m - 11, 22, 22)
        x1 = r.right() - 30
        x0 = x1 - self.l.regler
        if z.get("fest"):
            return {}
        if z["art"] == "an":
            aus["schalter"] = QRectF(x1 - 42, m - 11, 42, 22)
        elif z["art"] == "wahl":
            n = len(z["namen"])
            f = QFontMetricsF(schrift(self.l.gr, 700))
            b = max(f.horizontalAdvance(t) for t in z["namen"]) + 18
            if n <= 4 and b * n <= self.l.regler:
                b = self.l.regler / n
                for i in range(n):
                    aus[f"wahl{i}"] = QRectF(x0 + i * b, m - 14, b, 28)
            else:
                aus.update({"weniger": QRectF(x0, m - 14, 30, 28), "mehr": QRectF(x1 - 30, m - 14, 30, 28),
                            "menue": QRectF(x0 + 30, m - 14, self.l.regler - 60, 28)})
        else:
            wb = 46 if self.klein else 62
            aus.update({"weniger": QRectF(x0, m - 11, 22, 22), "mehr": QRectF(x1 - wb - 22, m - 11, 22, 22),
                        "spur": QRectF(x0 + 32, m - 13, self.l.regler - wb - 64, 26)})
        return aus

    # --- Malen
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i, (z, r) in enumerate(self.felder):
            if r.intersects(QRectF(e.rect())):
                self._zeile(p, z, r, i == self._hover[0], self._hover[1] if i == self._hover[0] else "")
        p.end()

    def _zeile(self, p, z, r, hover: bool, zone: str) -> None:
        gr, art = self.l.gr, z["art"]
        if art == "kopf":
            p.setFont(schrift(8, 700))
            p.setPen(QColor("#" + A.H1))
            p.drawText(r.adjusted(10, 0, 0, 0), LINKS, z["name"].upper())
            x = 18 + QFontMetricsF(schrift(8, 700)).horizontalAdvance(z["name"].upper())
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.drawLine(QPointF(r.left() + x, r.center().y()), QPointF(r.right(), r.center().y()))
            return
        zeile_malen(p, r, 8, hover, A.H1 if z.get("gewaehlt") else None)
        zonen, fest = self.zonen(z, r), z.get("fest")
        links = min((q.left() for k, q in zonen.items() if k != "zurueck"), default=r.right() - 120)
        t, tipp = QRectF(r.left() + 11, r.top(), links - r.left() - 19, r.height()), z.get("tipp") or ""
        f = schrift(gr, 600)
        p.setFont(f)
        p.setPen(QColor("#" + (F.GEDIMMT if fest else F.WEISS)))
        name = QFontMetricsF(f).elidedText(z["name"], Qt.TextElideMode.ElideRight, t.width())
        if tipp and r.height() >= 34:
            p.drawText(QRectF(t.left(), r.top() + r.height() / 2 - 17, t.width(), 18), LINKS, name)
            f = schrift(gr - 1.5)
            p.setFont(f)
            p.setPen(QColor("#" + F.LEISE))
            p.drawText(QRectF(t.left(), r.top() + r.height() / 2, t.width(), 16), LINKS,
                       QFontMetricsF(f).elidedText(tipp, Qt.TextElideMode.ElideRight, t.width()))
        else:
            p.drawText(t, LINKS, name)
        if fest:
            p.setFont(schrift(gr, 600))
            p.setPen(QColor("#" + F.LEISE))
            p.drawText(r.adjusted(0, 0, -34, 0), RECHTS, z["text"])
        elif art == "taste":
            self._tasten(p, z, zonen, zone, hover)
        elif art == "an":
            self._schalter(p, z, zonen["schalter"])
        elif art == "wahl":
            self._wahl(p, z, zonen, zone)
        else:
            self._regler(p, z, zonen, zone)
        if "zurueck" in zonen:
            self._pfeil(p, zonen["zurueck"].center(), zone == "zurueck")

    @staticmethod
    def _pfeil(p, c: QPointF, hell: bool) -> None:
        """Kreispfeil: zurück auf den alten Wert."""
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#" + (F.WEISS if hell else GOLD)), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(QRectF(c.x() - 5.5, c.y() - 5.5, 11, 11), -100 * 16, 250 * 16)
        p.drawLine(QPointF(c.x() - 4.8, c.y() - 7), QPointF(c.x() - 4.8, c.y() - 2.6))
        p.drawLine(QPointF(c.x() - 4.8, c.y() - 2.6), QPointF(c.x() - 0.6, c.y() - 2.6))

    def _tasten(self, p, z, zonen, zone, hover: bool) -> None:
        legt = z.get("legt") if hover and zone != "zurueck" else ""      # im Bild gewählte Taste: hier würde sie landen
        ziel = min(int(zone[-1]) if zone.startswith("platz") else 0, len(z["tasten"]))
        for i in (0, 1):
            r, nimmt = zonen[f"platz{i}"], z.get("nimmt") == i
            (text, sorte), hell = z["tasten"][i] if i < len(z["tasten"]) else ("", ""), zone == f"platz{i}"
            f = schrift(self.l.gr, 700)
            if nimmt or legt and i == ziel:
                p.setPen(QPen(_verlauf(r), 1.6))
                p.setBrush(QColor(*A.RGB, 70))
                farbe, text = "#FFFFFF", ue("Taste …") if nimmt else legt
            elif sorte == "hub":
                p.setPen(QPen(QColor(VIOLETT.red(), VIOLETT.green(), VIOLETT.blue(), 200 if hell else 130), 1))
                p.setBrush(QColor(VIOLETT.red(), VIOLETT.green(), VIOLETT.blue(), 46))
                farbe = "#C9B8FF"
            elif not text or sorte == "tot":
                p.setPen(QPen(QColor(255, 255, 255, 120 if hell else 30), 1, Qt.PenStyle.DashLine))
                p.setBrush(QColor(255, 255, 255, 14 if hell else 4))
                farbe, text = "#" + (F.TEXT if hell else F.LEISE), text or "+"
            else:
                p.setPen(QPen(QColor(*A.RGB, 220 if hell else 110), 1))
                p.setBrush(QColor(*A.RGB, 60 if hell else 28))
                farbe = "#F2F5F8"
            p.drawRoundedRect(r, 7, 7)
            gr = self.l.gr
            while QFontMetricsF(f).horizontalAdvance(text) > r.width() - 8 and gr > 6:
                gr -= 0.5
                f = schrift(gr, 700)
            p.setFont(f)
            p.setPen(QColor(farbe))
            p.drawText(r, MITTE, text)

    def _schalter(self, p, z, r) -> None:
        an = bool(z["wert"])
        p.setPen(Qt.PenStyle.NoPen if an else QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(_verlauf(r) if an else QColor(255, 255, 255, 26))
        p.drawRoundedRect(r, 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF" if an else "#B7BEC8"))
        p.drawEllipse(QRectF(r.right() - 19 if an else r.left() + 3, r.top() + 3, 16, 16))
        p.setFont(schrift(self.l.gr, 600))
        p.setPen(QColor("#" + (F.TEXT if an else F.GEDIMMT)))
        p.drawText(QRectF(r.left() - 60, r.top(), 50, r.height()), RECHTS, ue("An") if an else ue("Aus"))

    def _wahl(self, p, z, zonen, zone) -> None:
        ganz = QRectF(min(q.left() for k, q in zonen.items() if k != "zurueck"), zonen.get("menue", zonen.get("wahl0")).top(), self.l.regler, 28)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawRoundedRect(ganz, 8, 8)
        p.setFont(schrift(self.l.gr, 700))
        if "menue" in zonen:
            for was, dx in (("weniger", 3), ("mehr", -3)):
                c, geht = zonen[was].center(), 0 <= z["wert"] + (1 if dx < 0 else -1) < len(z["namen"])
                p.setPen(QPen(QColor("#" + (F.WEISS if zone == was and geht else F.GEDIMMT if geht else F.AUS)), 1.8, Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(c.x() + dx / 2, c.y() - 4.5), QPointF(c.x() - dx, c.y()))
                p.drawLine(QPointF(c.x() - dx, c.y()), QPointF(c.x() + dx / 2, c.y() + 4.5))
            p.setPen(QColor("#" + (F.WEISS if zone == "menue" else F.TEXT)))
            p.drawText(zonen["menue"], MITTE, z["namen"][z["wert"]] if 0 <= z["wert"] < len(z["namen"]) else "–")
            return
        for i, name in enumerate(z["namen"]):
            r, an = zonen[f"wahl{i}"], i == z["wert"]
            if an or zone == f"wahl{i}":
                p.setPen(QPen(_verlauf(r), 1.3) if an else Qt.PenStyle.NoPen)
                p.setBrush(QColor(*A.RGB, 50) if an else QColor(255, 255, 255, 16))
                p.drawRoundedRect(r.adjusted(1.5, 1.5, -1.5, -1.5), 7, 7)
            p.setPen(QColor("#" + (F.WEISS if an else F.GEDIMMT)))
            p.drawText(r, MITTE, name)

    def _regler(self, p, z, zonen, zone) -> None:
        for was, text in (("weniger", "−"), ("mehr", "+")):
            r = zonen[was]
            p.setPen(QPen(QColor(255, 255, 255, 110 if zone == was else 34), 1))
            p.setBrush(QColor(255, 255, 255, 26 if zone == was else 10))
            p.drawEllipse(r)
            p.setPen(QColor("#" + F.TEXT))
            p.setFont(schrift(11, 600))
            p.drawText(r.adjusted(0, -1, 0, -1), MITTE, text)
        sp, von, bis = zonen["spur"], z["von"], z["bis"]
        ort = lambda v: sp.left() + sp.width() * min(1.0, max(0.0, (v - von) / max(1, bis - von)))      # noqa: E731
        y, x = sp.center().y() - 4, ort(z["wert"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 32))
        p.drawRoundedRect(QRectF(sp.left(), y - 2.5, sp.width(), 5), 2.5, 2.5)
        if bis - von <= 14:                                # wenige Stufen: man sieht, wie viele es sind
            p.setBrush(QColor(255, 255, 255, 70))
            for v in range(von, bis + 1):
                p.drawEllipse(QPointF(ort(v), y), 1.7, 1.7)
        p.setBrush(_verlauf(sp))
        p.drawRoundedRect(QRectF(sp.left(), y - 2.5, max(5.0, x - sp.left()), 5), 2.5, 2.5)
        alt = z.get("vorher")
        if alt is not None and alt != z["wert"]:           # da stand er vorher
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#" + GOLD), 1.6))
            p.drawEllipse(QPointF(ort(alt), y), 5, 5)
            p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(x, y), 7, 7)
        p.setFont(schrift(7.5, 500))
        p.setPen(QColor("#" + F.LEISE))
        ends = QRectF(sp.left() - 4, y + 7, sp.width() + 8, 12)
        p.drawText(ends, LINKS, z["enden"][0])
        p.drawText(ends, RECHTS, z["enden"][1])
        p.setFont(schrift(self.l.gr + 0.5, 700))
        p.setPen(QColor("#" + F.WEISS))
        b = zonen["mehr"].right()
        p.drawText(QRectF(b + 2, sp.top(), sp.left() - 32 + self.l.regler - b - 2, sp.height()), RECHTS, z["zeigen"](z["wert"]))

    # --- Maus
    def _unter(self, pos):
        for i, (z, r) in enumerate(self.felder):
            if z["art"] != "kopf" and r.contains(pos):
                return i, next((k for k, q in self.zonen(z, r).items() if q.adjusted(-2, -3, 2, 3).contains(pos)), "")
        return -1, ""

    def _ziehen(self, x: float) -> None:
        z, sp = self.zieht
        a = min(1.0, max(0.0, (x - sp.left()) / max(1.0, sp.width())))
        z["wert"] = round(z["von"] + a * (z["bis"] - z["von"]))
        self.update()

    def mouseMoveEvent(self, e) -> None:
        if self.zieht:
            self._ziehen(e.position().x())
            return
        u = self._unter(e.position())
        if u != self._hover:
            self._hover = u
            self.setCursor(Qt.CursorShape.PointingHandCursor if u[1] or u[0] >= 0 and self.felder[u[0]][0]["art"] == "taste"
                           else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = (-1, "")
        self.update()

    def mousePressEvent(self, e) -> None:
        i, was = self._unter(e.position())
        if i < 0:
            e.ignore()
            return
        z, r = self.felder[i]
        if e.button() == Qt.MouseButton.RightButton and was.startswith("platz"):
            self.l.weg.emit(z["k"], int(was[-1]))
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if was == "zurueck":
            self.l.zurueck.emit(z["k"])
        elif was.startswith("platz"):
            self.l.taste.emit(z["k"], int(was[-1]))
        elif z["art"] == "taste":
            self.l.gewaehlt.emit(z["k"])
        elif was == "schalter":
            self.l.neu.emit(z["k"], 1 - int(bool(z["wert"])))
        elif was.startswith("wahl"):
            if int(was[4:]) != z["wert"]:
                self.l.neu.emit(z["k"], int(was[4:]))
        elif was == "menue":
            self._menue(z, self.zonen(z, r)[was])
        elif was in ("weniger", "mehr"):
            v = z["wert"] + (1 if was == "mehr" else -1)
            if (0 <= v < len(z["namen"])) if z["art"] == "wahl" else z["von"] <= v <= z["bis"]:
                self.l.neu.emit(z["k"], v)
        elif was == "spur":
            self.zieht = (z, self.zonen(z, r)["spur"])
            self._start = z["wert"]
            self._ziehen(e.position().x())

    def mouseReleaseEvent(self, e) -> None:
        if self.zieht:
            z, self.zieht = self.zieht[0], None
            if z["wert"] != self._start:
                self.l.neu.emit(z["k"], z["wert"])

    def _menue(self, z, r) -> None:
        m = QMenu(self)
        m.setMinimumWidth(int(r.width()))
        for i, name in enumerate(z["namen"]):
            m.addAction(("●" if i == z["wert"] else "   ") + "   " + name).triggered.connect(
                lambda _=False, i=i: self.l.neu.emit(z["k"], i) if i != z["wert"] else None)
        m.popup(self.mapToGlobal(QPointF(r.left(), r.bottom() + 2).toPoint()))

    def event(self, e) -> bool:
        if e.type() == QEvent.Type.ToolTip:
            i, was = self._unter(QPointF(e.pos()))
            z = self.felder[i][0] if i >= 0 else {}
            t = z.get("tipps", {}).get(was) or (z.get("zurueck") if was == "zurueck" else "") or z.get("lang") or z.get("tipp") or ""
            if t:
                QToolTip.showText(e.globalPos(), t, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)


class OptionenListe(QScrollArea):
    neu = Signal(object, int)                              # (schlüssel, neuer Wert bzw. Platz in der Auswahl)
    taste = Signal(object, int)                            # Klick auf Tastenfeld 0/1
    weg = Signal(object, int)                              # Rechtsklick darauf
    zurueck = Signal(object)
    gewaehlt = Signal(object)

    def __init__(self, eltern, x, y, w, h, hoch: int, regler: int, kappe: int, gr: float, klein: bool):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.hoch, self.regler, self.kappe, self.gr, self.spalten, self.zeilen = hoch, float(regler), float(kappe), gr, 1, []
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet("QScrollArea { background: transparent; }"
                           "QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }"
                           "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
                           "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
                           f"QScrollBar::handle:vertical {{ background: #{F.LINIE}; border-radius: 3px; min-height: 24px; margin: 1px; }}")
        self.inhalt = _Inhalt(self, klein)
        self.setWidget(self.inhalt)
        self.viewport().setAutoFillBackground(False)
        self.inhalt.setAutoFillBackground(False)

    def setzen(self, zeilen: list, oben: bool = False) -> None:
        if self.inhalt.zieht:
            return
        self.zeilen = zeilen
        voll, eng = self.hoch, max(26, round(self.hoch * 0.78))
        for self.hoch in (*range(voll, eng - 1, -1), voll):     # fehlt nur wenig: Zeilen etwas zusammenschieben statt rollen (1.4.11)
            self.inhalt.legen(self.width() - 8)
            if self.inhalt.height() <= self.height():
                break
        self.zeile, self.hoch = self.hoch, voll
        self.inhalt.update()
        if oben:
            self.verticalScrollBar().setValue(0)

    def zone(self, k, was: str) -> QRectF:
        """Rechteck eines Bedienfelds im Inhalt (auch zum Hinrollen und Testen)."""
        z, r = next((z, r) for z, r in self.inhalt.felder if z.get("k") == k)
        return self.inhalt.zonen(z, r)[was]

    def hinrollen(self, k) -> None:
        r = next((r for z, r in self.inhalt.felder if z.get("k") == k), None)
        if r is not None:
            self.ensureVisible(10, int(r.center().y()), 0, int(r.height()))
