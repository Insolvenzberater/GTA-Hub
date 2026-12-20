"""Karte bei T einstellen – nur im Hub (Wunsch 19.12.).

Webseiten haben oben und unten viel Beiwerk (Kopf, Menüs, Fuß). Hier wählst du über einem Bild der GANZEN Seite – in
genau der Größe, die sie bei T über GTA hat – in zwei Schritten:
  1. Sichtbarer Bereich: nur dieser Teil der Seite ist bei T zu sehen (Rest wird abgeschnitten)
  2. Minimap-Ausschnitt: aus dem schon zugeschnittenen Bereich der Teil, der angeheftet als Minimap über GTA steht
Den Minimap-Ausschnitt (Schritt 2) kannst du seit 20.12. auch bei T ändern (KartenRahmen), den sichtbaren Bereich nur hier.
"""
import threading

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QDialog, QWidget

from .sprache import ue
from .ui import F, Text, dunkel, schrift

MINI = 0.05                     # kleinster Ausschnitt (Anteil je Seite)


def als_qimage(a) -> QImage:
    """BGRA-Array (numpy) -> QImage (eigene Kopie)."""
    import numpy as np
    a = np.ascontiguousarray(a)
    h, w = a.shape[:2]
    return QImage(a.data, w, h, 4 * w, QImage.Format.Format_ARGB32).copy()


class AuswahlBild(QWidget):
    """Bild mit einem Rechteck darüber: Ecken/Kanten ziehen = Größe, Mitte ziehen = verschieben.
    Außerhalb wird abgedunkelt – so sieht man sofort, was bleibt."""
    geaendert = Signal()
    GRIFF = 12                  # px um Kanten/Ecken, die greifen

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setMouseTracking(True)
        self.bild = None        # QImage
        self.a = (0.0, 0.0, 1.0, 1.0)
        self.farbe = F.TUERKIS
        self.beschriftung = ""
        self.leer_text = ""
        self.grund = F.BG2      # None = durchsichtig (Rahmen bei T direkt über der Karte)
        self._zug = None

    def setzen(self, bild, a, farbe: str, beschriftung: str) -> None:
        self.bild, self.a, self.farbe, self.beschriftung = bild, tuple(a), farbe, beschriftung
        self.update()

    # --- Umrechnung --------------------------------------------------------------------------------------------------
    def _flaeche(self) -> QRectF:
        """Wo das Bild (eingepasst, Seitenverhältnis bleibt) im Widget steht."""
        if self.bild is None or self.bild.isNull():
            return QRectF(self.rect())
        bw, bh = self.bild.width(), self.bild.height()
        f = min(self.width() / max(1, bw), self.height() / max(1, bh))
        w, h = bw * f, bh * f
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _r(self) -> QRectF:
        fl = self._flaeche()
        x, y, b, h = self.a
        return QRectF(fl.x() + x * fl.width(), fl.y() + y * fl.height(), b * fl.width(), h * fl.height())

    # --- Zeichnen ----------------------------------------------------------------------------------------------------
    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # durchsichtig: Alpha 1 statt 0, sonst gingen Klicks unter Windows durch das Fenster hindurch
        p.fillRect(self.rect(), QColor("#" + self.grund) if self.grund else QColor(0, 0, 0, 1))
        if self.bild is None or self.bild.isNull():
            p.setPen(QColor("#" + F.GEDIMMT))
            p.setFont(schrift(11, 600))
            p.drawText(self.rect().adjusted(30, 30, -30, -30), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       self.leer_text)
            p.end()
            return
        fl = self._flaeche()
        p.drawImage(fl, self.bild)
        r = self._r()
        aussen = QPainterPath()
        aussen.addRect(fl)
        innen = QPainterPath()
        innen.addRect(r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 165))
        p.drawPath(aussen.subtracted(innen))
        c = QColor("#" + self.farbe)
        p.setPen(QPen(c, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r.adjusted(1, 1, -1, -1))
        p.setPen(QPen(QColor("#" + F.BG), 1.5))
        p.setBrush(c)
        for px, py in ((r.left(), r.top()), (r.right(), r.top()), (r.left(), r.bottom()), (r.right(), r.bottom())):
            p.drawRoundedRect(QRectF(px - 6, py - 6, 12, 12), 3, 3)
        for px, py in ((r.center().x(), r.top()), (r.center().x(), r.bottom())):
            p.drawRoundedRect(QRectF(px - 11, py - 3.5, 22, 7), 3, 3)
        for px, py in ((r.left(), r.center().y()), (r.right(), r.center().y())):
            p.drawRoundedRect(QRectF(px - 3.5, py - 11, 7, 22), 3, 3)
        if self.beschriftung and r.width() > 120 and r.height() > 34:
            f = schrift(9, 700)
            p.setFont(f)
            from PySide6.QtGui import QFontMetricsF
            fm = QFontMetricsF(f)
            t = fm.elidedText(self.beschriftung, Qt.TextElideMode.ElideRight, r.width() - 24)
            kasten = QRectF(r.left() + 8, r.top() + 8, fm.horizontalAdvance(t) + 16, fm.height() + 8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 170))
            p.drawRoundedRect(kasten, 5, 5)
            p.setPen(c)
            p.drawText(kasten, Qt.AlignmentFlag.AlignCenter, t)
        p.end()

    # --- Ziehen ------------------------------------------------------------------------------------------------------
    def _wo(self, pos: QPointF) -> str:
        r, d = self._r(), self.GRIFF
        x, y = pos.x(), pos.y()
        drin_x, drin_y = r.left() - d <= x <= r.right() + d, r.top() - d <= y <= r.bottom() + d
        k = ("o" if abs(y - r.top()) <= d and drin_x else "u" if abs(y - r.bottom()) <= d and drin_x else "") + \
            ("l" if abs(x - r.left()) <= d and drin_y else "r" if abs(x - r.right()) <= d and drin_y else "")
        return k or ("m" if r.contains(pos) else "")

    def mousePressEvent(self, e) -> None:
        if self.bild is None or e.button() != Qt.MouseButton.LeftButton:
            return
        w = self._wo(e.position())
        if w:
            self._zug = (w, e.position(), self.a)
        else:                                   # daneben geklickt: neues Rechteck aufziehen
            fl = self._flaeche()
            px = (e.position().x() - fl.x()) / max(1, fl.width())
            py = (e.position().y() - fl.y()) / max(1, fl.height())
            if 0 <= px <= 1 and 0 <= py <= 1:
                self.a = (px, py, MINI, MINI)
                self._zug = ("ur", e.position(), self.a)
                self.update()

    def mouseMoveEvent(self, e) -> None:
        pos = e.position()
        if not self._zug:
            form = {"l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
                    "o": Qt.CursorShape.SizeVerCursor, "u": Qt.CursorShape.SizeVerCursor,
                    "ol": Qt.CursorShape.SizeFDiagCursor, "ur": Qt.CursorShape.SizeFDiagCursor,
                    "or": Qt.CursorShape.SizeBDiagCursor, "ul": Qt.CursorShape.SizeBDiagCursor,
                    "m": Qt.CursorShape.SizeAllCursor}
            self.setCursor(form.get(self._wo(pos), Qt.CursorShape.CrossCursor if self.bild else Qt.CursorShape.ArrowCursor))
            return
        w, start, (x, y, b, h) = self._zug
        fl = self._flaeche()
        dx = (pos.x() - start.x()) / max(1, fl.width())
        dy = (pos.y() - start.y()) / max(1, fl.height())
        l, o, r_, u = x, y, x + b, y + h
        if w == "m":
            dx = max(-l, min(1 - r_, dx))
            dy = max(-o, min(1 - u, dy))
            l, r_, o, u = l + dx, r_ + dx, o + dy, u + dy
        else:
            if "l" in w: l = max(0.0, min(r_ - MINI, l + dx))
            if "r" in w: r_ = min(1.0, max(l + MINI, r_ + dx))
            if "o" in w: o = max(0.0, min(u - MINI, o + dy))
            if "u" in w: u = min(1.0, max(o + MINI, u + dy))
        self.a = (l, o, r_ - l, u - o)
        self.update()
        self.geaendert.emit()

    def mouseReleaseEvent(self, _e) -> None:
        if self._zug:
            self._zug = None
            self.geaendert.emit()


class KartenRahmen(AuswahlBild):
    """Wunsch 20.12.: Minimap-Ausschnitt auch bei T einstellen – ein Rahmen direkt über der Karte (der sichtbare Bereich
    selbst bleibt dem Hub vorbehalten). Durchsichtig, außerhalb abgedunkelt, nimmt nie den Fokus (Chat-Feld bleibt)."""

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("GTA Hub Karte")
        self.grund = None
        leer = QImage(1, 1, QImage.Format.Format_ARGB32)
        leer.fill(Qt.GlobalColor.transparent)
        self.bild = leer
        self.farbe = F.GRUEN
        self.beschriftung = ue("Minimap")

    def _flaeche(self) -> QRectF:
        return QRectF(self.rect())

    def zeigen(self, r, a) -> None:
        """r = (x, y, b, h) der sichtbaren Karte auf dem Bildschirm, a = Ausschnitt (Anteile)."""
        self.setGeometry(*(int(v) for v in r))
        if not self.isVisible():
            self.a = tuple(a)
            self.show()
            from . import winapi
            h = int(self.winId())
            winapi.ex_style_setzen(h, winapi.ex_style(h) | 0x08000000 | 0x80)    # NOACTIVATE, TOOLWINDOW
        self.update()


class Vorschau(QWidget):
    """Minimap-Vorschau: so steht der Ausschnitt später über GTA (abgerundet, leicht durchscheinend)."""

    def __init__(self, eltern):
        super().__init__(eltern)
        self.bild = None

    def setzen(self, bild) -> None:
        self.bild = bild
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#" + F.BG))
        if self.bild is not None and not self.bild.isNull():
            bw, bh = self.bild.width(), self.bild.height()
            f = min((self.width() - 20) / max(1, bw), (self.height() - 20) / max(1, bh))
            w, h = bw * f, bh * f
            r = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
            weg = QPainterPath()
            weg.addRoundedRect(r, 8, 8)
            p.setClipPath(weg)
            p.setOpacity(0.93)
            p.drawImage(r, self.bild)
            p.setClipping(False)
            p.setOpacity(1.0)
            p.setPen(QPen(QColor(255, 255, 255, 90), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 8, 8)
        p.end()


class KartenDialog(QDialog):
    """Zwei Schritte über einem echten Bild der Seite. Speichern übernimmt beides auf einmal."""
    _fertig = Signal(object, object)

    def __init__(self, eltern=None):
        super().__init__(eltern)
        from Module import karte
        self.karte = karte
        self.setWindowTitle(ue("Karten-Overlay einstellen"))
        self.setModal(False)
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        B, H = 1180, 780
        self.resize(B, H)
        self.setFixedSize(B, H)
        R = 24
        self.voll = None                        # BGRA der ganzen Seite
        self.skala = 1.0
        self.schritt = 1
        self.a1 = (0.0, 0.0, 1.0, 1.0)          # sichtbarer Bereich (Anteil der ganzen Seite)
        self.a2 = karte.ausschnitt()            # Minimap-Ausschnitt (Anteil des sichtbaren Bereichs)

        Text(self, R, 18, B - 2 * R, None, ue("Karten-Overlay einstellen"), groesse=16, gewicht=700, fg=F.TEXT)
        Text(self, R, 50, B - 2 * R, None,
             ue("Bild der ganzen Webseite – so groß, wie sie bei T über GTA steht. Ecken und Kanten ziehen, Mitte "
                "verschieben, daneben klicken = neu aufziehen."), groesse=9, fg=F.GEDIMMT)
        # Schritt-Reiter
        sw = 260
        self.k1 = Text(self, R, 84, sw, 40, "", groesse=10, gewicht=700, ausrichtung="mitte", mitte=True)
        self.k2 = Text(self, R + sw + 8, 84, sw, 40, "", groesse=10, gewicht=700, ausrichtung="mitte", mitte=True)
        self.k1.geklickt.connect(lambda: self._schritt(1))
        self.k2.geklickt.connect(lambda: self._schritt(2))
        self.erklaer = Text(self, R + 2 * sw + 24, 84, B - 2 * R - 2 * sw - 24, 40, "", groesse=9, fg=F.TEXT,
                            umbruch=True, mitte=True)
        # Bild + Vorschau
        oben, unten = 136, H - 76
        vb = 300
        self.wahl = AuswahlBild(self)
        self.wahl.setGeometry(R, oben, B - 2 * R - vb - 16, unten - oben)
        self.wahl.leer_text = ue("Lade ein Bild der Karte …")
        self.wahl.geaendert.connect(self._geaendert)
        xv = B - R - vb
        Text(self, xv, oben, vb, None, ue("MINIMAP-VORSCHAU"), groesse=8, gewicht=600, fg=F.LEISE)
        self.vorschau = Vorschau(self)
        self.vorschau.setGeometry(xv, oben + 20, vb, 230)
        self.info = Text(self, xv, oben + 262, vb, 200, "", groesse=9, fg=F.GEDIMMT, umbruch=True)
        # Fuß
        self.meldung = Text(self, R, H - 58, 420, 40, "", groesse=9, gewicht=600, fg=F.GEDIMMT, mitte=True,
                            umbruch=True)
        kb, kh = 150, 40
        x = B - R
        knoepfe = []
        for name, text, bg, fg in (("speichern", ue("✓  Speichern"), F.BTN_START, F.WEISS),
                                   ("abbrechen", ue("Abbrechen"), F.BTN_NORM, F.TEXT),
                                   ("zurueck", ue("↺  Zurücksetzen"), F.BG2, F.TEXT),
                                   ("laden", ue("⟳  Neu laden"), F.BG2, F.TEXT)):
            x -= kb
            k = Text(self, x, H - 58, kb, kh, text, groesse=10, gewicht=700, fg=fg, bg=bg, ausrichtung="mitte", mitte=True)
            k.setCursor(Qt.CursorShape.PointingHandCursor)
            knoepfe.append((name, k))
            x -= 10
        self.knoepfe = dict(knoepfe)
        self.knoepfe["speichern"].geklickt.connect(self._speichern)
        self.knoepfe["abbrechen"].geklickt.connect(self.close)
        self.knoepfe["zurueck"].geklickt.connect(self._zuruecksetzen)
        self.knoepfe["laden"].geklickt.connect(self._laden)
        for k in (self.k1, self.k2):
            k.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fertig.connect(self._geladen)
        self._schritt(1)
        dunkel(self)
        self._laden()

    # --- Laden -------------------------------------------------------------------------------------------------------
    def _laden(self) -> None:
        self.voll = None
        self.wahl.setzen(None, self.a1, F.TUERKIS, "")
        self.wahl.leer_text = ue("Lade ein Bild der Karte … (startet den Karten-Browser, falls er zu ist)")
        self.vorschau.setzen(None)
        self._melden(ue("Lädt …"), F.GEDIMMT)

        def los():
            try:
                a, k = self.karte.bild_zum_einstellen()
            except Exception as ex:                # nie den Hub mitreißen
                a, k = None, repr(ex)
            self._fertig.emit(a, k)
        threading.Thread(target=los, daemon=True, name="Karte-Einstellen").start()

    def _geladen(self, a, k) -> None:
        if a is None:
            grund = {"offen": ue("Die Karte ist gerade bei T offen – erst T schließen, dann „Neu laden“"),
                     "kein_browser": ue("Der Karten-Browser startet nicht – ist ein Chromium-Browser installiert?"),
                     "anmelden": ue("Die Karte ist gerade zum Anmelden offen – erst fertig anmelden"),
                     "kein_bild": ue("Kein Bild – die Seite lädt vielleicht noch. „Neu laden“ in ein paar Sekunden")}
            self.wahl.leer_text = grund.get(k, ue("Fehler: {1}", k))
            self.wahl.update()
            self._melden(self.wahl.leer_text, F.GELB)
            return
        self.voll, self.skala = a, k
        H, W = a.shape[:2]
        o, u, l, r = (v * k for v in self.karte.schnitt())
        if o + u >= H - 16 or l + r >= W - 16:
            o = u = l = r = 0
        self.a1 = (l / W, o / H, max(MINI, 1 - (l + r) / W), max(MINI, 1 - (o + u) / H))
        self._melden(ue("Bild geladen ({1} × {2}) – Rahmen einstellen, dann „Speichern“", W, H), F.GRUEN)
        self._zeigen()

    # --- Anzeige -----------------------------------------------------------------------------------------------------
    def _melden(self, text: str, farbe: str) -> None:
        self.meldung.setzen(text)
        self.meldung.farbe(farbe)

    def _schritt(self, n: int) -> None:
        if self.schritt == 1 and n == 2:
            self.a1 = self.wahl.a if self.voll is not None else self.a1
        elif self.schritt == 2 and n == 1:
            self.a2 = self.wahl.a if self.voll is not None else self.a2
        self.schritt = n
        for i, k, t in ((1, self.k1, ue("1   Sichtbarer Bereich")), (2, self.k2, ue("2   Minimap-Ausschnitt"))):
            k.setzen(t)
            k.farbe(F.WEISS if i == n else F.GEDIMMT, (F.TUERKIS_BG if i == 1 else F.GRUEN_BG) if i == n else F.BG2)
        self.erklaer.setzen(ue("Nur der Kartenteil der Seite – Kopf, Menüs und Fuß weg. Genau das siehst du bei T über GTA.")
                            if n == 1 else
                            ue("Aus dem sichtbaren Bereich der Teil, der angeheftet als Minimap über GTA steht."))
        self._zeigen()

    def _sichtbar(self):
        """Sichtbarer Bereich als Array (aus a1)."""
        a = self.voll
        H, W = a.shape[:2]
        x, y, b, h = self.a1
        return a[int(round(y * H)):int(round((y + h) * H)), int(round(x * W)):int(round((x + b) * W))]

    def _zeigen(self) -> None:
        if self.voll is None:
            return
        if self.schritt == 1:
            self.wahl.setzen(als_qimage(self.voll), self.a1, F.TUERKIS, ue("Bei T sichtbar"))
        else:
            self.wahl.setzen(als_qimage(self._sichtbar()), self.a2, F.GRUEN, ue("Minimap"))
        self._geaendert()

    def _geaendert(self) -> None:
        if self.voll is None:
            return
        if self.schritt == 1:
            self.a1 = self.wahl.a
        else:
            self.a2 = self.wahl.a
        s = self._sichtbar()
        H, W = s.shape[:2]
        x, y, b, h = self.a2
        m = s[int(round(y * H)):max(int(round(y * H)) + 2, int(round((y + h) * H))),
              int(round(x * W)):max(int(round(x * W)) + 2, int(round((x + b) * W)))]
        self.vorschau.setzen(als_qimage(m) if m.size else None)
        VH, VW = self.voll.shape[:2]
        self.info.setzen(ue("Bei T sichtbar: {1} × {2} px von {3} × {4}\nMinimap: {5} × {6} px\n\nDie Minimap zeigt "
                            "immer, was du zuletzt bei T auf der Karte gesehen hast – nur eben dieser Ausschnitt davon.",
                            W, H, VW, VH, m.shape[1], m.shape[0]))

    # --- Knöpfe ------------------------------------------------------------------------------------------------------
    def _zuruecksetzen(self) -> None:
        if self.schritt == 1:
            self.a1 = (0.0, 0.0, 1.0, 1.0)
        else:
            self.a2 = (0.0, 0.0, 1.0, 1.0)
        self._zeigen()

    def _speichern(self) -> None:
        if self.voll is None:
            self._melden(ue("Erst muss ein Bild der Karte geladen sein"), F.GELB)
            return
        self._schritt(self.schritt)            # aktuelles Rechteck übernehmen
        H, W = self.voll.shape[:2]
        x, y, b, h = self.a1
        k = self.skala or 1.0
        self.karte.schnitt_setzen(y * H / k, (1 - y - h) * H / k, x * W / k, (1 - x - b) * W / k)
        # Wunsch 20.12. (Karte bei T leer/falsch nach dem Umstellen): Die Seite muss bei T genau so groß bleiben wie auf
        # diesem Bild – sonst ordnet sie sich neu an und der Ausschnitt trifft etwas anderes. Also wird der sichtbare
        # Teil bei T so groß wie das gewählte Rechteck (Lage bleibt, nur Breite/Höhe passen sich an).
        r = self.karte._gta_flaeche()
        lx, ly, _lb, _lh = self.karte.lage(r)
        self.karte.lage_setzen(r, lx, ly, int(round(b * W)), int(round(h * H)))
        self.karte.ausschnitt_setzen(*self.a2)
        from .protokoll import protokoll
        protokoll(f"Karte: Bereich eingestellt (Schnitt {self.karte.schnitt()}, Minimap {tuple(round(v, 3) for v in self.a2)})")
        self.close()

    def closeEvent(self, e) -> None:
        threading.Thread(target=self.karte.verstecken, daemon=True).start()   # wieder normale Größe, versteckt
        super().closeEvent(e)
