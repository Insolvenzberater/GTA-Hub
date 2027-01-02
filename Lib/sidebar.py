"""Teile der Seitenleiste: Versions-Plakette, Update-Streifen, die Knöpfe für Chat-Ton und Controller."""
import math
import time

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QBrush, QColor, QConicalGradient, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import controller, update
from .cards import Griff, Kachel, Knopf, Plakette
from .language import ue
from .startparts import Fortschritt
from .ui import A, Balken, dunkel, F, Feld, schrift
from .version import VERSION


def _qf(hexfarbe: str, alpha: int = 255) -> QColor:
    c = QColor("#" + hexfarbe)
    c.setAlpha(alpha)
    return c


def _passend(text: str, breite: float, pt: float, gewicht: int = 700):
    """Schrift, mit der text sicher in breite passt (1.1.70: „1.1.30“ lief unter den Update-Knopf)."""
    while pt > 6:
        f = schrift(pt, gewicht)
        if QFontMetricsF(f).horizontalAdvance(text) <= breite:
            return f
        pt -= 0.25
    return schrift(pt, gewicht)


class VersionsPlakette(QWidget):
    """Wunsch 20.12.: links in der Leiste – Version mit Ampel-Punkt. Grün = aktuell, gelb = Update da („→ neue Nummer“,
    darüber liegt dann der UpdateStreifen). Die stündliche Suche läuft unsichtbar: kein „prüft …“ mehr (1.1.70).
    1.1.71 (Wunsch 22.12.: „sieht sonst so leer aus“): Solange nach dem Start noch nichts bekannt ist, dreht rechts eine
    kleine Ladeschnecke; „aktuell“ blendet dann an ihrer Stelle weich ein.
    Klick: Versionsfenster mit allen Neuerungen (2.0). Nach einem Update steht rechts „NEU“, bis man es einmal offen hatte."""
    klick = Signal()
    frisch = False                                       # gerade aktualisiert und noch nicht reingeschaut
    OFFEN = ("aus", "sucht")
    PUNKT = {"aktuell": F.GRUEN, "neu": F.GELB, "laedt": F.TUERKIS, "fertig": F.GRUEN}

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(x, y, w, h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.st, self.neueste = "aus", ""
        self.da = 0.0                                    # 0 = Schnecke, 1 = Ergebnis (dazwischen: Überblendung)
        self.winkel = 0.0
        self._dreh = QTimer(self)
        self._dreh.setInterval(16)
        self._dreh.timeout.connect(self._drehen)
        self._ein = QVariantAnimation(self)
        self._ein.setDuration(380)
        self._ein.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ein.setEndValue(1.0)
        self._ein.valueChanged.connect(self._einblenden)

    def setzen(self, st: str, neueste: str, tipp: str) -> None:
        if (st, neueste) != (self.st, self.neueste):
            self.st, self.neueste = st, neueste
            self.update()
        if st in self.OFFEN:
            self._ein.stop()
            self.da = 0.0
        elif self.da < 1 and self._ein.state() != QVariantAnimation.State.Running:
            if self.isVisible():
                self._ein.setStartValue(float(self.da))
                self._ein.start()
            else:
                self.da = 1.0
        self._dreh_pruefen()
        if tipp != self.toolTip():
            self.setToolTip(tipp)

    def _dreh_pruefen(self) -> None:
        """Dreht nur, solange man sie sieht – im Tray kostet das nichts."""
        soll = self.da < 1 and self.isVisible()
        if soll != self._dreh.isActive():
            self._dreh.start() if soll else self._dreh.stop()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._dreh_pruefen()

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        self._dreh.stop()

    def _drehen(self) -> None:
        self.winkel = (self.winkel - 5.5) % 360
        self.update()

    def _einblenden(self, v) -> None:
        self.da = float(v)
        self._dreh_pruefen()
        self.update()

    def _schnecke(self, p, deckung: float) -> None:
        """Dünner Ring, der sich nach hinten auflöst – im Mint-Türkis des Hubs."""
        r, m = 5.5, QPointF(self.width() - 18, self.height() / 2)
        g = QConicalGradient(m, self.winkel)
        g.setColorAt(0.0, _qf(F.TUERKIS, 235))
        g.setColorAt(0.35, _qf(F.GRUEN, 130))
        g.setColorAt(0.8, _qf(F.GRUEN, 0))
        g.setColorAt(1.0, _qf(F.GRUEN, 0))
        p.save()
        p.setOpacity(deckung)
        stift = QPen(QBrush(g), 1.8)
        p.setPen(stift)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(m, r, r)
        kopf = math.radians(self.winkel)                 # runder Kopf vorne
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_qf(F.TUERKIS, 235))
        p.drawEllipse(QPointF(m.x() + r * math.cos(kopf), m.y() - r * math.sin(kopf)), 0.9, 0.9)
        p.restore()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        farbe = self.PUNKT.get(self.st, F.LEISE)
        rand = {"aktuell": _qf(F.GRUEN, 50), "neu": _qf(F.GELB, 120)}.get(self.st, _qf(F.LINIE))
        p.setPen(QPen(rand, 1))
        p.setBrush(_qf(F.BG2))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 8, 8)
        m = QPointF(14, h / 2)
        if self.st in self.PUNKT:                        # weicher Schein um den Punkt
            g = QRadialGradient(m, 9)
            g.setColorAt(0.0, _qf(farbe, 110))
            g.setColorAt(1.0, _qf(farbe, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(m, 9, 9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_qf(farbe))
        p.drawEllipse(m, 3.6, 3.6)
        mitte = int(Qt.AlignmentFlag.AlignVCenter)
        if self.st in ("neu", "laedt", "fertig") and self.neueste:      # „1.1.30 → 1.1.70“ in einem Zug, passt immer
            alt, neu = VERSION, "  →  " + self.neueste
            f = _passend(alt + neu, w - 26 - 9, 9)
            b = QFontMetricsF(f).horizontalAdvance(alt)
            p.setFont(f)
            p.setPen(_qf(F.GEDIMMT))
            p.drawText(QRectF(26, 0, w - 26, h), mitte, alt)
            p.setPen(_qf(farbe))
            p.drawText(QRectF(26 + b, 0, w - 26 - b, h), mitte, neu)
            p.end()
            return
        v = "v" + VERSION
        f = schrift(9, 700)
        b = QFontMetricsF(f).horizontalAdvance(v)
        p.setFont(f)
        p.setPen(_qf(F.TEXT))
        p.drawText(QRectF(26, 0, w - 30, h), mitte, v)
        klein = {"aktuell": ue("aktuell"), "fehler": ue("offline"), "git": "Git"}.get(self.st, "")
        if self.da < 0.45:                               # erst die Schnecke weg, dann die Schrift – nie übereinander
            self._schnecke(p, 1 - self.da / 0.45)
        elif self.frisch and self.st == "aktuell":
            p.setOpacity((self.da - 0.45) / 0.55)
            f = schrift(7, 800)
            b = QFontMetricsF(f).horizontalAdvance(ue("NEU")) + 14
            c = QRectF(w - b - 7, h / 2 - 8.5, b, 17)
            g = QLinearGradient(c.left(), 0, c.right(), 0)
            g.setColorAt(0, _qf(F.GRUEN))
            g.setColorAt(1, _qf(F.TUERKIS))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(c, 8.5, 8.5)
            p.setFont(f)
            p.setPen(_qf("06231C"))
            p.drawText(c, int(Qt.AlignmentFlag.AlignCenter), ue("NEU"))
        elif klein:
            p.setOpacity((self.da - 0.45) / 0.55)
            p.setFont(_passend(klein, w - 10 - 26 - b - 5, 8, 400))
            p.setPen(_qf(F.GRUEN, 200) if self.st == "aktuell" else _qf(F.LEISE))
            p.drawText(QRectF(0, 0, w - 10 + 5 * (1 - self.da), h), mitte | int(Qt.AlignmentFlag.AlignRight), klein)
        p.end()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.klick.emit()


class UpdateStreifen(QWidget):
    """1.1.70 / 1.2.6: farbiger Knopf in der Leiste. Als Update-Knopf liegt er über der Versions-Plakette und ist nur da,
    wenn es etwas zu tun gibt: Gold = Klick installiert, Türkis = lädt (füllt sich), Grün = Neustart, Rot = nochmal.
    auf(0..1) meldet dem Fenster, wie weit er offen ist."""
    klick = Signal()
    auf = Signal(float)
    FARBEN = {"gold": ("FCD34D", "E0A10E", "1C1408"), "gold_an": ("FDE68A", "F59E0B", "1C1408")}

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(x, y, w, h)
        self.setMouseTracking(True)
        self.art = self.text = self.unter = ""
        self.anteil, self.offen, self._hover, self._glanz = 0.0, 0.0, False, -1.0
        self._weg = QVariantAnimation(self)
        self._weg.setDuration(320)
        self._weg.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._weg.valueChanged.connect(self._schieben)
        self._weg.finished.connect(self._offen_fertig)
        self._licht = QVariantAnimation(self)            # einmal Glanz drüber, wenn er aufgeht – kein Dauerblinken
        self._licht.setDuration(900)
        self._licht.setStartValue(-0.3)
        self._licht.setEndValue(1.3)
        self._licht.valueChanged.connect(self._glanz_setzen)
        self.gezeigt = 0.0                               # der Balken gleitet dem echten Fortschritt hinterher
        self._welle = 0.0
        self._lauf = QTimer(self)
        self._lauf.setInterval(16)
        self._lauf.timeout.connect(self._balken_takt)
        self.hide()

    def _balken_takt(self) -> None:
        self.gezeigt = min(self.anteil, self.gezeigt + max(0.004, (self.anteil - self.gezeigt) * 0.09))
        self._welle = (self._welle + 0.014) % 1.0
        self.update()

    def setzen(self, art: str, text: str = "", anteil: float = 0.0, tipp: str = "", sofort: bool = False) -> None:
        """art: "" = zu · gold · laedt · gruen · rot"""
        ziel = 1.0 if art else 0.0
        if art == "laedt" and self.art != "laedt":
            self.gezeigt = anteil if sofort else 0.0
        if (art == "laedt") != self._lauf.isActive():
            self._lauf.start() if art == "laedt" else self._lauf.stop()
        if art and (art, text, round(anteil, 2)) != (self.art, self.text, round(self.anteil, 2)):
            self.art, self.text, self.anteil = art, text, anteil
            self.setCursor(Qt.CursorShape.ArrowCursor if art == "laedt" else Qt.CursorShape.PointingHandCursor)
            self.update()
        if tipp != self.toolTip():
            self.setToolTip(tipp)
        if sofort or not self.window().isVisible():
            self._weg.stop()
            if self.offen != ziel:
                self._schieben(ziel)
            self._ziel = ziel
        elif getattr(self, "_ziel", 0.0) != ziel:
            self._ziel = ziel
            self._weg.stop()
            self._weg.setStartValue(float(self.offen))
            self._weg.setEndValue(ziel)
            self._weg.start()

    def _schieben(self, v) -> None:
        self.offen = float(v)
        self.setVisible(self.offen > 0.01)
        self.auf.emit(self.offen)
        self.update()

    def _offen_fertig(self) -> None:
        if self.offen >= 0.99 and self.art == "gold":
            self._licht.start()

    def _glanz_setzen(self, v) -> None:
        self._glanz = float(v)
        self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setOpacity(self.offen)
        r = QRectF(0.5, 0.5 - (1 - self.offen) * h * 0.5, w - 1, h - 1)
        pfad = QPainterPath()
        pfad.addRoundedRect(r, 8, 8)
        if self.art == "gold":
            o, u, tf = self.FARBEN["gold_an" if self._hover else "gold"]
            g = QLinearGradient(0, r.top(), 0, r.bottom())
            g.setColorAt(0, _qf(o))
            g.setColorAt(1, _qf(u))
            p.fillPath(pfad, QBrush(g))
            if -0.3 < self._glanz < 1.3:
                x = self._glanz * w
                g = QLinearGradient(x - 26, 0, x + 26, 10)
                g.setColorAt(0, QColor(255, 255, 255, 0))
                g.setColorAt(0.5, QColor(255, 255, 255, 130))
                g.setColorAt(1, QColor(255, 255, 255, 0))
                p.fillPath(pfad, QBrush(g))
        else:
            tf = {"laedt": F.TUERKIS, "gruen": F.GRUEN, "rot": F.ROT}.get(self.art, F.TEXT)
            p.fillPath(pfad, _qf(F.BG2))
            p.fillPath(pfad, _qf(tf, 60 if self._hover and self.art != "laedt" else 34))
            if self.art == "laedt" and self.gezeigt > 0:
                b = w * min(1.0, self.gezeigt)
                p.save()
                p.setClipPath(pfad)
                g = QLinearGradient(0, 0, w, 0)          # Mint -> Türkis wie überall im Hub
                g.setColorAt(0, _qf(F.GRUEN, 200))
                g.setColorAt(1, _qf(F.TUERKIS, 230))
                p.fillRect(QRectF(0, 0, b, h), QBrush(g))
                x = self._welle * (w + 90) - 45          # Lichtwelle läuft durch den gefüllten Teil
                g = QLinearGradient(x - 40, 0, x + 40, 0)
                for s, a in ((0, 0), (0.5, 105), (1, 0)):
                    g.setColorAt(s, QColor(255, 255, 255, a))
                p.fillRect(QRectF(0, 0, b, h), QBrush(g))
                kante = QLinearGradient(b - 14, 0, b, 0)  # heller Rand vorne
                kante.setColorAt(0, QColor(255, 255, 255, 0))
                kante.setColorAt(1, QColor(255, 255, 255, 120 if b < w - 1 else 0))
                p.fillRect(QRectF(max(0, b - 14), 0, min(14, b), h), QBrush(kante))
                p.restore()
            p.setPen(QPen(_qf(tf, 130), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pfad)
        if self.art == "laedt":                          # dunkel auf dem Balken, hell daneben – immer lesbar
            text = (ue("Lädt …") if self.gezeigt < update.LADE_TEIL else ue("Installiert …")) + f"  {int(self.gezeigt * 100 + 0.5)} %"
            p.setFont(_passend(text, w - 14, 9))
            b = w * min(1.0, self.gezeigt)
            for bereich, farbe in ((QRectF(0, 0, b, h), "06231C"), (QRectF(b, 0, w - b, h), F.TEXT)):
                p.setClipRect(bereich)
                p.setPen(_qf(farbe))
                p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), text)
        else:
            p.setPen(_qf(tf))
            o = r
            if self.unter:                               # 1.2.12 (Wunsch 24.12.): deine Version bleibt immer zu lesen
                o = QRectF(r.x(), r.y() + 2.5, w - 1, 15)
                p.setFont(_passend(self.unter, w - 12, 7.5, 500))
                p.drawText(QRectF(r.x(), r.y() + 15.5, w - 1, 12), int(Qt.AlignmentFlag.AlignCenter), self.unter)
            p.setFont(_passend(self.text, w - 14, 9))
            p.drawText(o, int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()

    def _hover_setzen(self, an: bool) -> None:
        if an != self._hover:
            self._hover = an
            self.update()

    def enterEvent(self, e) -> None:
        self._hover_setzen(True)

    def leaveEvent(self, e) -> None:
        self._hover_setzen(False)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.art != "laedt":
            self.klick.emit()


class ChatTonKnopf(Knopf):
    """1.3.15 (Wunsch 26.12.): Chat-Töne an/aus neben dem GTA-Knopf – Sprechblase, stumm mit Strich hindurch."""
    stumm = False

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        if self.stumm:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            m, d = QRectF(self.rect()).center(), 7.5
            for farbe, breite in ((F.ROT_BG, 4.2), (F.ROT, 1.6)):       # erst eine Lücke, dann der Strich
                p.setPen(QPen(QColor("#" + farbe), breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(m.x() - d, m.y() - d), QPointF(m.x() + d, m.y() + d))
            p.end()


class PadKnopf(Knopf):
    """1.5.8 (Wunsch 27.12.): eine Kachel – links der selbst gezeichnete Controller, daneben der Stand, alles ein Klick.
    an = wie ein gewählter Knopf („Vollbild“) · geht = blendet gleich beim Klick aus (1.5.11) · aus = vom Hub abgeschaltet, mit Strich ·
    kein = matt. Kein Rot: aus ist gewollt."""
    HOVER = {"an": "Ausschalten", "aus": "Einschalten"}    # beim Drüberfahren: was der Klick macht
    zustand, text_, licht = "kein", "", 0.0                  # licht 0..1: wie stark er gerade leuchtet

    def zeigen(self, zustand: str, text: str) -> None:
        if (zustand, text) != (self.zustand, self.text_):
            self.zustand, self.text_ = zustand, text
            self.update()
        if self._ziel() != self.licht and not hasattr(self, "_takt"):
            self._takt = QTimer(self)
            self._takt.setTimerType(Qt.TimerType.PreciseTimer)
            self._takt.timeout.connect(self._schritt)
        if self._ziel() != self.licht and not self._takt.isActive():
            self._um = time.perf_counter()
            self._takt.start(8)

    def _ziel(self) -> float:
        return 1.0 if self.zustand == "an" else 0.0

    def _schritt(self) -> None:
        jetzt, ziel = time.perf_counter(), self._ziel()
        d, self._um = min(0.1, jetzt - self._um) / 0.25, jetzt       # in 0,25 s von ganz an nach ganz aus
        self.licht = min(ziel, self.licht + d) if ziel > self.licht else max(ziel, self.licht - d)
        if not self.isVisible() or self.licht == ziel:
            self._takt.stop()
        self.update()

    @staticmethod
    def umriss() -> QPainterPath:
        """Gehäuse in einem Feld von 24×17, Mitte bei (12, 8.5)."""
        w = QPainterPath(QPointF(7.2, 1.6))
        w.cubicTo(8.6, 1.6, 8.9, 2.7, 10.2, 2.7)          # linke Schulter in die Mulde
        w.lineTo(13.8, 2.7)
        w.cubicTo(15.1, 2.7, 15.4, 1.6, 16.8, 1.6)
        w.cubicTo(19.6, 1.6, 21.0, 3.4, 21.8, 6.6)        # rechte Flanke in den Griff
        w.cubicTo(22.5, 9.4, 23.1, 12.4, 22.5, 14.2)
        w.cubicTo(21.9, 16.1, 19.9, 16.3, 18.6, 14.8)
        w.cubicTo(17.4, 13.4, 16.8, 12.0, 15.2, 12.0)
        w.lineTo(8.8, 12.0)
        w.cubicTo(7.2, 12.0, 6.6, 13.4, 5.4, 14.8)
        w.cubicTo(4.1, 16.3, 2.1, 16.1, 1.5, 14.2)
        w.cubicTo(0.9, 12.4, 1.5, 9.4, 2.2, 6.6)
        w.cubicTo(3.0, 3.4, 4.4, 1.6, 7.2, 1.6)
        w.closeSubpath()
        return w

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        klick = self.HOVER.get(self.zustand, "") if self._hover and not controller.laeuft else ""
        text = ue(klick) if klick else self.text_
        links = round((self.width() - 24 - 7 - QFontMetricsF(self.font()).horizontalAdvance(text)) / 2)
        l, m = self.licht, QPointF(links + 12.0, self.height() / 2)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        def misch(a: str, b: str, d: int = 255) -> QColor:
            x, y = QColor("#" + a), QColor("#" + b)
            return QColor(*(round(u + (v - u) * l) for u, v in zip(x.getRgb()[:3], y.getRgb()[:3])), d)
        matt = F.AUS if self.zustand == "kein" else F.GEDIMMT
        p.save()
        p.translate(m.x() - 12, m.y() - 8.5)
        g = QLinearGradient(0, 0, 24, 17)                # Mint -> Türkis wie die Konto-Kachel
        g.setColorAt(0, misch(matt, A.H1))
        g.setColorAt(1, misch(matt, A.H2))
        flaeche = QLinearGradient(0, 1, 0, 16)
        flaeche.setColorAt(0, misch(matt, A.H1, round(34 + 36 * l)))
        flaeche.setColorAt(1, misch(matt, A.H1, round(10 + 8 * l)))
        p.setPen(QPen(QBrush(g), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(flaeche))
        p.drawPath(self.umriss())
        p.setPen(QPen(QBrush(g), 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 4.9), QPointF(7.0, 8.5))        # Steuerkreuz
        p.drawLine(QPointF(5.2, 6.7), QPointF(8.8, 6.7))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        for x, y in ((17.0, 4.8), (17.0, 8.6), (15.1, 6.7), (18.9, 6.7)):   # vier Knöpfe
            p.drawEllipse(QPointF(x, y), 0.85, 0.85)
        p.restore()
        if self.zustand == "aus":
            for farbe, breite in ((F.BTN_NORM, 4.4), (F.GEDIMMT, 1.6)):     # erst eine Lücke, dann der Strich
                p.setPen(QPen(_qf(farbe), breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(m.x() - 9, m.y() - 8), QPointF(m.x() + 9, m.y() + 8))
        p.setFont(self.font())
        p.setPen(_qf(F.WEISS) if klick else misch(F.LEISE if self.zustand == "kein" else F.GEDIMMT, F.BLAU_HELL))
        p.drawText(QRectF(links + 31, 0, self.width() - links - 31, self.height()),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        p.end()
