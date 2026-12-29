"""Seite Autos, oben (Wunsch 29.12.): Bild, Name und Werte des angeklickten Autos. Die Knöpfe rechts setzt die Seite dazu."""
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QLinearGradient, QPainter, QPixmap, QRadialGradient

from Module import vehicles
from . import carimages
from .cards import Karte, paar_verlauf, symbol_malen
from .language import ue
from .startparts import dreht, kreisel
from .ui import A, F, schrift

LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
EIN = 0.18                                   # s: so weich kommt das Bild herein
WARTEN = 160                                 # ms: wer mit den Pfeiltasten durch die Liste läuft, lädt nicht jedes Bild


def _weich(bild: QImage, b: int, h: int) -> QImage:
    """Foto auf b × h zuschneiden und zu allen Rändern hin ausblenden, damit kein Kasten in der Karte steht."""
    z = bild.scaled(b, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    z = z.copy((z.width() - b) // 2, (z.height() - h) // 2, b, h).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(z)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    for ende, rand in ((QPointF(b, 0), 0.16), (QPointF(0, h), 0.2)):
        g = QLinearGradient(QPointF(0, 0), ende)
        for stelle, deckt in ((0, 0), (rand * 0.5, 110), (rand, 255), (1 - rand, 255), (1 - rand * 0.5, 110), (1, 0)):
            g.setColorAt(stelle, QColor(0, 0, 0, deckt))
        p.fillRect(z.rect(), g)
    p.end()
    return z


class AutoFeld(Karte):
    def __init__(self, eltern, x, y, w, h, bild_breit: int, rechts_frei: int, gross: bool):
        super().__init__(eltern, x, y, w, h)
        self.verlauf = True
        self.bild_breit, self.rechts_frei, self.gross = bild_breit, rechts_frei, gross
        self.e, self.name, self.ort, self._sig = None, "", "", None
        self._bild, self._gemalt, self._seit, self._laedt = None, None, 0.0, False
        self._uhr = QTimer(self)
        self._uhr.setSingleShot(True)
        self._uhr.setInterval(WARTEN)
        self._uhr.timeout.connect(lambda: carimages.holen(self.modell()))
        carimages.melder.da.connect(self._bild_da)

    def modell(self) -> str:
        return carimages.kennung(self.e)

    def setzen_auto(self, e, name: str, ort: str) -> None:
        """e = Eintrag aus Lib/vehicles.json oder None, name = "" -> nichts gewählt, ort = wo es steht"""
        sig = (name, ort, (e or {}).get("n"))
        if sig == self._sig:
            return
        neu = self._sig is None or sig[2] != self._sig[2]
        self._sig, self.e, self.name, self.ort = sig, e, name, ort
        if neu:
            self._uhr.stop()
            m = self.modell()
            self._zeigen(carimages.fertig(m) if m else None)
            self._laden(bool(m) and self._bild is None and carimages.geht(m))
            if self._laedt:
                self._uhr.start()
        self.update()

    def _laden(self, an: bool) -> None:
        self._laedt = an
        dreht(self, an)

    def _zeigen(self, bild) -> None:
        self._bild, self._gemalt, self._seit = bild, None, time.perf_counter()

    def _bild_da(self, modell: str, bild) -> None:
        if modell != self.modell() or self._bild is not None:
            return
        self._laden(False)
        self._zeigen(None if bild.isNull() else bild)
        self.update()

    def werte(self) -> list:
        """[(Überschrift, Wert)] – klein nur das Wichtigste"""
        e = self.e
        if not e:
            return []
        alle = [(ue(vehicles.WERTE[k][0]), vehicles.text(e, k)) for k in ("vrwgs" if self.gross else "vr")]
        return alle + [(ue(vehicles.WERTE["p"][0]), vehicles.text(e, "p")), (ue("Zu haben"), vehicles.zu_haben(e, self.gross))]

    def malen_inhalt(self, p: QPainter) -> None:
        h = float(self.height())
        feld = QRectF(14, 10, self.bild_breit, h - 20)
        g = QRadialGradient(QPointF(feld.center().x(), feld.center().y() + h * 0.12), feld.width() * 0.56)   # Licht hinter dem Auto
        g.setColorAt(0, QColor(*A.RGB, 62))
        g.setColorAt(0.55, QColor(*A.RGB, 20))
        g.setColorAt(1, QColor(*A.RGB, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.save()
        p.setClipRect(QRectF(2, 2, self.width() - 4, h - 4))
        p.drawRect(QRectF(0, 0, feld.right() + 60, h))
        p.restore()
        if self._bild is not None:
            self._auto(p, feld)
        elif self._laedt:
            kreisel(p, QRectF(feld.center().x() - 13, feld.center().y() - 13, 26, 26), 2.4, self)
        else:
            symbol_malen(p, feld, "🚗", 46 if self.gross else 36, QColor(255, 255, 255, 46))
        x = feld.right() + (26 if self.gross else 14)
        b = self.width() - self.rechts_frei - x - (24 if self.gross else 10)
        self._text(p, x, b, h)

    def _auto(self, p: QPainter, feld: QRectF) -> None:
        dpr = self.devicePixelRatioF()
        if self._gemalt is None or self._gemalt.devicePixelRatio() != dpr:
            b, h = int(feld.width() * dpr), int(feld.height() * dpr)
            if carimages.ist_foto(self.modell()) and not self._bild.hasAlphaChannel():      # keine passende Schablone
                z = _weich(self._bild, b, min(h, int(b / 1.55)))
            else:
                z = self._bild.scaled(b, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            z.setDevicePixelRatio(dpr)
            self._gemalt = QPixmap.fromImage(z)
        t = min(1.0, (time.perf_counter() - self._seit) / EIN)
        b, h = self._gemalt.width() / dpr, self._gemalt.height() / dpr
        p.setOpacity(t)
        p.drawPixmap(QPointF(feld.center().x() - b / 2, feld.center().y() - h / 2), self._gemalt)
        p.setOpacity(1.0)
        if t < 1.0:
            QTimer.singleShot(8, self.update)

    def _text(self, p: QPainter, x: float, b: float, h: float) -> None:
        def zeile(y, hoch, text, gr, dicke, farbe, breit=b, xx=None):
            f = schrift(gr, dicke)
            p.setFont(f)
            p.setPen(farbe if isinstance(farbe, QColor) else QColor("#" + farbe))
            p.drawText(QRectF(x if xx is None else xx, y, breit, hoch), LINKS,
                       QFontMetricsF(f).elidedText(text, Qt.TextElideMode.ElideRight, breit))
        if not self.name:
            zeile(h / 2 - 24, 26, ue("Kein Auto gewählt"), 13 if self.gross else 11, 700, F.TEXT)
            zeile(h / 2 + 4, 20, ue("Klick unten in der Liste eins an"), 9.5 if self.gross else 9, 500, F.GEDIMMT)
            return
        e, w = self.e, self.werte()
        kopf, luft, paar = (34, 20, 42) if self.gross else (26, 16, 34)
        spalten = max(1, min(4 if self.gross else 2, int(b // 92)))
        reihen = -(-len(w) // spalten)
        ganz = kopf + (luft if e else 0) + (luft if self.ort else 0) + (8 + reihen * paar if w else 0)
        y = max(8.0, (h - ganz) / 2)
        zeile(y, kopf, self.name, 18 if self.gross else 13, 800, F.WEISS)
        y += kopf
        if e:
            zeile(y, luft, " · ".join(t for t in (e.get("h"), vehicles.klasse(e["k"])) if t), 9.5 if self.gross else 8.5, 600, F.GEDIMMT)
            y += luft
        if self.ort:
            zeile(y, luft, self.ort, 9.5 if self.gross else 8.5, 600, F.GRUEN)
            y += luft
        y += 8
        sb = b / spalten
        for i, (titel, wert) in enumerate(w):
            xx, yy = x + (i % spalten) * sb, y + (i // spalten) * paar
            zeile(yy, 14, titel, 8, 600, F.LEISE, sb - 8, xx)
            zeile(yy + 14, 20 if self.gross else 17, wert, 11 if self.gross else 9.5, 700, F.TEXT,
                  (sb if i + 1 < len(w) else x + b - xx) - 8, xx)
