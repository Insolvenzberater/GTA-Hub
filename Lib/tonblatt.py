"""Wunsch 20.12.: Auswahl-Karten direkt im Hub-Fenster statt Windows-Menüs (QMenu).

Menüs sind eigene Popup-Fenster: sie können am Bildschirmrand abgeschnitten werden, flackern beim Neuaufbau und
fühlen sich fremd an. Diese Karten sind ein Teil des Hub-Fensters, im Stil der Commend-Meldung (dunkles Glas,
Verlaufsrahmen Türkis → Blau), blenden weich ein und lassen sich mit Klick daneben, ✕ oder Esc schließen.

- TonBlatt: Chat-Töne an/aus, Server-Smileys/Bilder an/aus und für jede Art (neue Nachricht, Erwähnung,
  sucht Hilfe) die Ton-Auswahl als Spalte. Klick wählt und spielt vor, ▶ spielt nur vor.
- ListenAuswahl: schlanke Liste unter einem Feld (z. B. die gespeicherten Discord-Kanäle).
"""
import os

from PySide6.QtCore import QAbstractNativeEventFilter, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import klang, zeit
from .sprache import ue
from .ui import schrift

from .ui import AKZENT_WAHL
NACHT = AKZENT_WAHL == "nacht"
if NACHT:                                                 # 1.1.15: Töne-Karte in Nachtgrün
    TUERKIS, BLAU = QColor("#15EBC6"), QColor("#14C5A0")
    ARTEN = (("neu", "NEUE NACHRICHT", "jede neue Nachricht im Kanal", QColor("#15EBC6")),
             ("erwaehnt", "ERWÄHNUNG / ANTWORT", "@dich oder eine Antwort an dich", QColor("#5EEAD4")),
             ("gesuch", "SUCHT HILFE", "LF3, need help …", QColor("#F5B642")))
else:
    TUERKIS, BLAU = QColor("#22D3EE"), QColor("#3B82F6")
    ARTEN = (("neu", "NEUE NACHRICHT", "jede neue Nachricht im Kanal", QColor("#22D3EE")),
             ("erwaehnt", "ERWÄHNUNG / ANTWORT", "@dich oder eine Antwort an dich", QColor("#60A5FA")),
             ("gesuch", "SUCHT HILFE", "LF3, need help …", QColor("#F5B642")))


def _glas(p: QPainter, r: QRectF, rund: float, rahmen: float = 1.6, schein: bool = True) -> None:
    """Dunkle Glas-Karte mit Verlaufsrahmen (wie Commend-Meldung / HubHinweis)."""
    if schein:                                            # leiser Schatten / Schein drumherum
        for i, a in ((10, 18), (6, 26), (3, 34)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, a))
            p.drawRoundedRect(r.adjusted(-i, -i + 4, i, i + 4), rund + i, rund + i)
    g = QLinearGradient(0, r.top(), 0, r.bottom())
    g.setColorAt(0, QColor(5, 30, 29, 253) if NACHT else QColor(30, 35, 46, 252))
    g.setColorAt(1, QColor(0, 4, 6, 253) if NACHT else QColor(15, 18, 25, 252))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(r, rund, rund)
    rg = QLinearGradient(r.left(), r.top(), r.right(), r.bottom())
    rg.setColorAt(0, _mit(TUERKIS, 200))
    rg.setColorAt(1, _mit(BLAU, 110))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QBrush(rg), rahmen))
    p.drawRoundedRect(r, rund, rund)


def _mit(c: QColor, a: int) -> QColor:
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c


class _Blatt(QWidget):
    """Grundlage: deckt das ganze Hub-Fenster ab, blendet weich ein/aus, Klick daneben / Esc schließt."""
    EIN, AUS = 170, 130
    ABDUNKELN = 150

    def __init__(self, eltern: QWidget):
        super().__init__(eltern)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._a, self._seit, self._zu = 0.0, 0.0, False
        self._hover = None
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)   # 1.1.3: gleichmäßige Bilder (grober Takt ruckelt)
        self._uhr.timeout.connect(self._tick)
        self.hide()

    # --- auf / zu -------------------------------------------------------------------------------------------
    def zeigen(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self._zu, self._seit = False, zeit.jetzt()
        self.show()
        self.raise_()
        self.setFocus()
        self._uhr.start(16)
        self.update()
        if hasattr(self, "_admin_ablage"):
            self._admin_ablage()

    def schliessen(self) -> None:
        if self._zu or not self.isVisible():
            return
        self._zu, self._seit = True, zeit.jetzt()
        self._uhr.start(16)

    def _tick(self) -> None:
        t = zeit.jetzt() - self._seit
        if self._zu:
            self._a = max(0.0, 1 - t / self.AUS)
            if self._a <= 0:
                self._uhr.stop()
                self.hide()
                self.zu()
                return
        else:
            self._a = 1 - (1 - min(1.0, t / self.EIN)) ** 3
            if t >= self.EIN:
                self._uhr.stop()
        self.update(self.neu_malen())

    def neu_malen(self):
        """Fläche, die sich beim Ein-/Ausblenden ändert (Unterklassen: kleiner = flüssiger)."""
        return self.rect()

    def zu(self) -> None:
        """Nach dem Ausblenden (für Unterklassen)."""

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.schliessen()
            return
        super().keyPressEvent(e)

    def karte(self) -> QRectF:
        raise NotImplementedError

    def treffer(self, pos: QPointF):
        return None

    def klick(self, ziel) -> None:
        pass

    def mouseMoveEvent(self, e) -> None:
        h = self.treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h is not None else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()

    def mousePressEvent(self, e) -> None:
        if self._zu:
            return
        pos = e.position()
        if not self.karte().contains(pos):
            self.schliessen()
            return
        ziel = self.treffer(pos)
        if ziel is not None:
            self.klick(ziel)
            self.update()

    def resizeEvent(self, e) -> None:
        self.update()


EIGEN_SICHTBAR = 4            # so viele eigene Töne sind ohne Scrollen zu sehen


class TonBlatt(_Blatt):
    """Chat-Töne & Bilder: zwei Schalter oben, darunter je Art eine Spalte mit allen Tönen."""

    def __init__(self, eltern: QWidget, ton_an, ton_umschalten, smileys_an, smileys_umschalten, eigene_datei,
                 nach_aenderung=None):
        """eigene_datei(art) öffnet den Datei-Dialog und liefert den neuen Schlüssel (oder "")."""
        super().__init__(eltern)
        self.ton_an, self.ton_umschalten = ton_an, ton_umschalten
        self.smileys_an, self.smileys_umschalten = smileys_an, smileys_umschalten
        self.eigene_datei, self.nach_aenderung = eigene_datei, nach_aenderung
        self._ziele = []                                  # (rect, ziel) – beim Zeichnen gesammelt
        self._regler = {}                                 # art -> Schiene (QRectF) der Lautstärke
        self._zieht = None                                # art, solange ein Regler gezogen wird
        self._laut = {}                                   # art -> Wert während des Ziehens
        self._scroll, self._ziel_scroll, self._flaechen = {}, {}, {}   # Bildlauf der eigenen Töne je Spalte
        self._offen = None                                # Art, deren Standard-Auswahl gerade aufgeklappt ist
        self._spalten, self._ablage = {}, {}              # 1.1.32: art -> Spalte / Fläche „Eigene“ (Drag & Drop)
        self._drop = None                                 # art, über der gerade Dateien gezogen werden
        self.setAcceptDrops(True)
        self._scroll_uhr = QTimer(self)
        self._scroll_uhr.timeout.connect(self._scroll_tick)

    # --- 1.1.38: Ziehen geht auch, wenn der Hub als Administrator läuft ------------------------------------------
    # Der Hub läuft als Admin (Eingabe-Sperre). Windows lässt dann kein Drag & Drop aus normalen Programmen (Explorer,
    # Browser) zu – Qts Ablage (OLE) bekommt nie etwas. Ausweg wie bei anderen Admin-Programmen: die OLE-Ablage des
    # Fensters abmelden, den alten Weg (WM_DROPFILES) anmelden und genau diese Nachrichten durch die Sperre lassen.
    _filter = None

    def _admin_ablage(self) -> None:
        import ctypes
        try:
            if not ctypes.windll.shell32.IsUserAnAdmin():
                return                                    # ohne Admin klappt das normale Ziehen (mit Hervorhebung)
            hwnd = int(self.window().winId())
            ctypes.windll.ole32.RevokeDragDrop(ctypes.c_void_p(hwnd))
            ctypes.windll.shell32.DragAcceptFiles(ctypes.c_void_p(hwnd), True)
            f = ctypes.windll.user32.ChangeWindowMessageFilterEx
            for m in (0x0233, 0x004A, 0x0049):            # WM_DROPFILES, WM_COPYDATA, WM_COPYGLOBALDATA
                f(ctypes.c_void_p(hwnd), m, 1, None)      # MSGFLT_ALLOW
            if TonBlatt._filter is None:
                from PySide6.QtWidgets import QApplication
                TonBlatt._filter = _DropFilter()
                QApplication.instance().installNativeEventFilter(TonBlatt._filter)
            TonBlatt._filter.ziele[hwnd] = self
        except Exception as ex:
            from .protokoll import protokoll
            protokoll(f"Chat-Ton: Ziehen als Admin ging nicht einzurichten ({ex!r})")

    def dateien_abgelegt(self, dateien: list, x: int, y: int) -> None:
        """WM_DROPFILES: x, y = Bildpunkte im Fenster (physisch)."""
        if not self.isVisible():
            return
        top = self.window()
        dpr = top.devicePixelRatioF() or 1.0
        from PySide6.QtCore import QPoint
        pos = self.mapFrom(top, QPoint(round(x / dpr), round(y / dpr)))
        dateien = [d for d in dateien if os.path.splitext(d)[1].lower() in klang.EIGEN_ENDUNGEN]
        self._aufnehmen(self._drop_spalte(QPointF(pos)), dateien)

    # --- 1.1.32 (Wunsch 21.12.): WAV/MP3 aus dem Explorer direkt in eine Spalte ziehen ------------------------
    @staticmethod
    def _ton_dateien(e) -> list:
        md = e.mimeData()
        if not md.hasUrls():
            return []
        return [u.toLocalFile() for u in md.urls() if u.isLocalFile()
                and os.path.splitext(u.toLocalFile())[1].lower() in klang.EIGEN_ENDUNGEN]

    def _drop_spalte(self, pos):
        if not self.ton_an():
            return None
        return next((art for art, r in self._spalten.items() if r.contains(pos)), None)

    def dragEnterEvent(self, e) -> None:
        if self._ton_dateien(e):
            e.acceptProposedAction()
            self._drop = self._drop_spalte(e.position())
            self.update()
        else:
            e.ignore()

    def dragMoveEvent(self, e) -> None:
        art = self._drop_spalte(e.position()) if self._ton_dateien(e) else None
        if art != self._drop:
            self._drop = art
            self.update()
        if art:
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, e) -> None:
        self._drop = None
        self.update()

    def dropEvent(self, e) -> None:
        art, self._drop = self._drop_spalte(e.position()), None
        dateien = self._ton_dateien(e)
        if not art or not dateien:
            e.ignore()
            self.update()
            return
        e.acceptProposedAction()
        self._aufnehmen(art, dateien)

    def _aufnehmen(self, art, dateien: list) -> None:
        self._drop = None
        if not art or not dateien:
            self.update()
            return
        from .protokoll import protokoll
        neu = ""
        for d in dateien:
            try:
                neu = klang.eigen_hinzufuegen(d, art)
                protokoll(f"Chat-Ton: eigener Ton hinzugefügt per Ziehen ({art}: {os.path.basename(d)})")
            except Exception as ex:
                protokoll(f"Chat-Ton: Datei ging nicht ({os.path.basename(d)}: {ex!r})")
        if neu:                                           # den letzten gleich wählen und anspielen
            self._ziel_scroll[art] = 1e9
            self._scroll_uhr.start(16)
            klang.wahl_setzen(art, neu)
            klang.stumm_setzen(art, False)
            klang.spielen(neu, art)
            if self.nach_aenderung:
                self.nach_aenderung()
        self.activateWindow()
        self.setFocus()
        self.update()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape and self._offen:     # Esc: erst die Liste zu, dann die Karte
            self._offen = None
            self.update()
            return
        super().keyPressEvent(e)

    def zu(self) -> None:
        if self.nach_aenderung:
            self.nach_aenderung()

    # --- Maße ------------------------------------------------------------------------------------------------
    def _mass(self):
        w, h = self.width(), self.height()
        klein = h < 760
        s = 1.0 if klein else min(1.5, h / 760)
        zeilen = 1 + EIGEN_SICHTBAR + 1                     # 1.1.31: Standard-Auswahlfeld, eigene (scrollen), ＋
        zh = 26 * s
        kopf = 50 * s + 64 * s + 18 * s + 44 * s + 34 * s + 20 * s + 8 * s + 32 * s  # … „Standard“, „Eigene“
        fuss = 34 * s
        pad = 22 * s
        noetig = pad * 2 + kopf + zeilen * (zh + 4 * s) + fuss
        if noetig > h - 30:                               # passt nicht: Zeilen etwas enger
            zh = max(20.0, (h - 30 - pad * 2 - kopf - fuss) / zeilen - 4 * s)
            noetig = pad * 2 + kopf + zeilen * (zh + 4 * s) + fuss
        kb = min(w - 40, 820 * s)
        kh = min(h - 24, noetig)
        r = QRectF((w - kb) / 2, (h - kh) / 2, kb, kh)
        return r, s, zh, pad

    def karte(self) -> QRectF:
        return self._mass()[0]

    def treffer(self, pos: QPointF):
        for r, z in reversed(self._ziele):
            if r.contains(pos):
                if z[0] in ("ton", "laut", "stumm", "weg", "std_auf") and not self.ton_an():
                    return None
                return z
        return None

    # --- Lautstärke-Regler (Wunsch 21.12.) ----------------------------------------------------------------------
    def _regler_wert(self, art: str, x: float) -> int:
        r = self._regler.get(art)
        if r is None or r.width() <= 0:
            return klang.lautstaerke(art)
        return int(round(max(0.0, min(1.0, (x - r.left()) / r.width())) * 20)) * 5      # in 5er-Schritten

    def mousePressEvent(self, e) -> None:
        z = self.treffer(e.position()) if not self._zu else None
        if self._offen and z is None and self.karte().contains(e.position()):
            self._offen = None                           # Klick daneben: aufgeklappte Liste zu
            self.update()
            return
        if z is not None and z[0] == "laut" and e.button() == Qt.MouseButton.LeftButton:
            self._zieht = z[1]
            self._laut[z[1]] = self._regler_wert(z[1], e.position().x())
            self.update()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:
        if self._zieht:
            self._laut[self._zieht] = self._regler_wert(self._zieht, e.position().x())
            self.update()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        if self._zieht:
            art, self._zieht = self._zieht, None
            klang.lautstaerke_setzen(art, self._laut.pop(art, klang.lautstaerke(art)))
            klang.spielen(klang.wahl(art), art)           # gleich in der neuen Lautstärke vorspielen
            self.update()
            return
        super().mouseReleaseEvent(e)

    def klick(self, ziel) -> None:
        art = ziel[0]
        if art == "laut" or art == "nichts":
            return
        if art == "std_auf":                                 # Auswahlfeld auf-/zuklappen
            self._offen = None if self._offen == ziel[1] else ziel[1]
            return
        if not (art == "ton" and ziel[3]):                   # jeder andere Klick (außer ▶ anhören) klappt zu
            self._offen = None
        if art == "zu":
            self.schliessen()
        elif art == "ton_an":
            self.ton_umschalten()
        elif art == "smileys":
            self.smileys_umschalten()
        elif art == "stumm":
            klang.stumm_setzen(ziel[1], not klang.stumm(ziel[1]))
            if not klang.stumm(ziel[1]):
                klang.spielen(klang.wahl(ziel[1]), ziel[1])
        elif art == "weg":
            klang.eigen_loeschen(ziel[1])
        elif art == "ton":
            _a, wer, schl, nur_hoeren = ziel
            if schl == klang.EIGEN:                       # „＋ Eigenen Ton hinzufügen“
                neu = self.eigene_datei(wer)              # Datei-Dialog (Windows) – danach neu zeichnen
                self.setFocus()
                if neu:
                    self._ziel_scroll[wer] = 1e9          # zum neuen Ton ganz nach unten gleiten
                    self._scroll_uhr.start(16)
                    klang.wahl_setzen(wer, neu)
                    klang.stumm_setzen(wer, False)
                    klang.spielen(neu, wer)
            elif nur_hoeren:
                klang.spielen(schl, wer)
            else:
                klang.wahl_setzen(wer, schl)
                klang.stumm_setzen(wer, False)
                klang.spielen(schl, wer)
            if self.nach_aenderung:
                self.nach_aenderung()

    # --- Zeichnen --------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        a = self._a
        p.fillRect(self.rect(), QColor(6, 8, 12, int(self.ABDUNKELN * a)))
        r, s, zh, pad = self._mass()
        p.setOpacity(a)
        p.translate(0, 10 * s * (1 - a))                   # gleitet beim Einblenden leicht hoch
        self._ziele = []
        _glas(p, r, 16 * s, 1.8)
        x0, y = r.left() + pad, r.top() + pad
        innen = r.width() - 2 * pad
        hv = self._hover

        # Kopf: Abzeichen, Titel, Untertitel, ✕
        d = 34 * s
        k = QRectF(x0, y, d, d)
        kg = QLinearGradient(k.topLeft(), k.bottomRight())
        kg.setColorAt(0, TUERKIS)
        kg.setColorAt(1, BLAU)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(kg))
        p.drawEllipse(k)
        self._glocke(p, k, s)
        p.setFont(schrift(13 * s, 800))
        p.setPen(QColor("#F4F7FA"))
        tx = x0 + d + 12 * s
        p.drawText(QRectF(tx, y - 2 * s, innen, 22 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   ue("Chat-Töne & Bilder"))
        p.setFont(schrift(9 * s))
        p.setPen(QColor("#8C97A6"))
        p.drawText(QRectF(tx, y + 18 * s, innen, 18 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   ue("Was du über GTA hörst und siehst, wenn im Crew-Kanal etwas passiert"))
        zk = QRectF(r.right() - pad - 28 * s, y + 3 * s, 28 * s, 28 * s)
        p.setBrush(QColor(255, 255, 255, 34 if hv == ("zu",) else 14))
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawEllipse(zk)
        p.setPen(QPen(QColor("#DCE3EA"), 1.8 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        m, q = zk.center(), 5 * s
        p.drawLine(QPointF(m.x() - q, m.y() - q), QPointF(m.x() + q, m.y() + q))
        p.drawLine(QPointF(m.x() + q, m.y() - q), QPointF(m.x() - q, m.y() + q))
        self._ziele.append((zk.adjusted(-4, -4, 4, 4), ("zu",)))
        y += 50 * s

        # Schalter-Karten
        gap = 12 * s
        sb = (innen - gap) / 2
        an = self.ton_an()
        for i, (ziel, titel, unter, wert) in enumerate((
                (("ton_an",), ue("Töne über GTA"), ue("Leiser Ton bei neuen Nachrichten, markanter bei @dich"), an),
                (("smileys",), ue("Server-Smileys & Bilder"), ue("Eigene Smileys und gepostete Bilder im Chat zeigen"),
                 self.smileys_an()))):
            sr = QRectF(x0 + i * (sb + gap), y, sb, 52 * s)
            self._schalter_karte(p, sr, s, titel, unter, wert, hv == ziel)
            self._ziele.append((sr, ziel))
        y += 64 * s
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.drawLine(QPointF(x0, y + 6 * s), QPointF(x0 + innen, y + 6 * s))
        y += 18 * s

        # Spalten
        p.save()
        if not an:
            p.setOpacity(a * 0.38)
        sw = (innen - 2 * gap) / 3
        for i, (art, titel, bsp, farbe) in enumerate(ARTEN):
            cx = x0 + i * (sw + gap)
            self._spalte(p, QRectF(cx, y, sw, 0), s, zh, art, ue(titel), ue(bsp), farbe, an)
        p.restore()
        y = r.bottom() - pad - 16 * s
        p.setFont(schrift(8.5 * s))
        p.setPen(QColor("#6B7480"))
        p.drawText(QRectF(x0, y, innen, 18 * s), int(Qt.AlignmentFlag.AlignCenter),
                   ue("Klick wählt den Ton und spielt ihn vor  ·  ▶ nur anhören  ·  🗑 löscht eigene Töne")
                   if an else ue("Töne sind aus – oben einschalten, dann kannst du sie auswählen"))
        p.end()

    def _regler_malen(self, p, r, s, art, farbe, an) -> None:
        """Lautsprecher links, Schiene mit Füllung in der Spaltenfarbe, Knopf, Prozent rechts."""
        wert = self._laut.get(art, klang.lautstaerke(art))
        hv = an and (self._hover == ("laut", art) or self._zieht == art)
        # Lautsprecher (gezeichnet)
        c = QPointF(r.left() + 8 * s, r.center().y())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 170 if hv else 120))
        lp = QPainterPath()
        lp.moveTo(c.x() - 6 * s, c.y() - 3 * s)
        lp.lineTo(c.x() - 3 * s, c.y() - 3 * s)
        lp.lineTo(c.x() + 1.5 * s, c.y() - 7 * s)
        lp.lineTo(c.x() + 1.5 * s, c.y() + 7 * s)
        lp.lineTo(c.x() - 3 * s, c.y() + 3 * s)
        lp.lineTo(c.x() - 6 * s, c.y() + 3 * s)
        lp.closeSubpath()
        p.drawPath(lp)
        if wert > 0:
            p.setPen(QPen(QColor(255, 255, 255, 150 if hv else 100), 1.4 * s, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(c.x() - 2 * s, c.y() - 5 * s, 10 * s, 10 * s), -50 * 16, 100 * 16)
        # Schiene
        pw = 38 * s
        sch = QRectF(r.left() + 24 * s, r.center().y() - 3 * s, r.width() - 24 * s - pw - 8 * s, 6 * s)
        self._regler[art] = sch
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(sch, 3 * s, 3 * s)
        voll = QRectF(sch.left(), sch.top(), sch.width() * wert / 100, sch.height())
        if voll.width() > 0:
            g = QLinearGradient(voll.topLeft(), voll.topRight())
            g.setColorAt(0, _mit(farbe, 120))
            g.setColorAt(1, _mit(farbe, 235))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(voll, 3 * s, 3 * s)
        kd = (16 if hv else 14) * s
        kx = sch.left() + sch.width() * wert / 100
        p.setBrush(QColor(0, 0, 0, 80))
        p.drawEllipse(QRectF(kx - kd / 2, sch.center().y() - kd / 2 + 1.5 * s, kd, kd))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(kx - kd / 2, sch.center().y() - kd / 2, kd, kd))
        p.setFont(schrift(8.5 * s, 700))
        p.setPen(QColor("#E3E8EE") if hv else QColor("#8C96A3"))
        p.drawText(QRectF(r.right() - pw, r.top(), pw, r.height()),
                   int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{wert} %")
        self._ziele.append((QRectF(sch.left() - 10 * s, r.top() - 4 * s, sch.width() + 20 * s, r.height() + 8 * s),
                            ("laut", art)))

    def _glocke(self, p: QPainter, k: QRectF, s: float) -> None:
        """Kleine Glocke (gezeichnet, nicht als Emoji – sieht überall gleich aus)."""
        c = k.center()
        w, h = k.width() * 0.42, k.height() * 0.40
        path = QPainterPath()
        top = c.y() - h * 0.62
        path.moveTo(c.x() - w / 2, c.y() + h * 0.38)
        path.cubicTo(c.x() - w * 0.40, c.y() + h * 0.10, c.x() - w * 0.48, top, c.x(), top)
        path.cubicTo(c.x() + w * 0.48, top, c.x() + w * 0.40, c.y() + h * 0.10, c.x() + w / 2, c.y() + h * 0.38)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(path)
        p.drawRoundedRect(QRectF(c.x() - w * 0.62, c.y() + h * 0.32, w * 1.24, h * 0.16), 2, 2)
        p.drawEllipse(QRectF(c.x() - h * 0.13, c.y() + h * 0.50, h * 0.26, h * 0.26))

    def _schalter_karte(self, p, r, s, titel, unter, wert, hover) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 40 if hover else 22), 1))
        p.setBrush(QColor(255, 255, 255, 16 if hover else 8))
        p.drawRoundedRect(r, 11 * s, 11 * s)
        sw, sh = 40 * s, 22 * s
        sr = QRectF(r.right() - 14 * s - sw, r.center().y() - sh / 2, sw, sh)
        if wert:
            g = QLinearGradient(sr.topLeft(), sr.topRight())
            g.setColorAt(0, TUERKIS)
            g.setColorAt(1, BLAU)
            p.setBrush(QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
        else:
            p.setBrush(QColor(255, 255, 255, 26))
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawRoundedRect(sr, sh / 2, sh / 2)
        kd = sh - 6 * s
        kx = sr.right() - 3 * s - kd if wert else sr.left() + 3 * s
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF") if wert else QColor("#B7BEC8"))
        p.drawEllipse(QRectF(kx, sr.top() + 3 * s, kd, kd))
        tl = r.left() + 14 * s
        tb = sr.left() - tl - 10 * s
        p.setFont(schrift(10 * s, 700))
        p.setPen(QColor("#EEF2F6") if wert else QColor("#AAB2BD"))
        p.drawText(QRectF(tl, r.top() + 8 * s, tb, 18 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   titel)
        f = schrift(8.5 * s)
        p.setFont(f)
        p.setPen(QColor("#7D8794"))
        p.drawText(QRectF(tl, r.top() + 27 * s, tb, 16 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(f).elidedText(unter, Qt.TextElideMode.ElideRight, tb))

    def _stumm_malen(self, p, r, s, art, farbe, an) -> None:
        """Kleiner Schalter „Ton an“ oben rechts in der Spalte – aus = kein Ton für diese Art."""
        aus = klang.stumm(art)
        hv = an and self._hover == ("stumm", art)
        sw, sh = 30 * s, 16 * s
        sr = QRectF(r.right() - sw, r.top() + 1 * s, sw, sh)
        if not aus:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_mit(farbe, 235 if hv else 205))
        else:
            p.setPen(QPen(QColor(255, 255, 255, 70 if hv else 45), 1))
            p.setBrush(QColor(255, 255, 255, 20))
        p.drawRoundedRect(sr, sh / 2, sh / 2)
        kd = sh - 5 * s
        kx = sr.right() - 2.5 * s - kd if not aus else sr.left() + 2.5 * s
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#06100C") if not aus else QColor("#9AA4AE"))
        p.drawEllipse(QRectF(kx, sr.top() + 2.5 * s, kd, kd))
        f = schrift(7.5 * s, 700)
        p.setFont(f)
        p.setPen(QColor("#6F7884") if aus else _mit(farbe, 220))
        tw = QFontMetricsF(f).horizontalAdvance(ue("STUMM") if aus else ue("TON AN")) + 4 * s
        p.drawText(QRectF(sr.left() - tw - 4 * s, sr.top(), tw, sh), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                   ue("STUMM") if aus else ue("TON AN"))
        self._ziele.append((QRectF(sr.left() - tw - 6 * s, sr.top() - 4 * s, sw + tw + 10 * s, sh + 8 * s), ("stumm", art)))

    def _spalte(self, p, r, s, zh, art, titel, bsp, farbe, an) -> None:
        x, y, w = r.left(), r.top(), r.width()
        self._stumm_malen(p, QRectF(x, y, w, 18 * s), s, art, farbe, an)
        aus = klang.stumm(art)
        p.save()
        if aus:
            p.setOpacity(p.opacity() * 0.45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe)
        p.drawEllipse(QRectF(x + 2 * s, y + 5 * s, 8 * s, 8 * s))
        p.setFont(schrift(8.5 * s, 800))
        p.setPen(_mit(farbe, 235))
        p.drawText(QRectF(x + 16 * s, y, w - 16 * s - 80 * s, 18 * s),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), titel)
        f = schrift(8 * s)
        p.setFont(f)
        p.setPen(QColor("#6F7884"))
        p.drawText(QRectF(x + 16 * s, y + 17 * s, w - 16 * s, 16 * s),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(f).elidedText(bsp, Qt.TextElideMode.ElideRight, w - 16 * s))
        y += 44 * s
        self._regler_malen(p, QRectF(x, y, w, 22 * s), s, art, farbe, an)
        y += 34 * s
        jetzt = klang.wahl(art)
        alle = QRectF(x, 0, w, 1e6)
        # 1.1.31 (Wunsch 21.12.): die drei Standard-Töne nicht mehr in jeder Spalte untereinander, sondern EIN
        # Auswahlfeld – ▾ klappt die Liste auf. Darunter nur die eigenen Töne DIESER Spalte.
        self._kopfzeile(p, x, y, w, s, farbe, ue("STANDARD"))
        y += 20 * s
        std = klang.standard_wahl(art)
        feld = QRectF(x, y, w, zh)
        self._ton_zeile(p, feld, s, zh, art, std, ue(klang.TOENE[std][0]), farbe, an, aus, jetzt, alle, auswahl=True)
        y += zh + 12 * s
        eigene = klang.eigene_toene(art)
        self._kopfzeile(p, x, y, w, s, farbe, ue("EIGENE") + (f"  ·  {len(eigene)}" if eigene else ""))
        y += 20 * s
        sicht = QRectF(x, y, w, EIGEN_SICHTBAR * (zh + 4 * s) - 4 * s)
        inhalt = len(eigene) * (zh + 4 * s) - 4 * s
        hoechst = max(0.0, inhalt - sicht.height())
        self._ziel_scroll[art] = max(0.0, min(hoechst, self._ziel_scroll.get(art, 0.0)))
        sc = self._scroll[art] = max(0.0, min(hoechst, self._scroll.get(art, 0.0)))
        self._flaechen[art] = (sicht, zh + 4 * s)
        if not eigene:                                       # leer: dezente Einladung statt leerer Fläche
            p.setPen(QPen(_mit(farbe, 40), 1, Qt.PenStyle.DashLine))
            p.setBrush(QColor(255, 255, 255, 3))
            p.drawRoundedRect(sicht.adjusted(0.5, 0.5, -0.5, -0.5), 10 * s, 10 * s)
            p.setFont(schrift(8.5 * s))
            p.setPen(QColor("#6F8580"))
            p.drawText(sicht, int(Qt.AlignmentFlag.AlignCenter),
                       ue("Noch keine eigenen Töne") + "\n" + ue("WAV oder MP3 hierher ziehen"))
        else:
            p.save()
            p.setClipRect(sicht.adjusted(-1, -1, 1, 1))
            yy = sicht.top() - sc
            rw = w - 8 * s if hoechst > 0 else w            # Platz für die Bildlaufleiste
            for schl, name in eigene:
                zr = QRectF(x, yy, rw, zh)
                if zr.bottom() >= sicht.top() and zr.top() <= sicht.bottom():
                    self._ton_zeile(p, zr, s, zh, art, schl, name, farbe, an, aus, jetzt, sicht)
                yy += zh + 4 * s
            p.restore()
            if hoechst > 0:                                  # schmale Bildlaufleiste rechts
                lh = max(18 * s, sicht.height() * sicht.height() / inhalt)
                ly = sicht.top() + (sicht.height() - lh) * (sc / hoechst)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 10))
                p.drawRoundedRect(QRectF(x + w - 2.5 * s, sicht.top(), 2.5 * s, sicht.height()), 1.2 * s, 1.2 * s)
                p.setBrush(_mit(farbe, 150))
                p.drawRoundedRect(QRectF(x + w - 2.5 * s, ly, 2.5 * s, lh), 1.2 * s, 1.2 * s)
        y = sicht.bottom() + 8 * s
        self._ton_zeile(p, QRectF(x, y, w, zh), s, zh, art, klang.EIGEN, ue("＋  Eigenen Ton hinzufügen …"),
                        farbe, an, aus, jetzt, alle)
        self._spalten[art] = QRectF(x - 6 * s, r.top(), w + 12 * s, y + zh + 8 * s - r.top())   # ganze Spalte
        ablage = QRectF(x - 3 * s, sicht.top() - 3 * s, w + 6 * s, y + zh - sicht.top() + 6 * s)
        if self._drop == art:                                # 1.1.32: Dateien werden über diese Spalte gezogen
            p.setPen(QPen(_mit(farbe, 230), 1.6 * s, Qt.PenStyle.DashLine))
            p.setBrush(QColor(4, 10, 12, 250) if NACHT else QColor(10, 13, 20, 250))
            p.drawRoundedRect(ablage, 12 * s, 12 * s)
            p.setBrush(_mit(farbe, 28))
            p.drawRoundedRect(ablage, 12 * s, 12 * s)
            p.setFont(schrift(9.5 * s, 700))
            p.setPen(_mit(farbe, 255))
            p.drawText(ablage, int(Qt.AlignmentFlag.AlignCenter), "＋\n" + ue("Hier loslassen"))
        if self._offen == art and an:                        # aufgeklappte Liste der Standard-Töne – liegt obenauf
            self._liste_malen(p, feld, s, zh, art, farbe, jetzt)
        p.restore()

    def _kopfzeile(self, p, x, y, w, s, farbe, text) -> None:
        """Kleiner Abschnittstitel („STANDARD“, „EIGENE · 3“) mit feiner Linie bis zum Rand."""
        f = schrift(7.5 * s, 800)
        p.setFont(f)
        p.setPen(_mit(farbe, 170))
        p.drawText(QRectF(x + 2 * s, y, w, 14 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        lx = x + 2 * s + QFontMetricsF(f).horizontalAdvance(text) + 8 * s
        p.setPen(QPen(_mit(farbe, 45), 1))
        p.drawLine(QPointF(lx, y + 7 * s), QPointF(x + w, y + 7 * s))

    def _liste_malen(self, p, feld, s, zh, art, farbe, jetzt) -> None:
        """Aufgeklappte Auswahl unter dem Feld: alle Standard-Töne, der Standard der Spalte zuerst."""
        eintraege = sorted(((schl, ue(name)) for schl, (name, _e) in klang.TOENE.items()),
                           key=lambda e: e[0] != klang.STANDARD[art])
        pad = 5 * s
        r = QRectF(feld.left(), feld.bottom() + 4 * s, feld.width(), len(eintraege) * (zh + 3 * s) - 3 * s + 2 * pad)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(7, 34, 33, 252) if NACHT else QColor(30, 36, 48, 252))
        g.setColorAt(1, QColor(2, 12, 13, 252) if NACHT else QColor(16, 19, 27, 252))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 120))                     # leiser Schatten
        p.drawRoundedRect(r.adjusted(0, 3 * s, 0, 4 * s), 10 * s, 10 * s)
        p.setBrush(QBrush(g))
        p.setPen(QPen(_mit(farbe, 150), 1.2))
        p.drawRoundedRect(r, 10 * s, 10 * s)
        self._ziele.append((r, ("nichts",)))                 # Klicks in der Liste fallen nicht durch
        y = r.top() + pad
        for schl, name in eintraege:
            zr = QRectF(r.left() + pad, y, r.width() - 2 * pad, zh)
            self._ton_zeile(p, zr, s, zh, art, schl, name, farbe, True, False, jetzt, r, liste=True)
            y += zh + 3 * s

    def _ziel(self, sicht, r, ziel) -> None:
        """Klickfläche nur, soweit sie im sichtbaren (gescrollten) Bereich liegt."""
        r2 = r.intersected(sicht)
        if r2.height() > 4:
            self._ziele.append((r2, ziel))

    def wheelEvent(self, e) -> None:
        if self._offen:                                  # beim Scrollen die aufgeklappte Liste schließen
            self._offen = None
            self.update()
        pos = e.position()
        for art, (sicht, schritt) in self._flaechen.items():
            if sicht.contains(pos):
                z = self._ziel_scroll.get(art, 0.0) - e.angleDelta().y() / 120 * schritt
                self._ziel_scroll[art] = max(0.0, z)
                self._scroll_uhr.start(16)
                return
        super().wheelEvent(e)

    def _scroll_tick(self) -> None:
        fertig = True
        for art, ziel in self._ziel_scroll.items():
            ist = self._scroll.get(art, 0.0)
            if abs(ziel - ist) > 0.5:
                self._scroll[art] = ist + (ziel - ist) * 0.28        # weich nachgleiten
                fertig = False
            else:
                self._scroll[art] = ziel
        if fertig:
            self._scroll_uhr.stop()
        self.update()

    def _ton_zeile(self, p, zr, s, zh, art, schl, name, farbe, an, aus, jetzt, sicht, auswahl: bool = False,
                   liste: bool = False) -> None:
        """auswahl: das Standard-Auswahlfeld (mit ▾). liste: Zeile in der aufgeklappten Auswahl."""
        x, w = zr.left(), zr.width()
        hv = self._hover
        gew = schl == jetzt and not aus
        plus = schl == klang.EIGEN
        hover = an and hv is not None and hv[0] in ("ton", "weg") and hv[1] in (art, schl) and \
            (hv[2] == schl if hv[0] == "ton" else hv[2] == art)
        rund = min(9 * s, zh / 2)
        if gew:
            g = QLinearGradient(zr.topLeft(), zr.topRight())
            g.setColorAt(0, _mit(farbe, 70))
            g.setColorAt(1, _mit(farbe, 22))
            p.setBrush(QBrush(g))
            p.setPen(QPen(_mit(farbe, 210), 1.3))
        elif plus:
            p.setBrush(QColor(255, 255, 255, 14 if hover else 4))
            p.setPen(QPen(_mit(farbe, 120 if hover else 70), 1, Qt.PenStyle.DashLine))
        elif hover:
            p.setBrush(QColor(255, 255, 255, 16))
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        else:
            p.setBrush(QColor(255, 255, 255, 5))
            p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(zr.adjusted(0.5, 0.5, -0.5, -0.5), rund, rund)
        # Auswahl-Punkt links
        d = min(14 * s, zh - 8)
        kr = QRectF(x + 9 * s, zr.center().y() - d / 2, d, d)
        if plus:
            pass
        elif gew:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(farbe)
            p.drawEllipse(kr)
            p.setPen(QPen(QColor("#0B0E13"), 1.7 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            c = kr.center()
            p.drawPolyline([QPointF(c.x() - d * 0.24, c.y() + d * 0.02), QPointF(c.x() - d * 0.06, c.y() + d * 0.20),
                            QPointF(c.x() + d * 0.26, c.y() - d * 0.18)])
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 70 if hover else 45), 1.3))
            p.drawEllipse(kr.adjusted(1, 1, -1, -1))
        # ▶ anhören rechts, bei eigenen Tönen davor 🗑 zum Löschen
        pr = wr = None
        if schl.startswith(klang.EIGEN_VOR):
            pd = min(20 * s, zh - 6)
            wr = QRectF(zr.right() - 6 * s - 2 * pd - 4 * s, zr.center().y() - pd / 2, pd, pd)
            wh = an and hv == ("weg", schl, art)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(248, 113, 113, 70) if wh else QColor(255, 255, 255, 16 if (hover or gew) else 7))
            p.drawEllipse(wr)
            self._eimer(p, wr, QColor("#FCA5A5") if wh else QColor(255, 255, 255, 150 if (hover or gew) else 80))
        auf = None
        if auswahl:                                          # ▾ klappt die Standard-Töne auf
            pd = min(20 * s, zh - 6)
            auf = QRectF(zr.right() - 6 * s - 2 * pd - 4 * s, zr.center().y() - pd / 2, pd, pd)
            offen = self._offen == art
            ah = an and (hv == ("std_auf", art) or offen)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_mit(farbe, 90) if ah else QColor(255, 255, 255, 22 if (hover or gew) else 10))
            p.drawEllipse(auf)
            c, q = auf.center(), pd * 0.2
            st = QPen(QColor("#FFFFFF") if ah else QColor(255, 255, 255, 170 if (hover or gew) else 110), 1.6 * s,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(st)
            r_ = -1 if offen else 1
            p.drawPolyline([QPointF(c.x() - q * 1.2, c.y() - q * 0.6 * r_), QPointF(c.x(), c.y() + q * 0.6 * r_),
                            QPointF(c.x() + q * 1.2, c.y() - q * 0.6 * r_)])
        if not plus:
            pd = min(20 * s, zh - 6)
            pr = QRectF(zr.right() - 6 * s - pd, zr.center().y() - pd / 2, pd, pd)
            ph = an and hv == ("ton", art, schl, True)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_mit(farbe, 90) if ph else QColor(255, 255, 255, 22 if (hover or gew) else 10))
            p.drawEllipse(pr)
            c, q = pr.center(), pd * 0.22
            tri = QPainterPath()
            tri.moveTo(c.x() - q * 0.7, c.y() - q)
            tri.lineTo(c.x() + q, c.y())
            tri.lineTo(c.x() - q * 0.7, c.y() + q)
            tri.closeSubpath()
            p.setBrush(QColor("#FFFFFF") if ph else QColor(255, 255, 255, 170 if (hover or gew) else 90))
            p.drawPath(tri)
        tl = (x + 12 * s) if plus else kr.right() + 9 * s
        tb = ((wr or auf or pr).left() if (wr or auf or pr) else zr.right()) - tl - 6 * s
        f = schrift(9 * s, 700 if gew else 400)
        fm = QFontMetricsF(f)
        p.setFont(f)
        p.setPen(_mit(farbe, 230) if plus else QColor("#FFFFFF") if gew else QColor("#D5DCE3") if hover
                 else QColor("#AEB6C0"))
        text = fm.elidedText(name, Qt.TextElideMode.ElideRight, tb)
        p.drawText(QRectF(tl, zr.top(), tb, zh), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        if schl == klang.STANDARD[art] and not auswahl:   # kleines „Standard“ dahinter, wenn Platz ist
            fs = schrift(7 * s, 700)
            ws = QFontMetricsF(fs).horizontalAdvance(ue("STANDARD")) + 10 * s
            xs = tl + fm.horizontalAdvance(text) + 8 * s
            if xs + ws <= tl + tb:
                cr = QRectF(xs, zr.center().y() - 7 * s, ws, 14 * s)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 18))
                p.drawRoundedRect(cr, 7 * s, 7 * s)
                p.setFont(fs)
                p.setPen(QColor("#8C96A3"))
                p.drawText(cr, int(Qt.AlignmentFlag.AlignCenter), ue("STANDARD"))
        self._ziel(sicht, zr, ("ton", art, schl, False))
        if auf is not None:
            self._ziel(sicht, auf.adjusted(-3, -3, 3, 3), ("std_auf", art))
        if pr is not None:
            self._ziel(sicht, pr.adjusted(-3, -3, 3, 3), ("ton", art, schl, True))
        if wr is not None:
            self._ziel(sicht, wr.adjusted(-3, -3, 3, 3), ("weg", schl, art))

    def _eimer(self, p, r, farbe) -> None:
        """Kleiner Papierkorb (gezeichnet)."""
        c, q = r.center(), r.width() * 0.2
        p.setPen(QPen(farbe, max(1.1, r.width() * 0.07), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(c.x() - q * 1.25, c.y() - q * 0.85), QPointF(c.x() + q * 1.25, c.y() - q * 0.85))
        p.drawLine(QPointF(c.x() - q * 0.4, c.y() - q * 1.2), QPointF(c.x() + q * 0.4, c.y() - q * 1.2))
        korb = QPainterPath()
        korb.moveTo(c.x() - q * 0.95, c.y() - q * 0.6)
        korb.lineTo(c.x() - q * 0.7, c.y() + q * 1.2)
        korb.lineTo(c.x() + q * 0.7, c.y() + q * 1.2)
        korb.lineTo(c.x() + q * 0.95, c.y() - q * 0.6)
        p.drawPath(korb)


class ListenAuswahl(_Blatt):
    """Schlanke Liste unter einem Feld (ersetzt das Dropdown-Menü). eintraege: [(text, wert, aktiv)]."""
    ABDUNKELN = 0
    EIN, AUS = 200, 140

    def neu_malen(self):
        # 1.1.3: nur die Liste neu malen, nicht das ganze Hub-Fenster darunter – das machte das Aufklappen ruckelig
        return self.karte().adjusted(-8, -14, 8, 14).toAlignedRect()

    def mouseMoveEvent(self, e) -> None:
        h = self.treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h is not None else Qt.CursorShape.ArrowCursor)
            self.update(self.neu_malen())

    def __init__(self, eltern: QWidget, anker: QWidget, eintraege, gewaehlt, leer_text: str = ""):
        super().__init__(eltern)
        self.anker, self.eintraege, self.gewaehlt, self.leer_text = anker, list(eintraege), gewaehlt, leer_text
        self.zu_seit = 0.0

    def zu(self) -> None:
        self.zu_seit = zeit.jetzt()
        self.deleteLater()

    def _zeile(self) -> float:
        return max(30.0, self.anker.height() - 2)

    def karte(self) -> QRectF:
        tl = self.anker.mapTo(self.parentWidget(), self.anker.rect().bottomLeft())
        n = max(1, len(self.eintraege))
        h = n * self._zeile() + 12
        r = QRectF(tl.x(), tl.y() + 4, self.anker.width(), h)
        if r.bottom() > self.height() - 10:                # unten kein Platz: über dem Feld öffnen
            ob = self.anker.mapTo(self.parentWidget(), self.anker.rect().topLeft())
            r.moveBottom(ob.y() - 4)
        return r

    def treffer(self, pos: QPointF):
        r = self.karte()
        if not self.eintraege or not r.contains(pos):
            return None
        i = int((pos.y() - r.top() - 6) // self._zeile())
        return i if 0 <= i < len(self.eintraege) else None

    def klick(self, ziel) -> None:
        self.schliessen()
        self.gewaehlt(self.eintraege[ziel][1])

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(min(1.0, self._a * 1.4))
        r = self.karte()
        oben = r.top() < self.anker.mapTo(self.parentWidget(), self.anker.rect().topLeft()).y()
        sicht = QRectF(r.left() - 4, r.top() - 4, r.width() + 8, (r.height() + 8) * (0.35 + 0.65 * self._a))
        if oben:                                             # über dem Feld: wächst nach oben
            sicht.moveBottom(r.bottom() + 4)
        p.setClipRect(sicht)
        p.translate(0, (4 if oben else -4) * (1 - self._a))
        _glas(p, r, 10, 1.4)
        zh = self._zeile()
        f = schrift(9.5, 600)
        fm = QFontMetricsF(f)
        p.setFont(f)
        if not self.eintraege:
            p.setPen(QColor("#7D8794"))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.leer_text)
        for i, (text, _w, aktiv) in enumerate(self.eintraege):
            zr = QRectF(r.left() + 6, r.top() + 6 + i * zh, r.width() - 12, zh)
            if aktiv or self._hover == i:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_mit(TUERKIS, 40) if aktiv else QColor(255, 255, 255, 18))
                p.drawRoundedRect(zr, 7, 7)
            if aktiv:
                p.setBrush(TUERKIS)
                p.drawEllipse(QRectF(zr.left() + 10, zr.center().y() - 3.5, 7, 7))
            p.setPen(QColor("#FFFFFF") if aktiv else QColor("#C5CCD5") if self._hover == i else QColor("#A6AEB9"))
            tb = zr.width() - 38
            p.drawText(QRectF(zr.left() + 26, zr.top(), tb, zh), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       fm.elidedText(text, Qt.TextElideMode.ElideRight, tb))
        p.end()


class QuellenBlatt(_Blatt):
    """1.1.3: Woher der Chat kommt – eigene Karte statt direktem Umschalten. eintraege: [(wert, symbol, titel, unter)]."""

    def __init__(self, eltern: QWidget, eintraege, gewaehlt: str, waehlen, fuss: str = ""):
        super().__init__(eltern)
        self.eintraege, self.gewaehlt, self.waehlen, self.fuss = list(eintraege), gewaehlt, waehlen, fuss
        self._ziele = []

    def zu(self) -> None:
        self.deleteLater()

    def _mass(self):
        w, h = self.width(), self.height()
        s = 1.0 if h < 760 else min(1.35, h / 760)
        zh, pad = 54 * s, 22 * s
        kh = pad * 2 + 50 * s + len(self.eintraege) * (zh + 6 * s) + (46 * s if self.fuss else 10 * s)
        kb = min(w - 40, 560 * s)
        r = QRectF((w - kb) / 2, max(12.0, (h - kh) / 2), kb, min(h - 24, kh))
        return r, s, zh, pad

    def karte(self) -> QRectF:
        return self._mass()[0]

    def treffer(self, pos: QPointF):
        for r, z in reversed(self._ziele):
            if r.contains(pos):
                return z
        return None

    def klick(self, ziel) -> None:
        if ziel[0] == "zu":
            self.schliessen()
            return
        self.gewaehlt = ziel[1]
        self.update()
        self.schliessen()
        self.waehlen(ziel[1])

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        a = self._a
        p.fillRect(self.rect(), QColor(6, 8, 12, int(self.ABDUNKELN * a)))
        r, s, zh, pad = self._mass()
        p.setOpacity(a)
        p.translate(0, 10 * s * (1 - a))
        self._ziele = []
        _glas(p, r, 16 * s, 1.8)
        x0, y = r.left() + pad, r.top() + pad
        innen = r.width() - 2 * pad
        hv = self._hover
        # Kopf
        d = 34 * s
        k = QRectF(x0, y, d, d)
        kg = QLinearGradient(k.topLeft(), k.bottomRight())
        kg.setColorAt(0, TUERKIS)
        kg.setColorAt(1, BLAU)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(kg))
        p.drawEllipse(k)
        p.setFont(schrift(13 * s))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(k, int(Qt.AlignmentFlag.AlignCenter), "📡")
        tx = x0 + d + 12 * s
        p.setFont(schrift(13 * s, 800))
        p.setPen(QColor("#F4F7FA"))
        p.drawText(QRectF(tx, y - 2 * s, innen, 22 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   ue("Woher kommt der Chat?"))
        p.setFont(schrift(9 * s))
        p.setPen(QColor("#8C97A6"))
        p.drawText(QRectF(tx, y + 18 * s, innen - 40 * s, 18 * s),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   ue("Der Hub liest deinen Crew-Kanal unsichtbar mit"))
        zk = QRectF(r.right() - pad - 28 * s, y + 3 * s, 28 * s, 28 * s)
        p.setBrush(QColor(255, 255, 255, 34 if hv == ("zu",) else 14))
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawEllipse(zk)
        p.setPen(QPen(QColor("#DCE3EA"), 1.8 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        m, q = zk.center(), 5 * s
        p.drawLine(QPointF(m.x() - q, m.y() - q), QPointF(m.x() + q, m.y() + q))
        p.drawLine(QPointF(m.x() + q, m.y() - q), QPointF(m.x() - q, m.y() + q))
        self._ziele.append((zk.adjusted(-4, -4, 4, 4), ("zu",)))
        y += 50 * s
        # Zeilen
        for wert, sym, titel, unter in self.eintraege:
            zr = QRectF(x0, y, innen, zh)
            gew, hover = wert == self.gewaehlt, hv == ("wahl", wert)
            p.setPen(QPen(_mit(TUERKIS, 200), 1.4) if gew else QPen(QColor(255, 255, 255, 26 if hover else 14), 1))
            p.setBrush(_mit(TUERKIS, 34) if gew else QColor(255, 255, 255, 20 if hover else 9))
            p.drawRoundedRect(zr, 11 * s, 11 * s)
            ik = QRectF(zr.left() + 12 * s, zr.center().y() - 15 * s, 30 * s, 30 * s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 22 if gew or hover else 12))
            p.drawRoundedRect(ik, 9 * s, 9 * s)
            p.setFont(schrift(12 * s))
            p.setPen(QColor("#FFFFFF"))
            p.drawText(ik, int(Qt.AlignmentFlag.AlignCenter), sym)
            lx = ik.right() + 12 * s
            lb = zr.right() - lx - 44 * s
            f1 = schrift(10 * s, 700)
            p.setFont(f1)
            p.setPen(QColor("#FFFFFF") if gew else QColor("#D5DBE3") if hover else QColor("#BCC4CE"))
            p.drawText(QRectF(lx, zr.top() + 8 * s, lb, 20 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       QFontMetricsF(f1).elidedText(titel, Qt.TextElideMode.ElideRight, lb))
            f2 = schrift(8.5 * s)
            p.setFont(f2)
            p.setPen(QColor("#8C97A6"))
            p.drawText(QRectF(lx, zr.top() + 27 * s, lb, 18 * s), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       QFontMetricsF(f2).elidedText(unter, Qt.TextElideMode.ElideRight, lb))
            ck = QRectF(zr.right() - 32 * s, zr.center().y() - 10 * s, 20 * s, 20 * s)
            if gew:
                cg = QLinearGradient(ck.topLeft(), ck.bottomRight())
                cg.setColorAt(0, TUERKIS)
                cg.setColorAt(1, BLAU)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(cg))
                p.drawEllipse(ck)
                pf = QPainterPath()
                c = ck.center()
                pf.moveTo(c.x() - 4.5 * s, c.y())
                pf.lineTo(c.x() - 1.2 * s, c.y() + 3.4 * s)
                pf.lineTo(c.x() + 4.8 * s, c.y() - 3.6 * s)
                st = QPen(QColor("#FFFFFF"), 2 * s)
                st.setCapStyle(Qt.PenCapStyle.RoundCap)
                st.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(st)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(pf)
            else:
                p.setPen(QPen(QColor(255, 255, 255, 70 if hover else 40), 1.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(ck)
            self._ziele.append((zr, ("wahl", wert)))
            y += zh + 6 * s
        if self.fuss:
            p.setFont(schrift(8.5 * s))
            p.setPen(QColor("#7D8794"))
            p.drawText(QRectF(x0, y + 4 * s, innen, 36 * s),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), self.fuss)
        p.end()


class _DropFilter(QAbstractNativeEventFilter):
    """1.1.38: WM_DROPFILES (Ziehen in den Admin-Hub) abfangen und an die Töne-Karte geben."""

    def __init__(self):
        super().__init__()
        self.ziele = {}

    def nativeEventFilter(self, art, nachricht):
        import ctypes
        from ctypes import wintypes
        try:
            if art != b"windows_generic_MSG" and art != "windows_generic_MSG":
                return False, 0
            msg = wintypes.MSG.from_address(int(nachricht))
            if msg.message != 0x0233:
                return False, 0
            ziel = self.ziele.get(int(msg.hWnd or 0))
            hdrop = ctypes.c_void_p(msg.wParam)
            s32 = ctypes.windll.shell32
            s32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
            s32.DragQueryPoint.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.POINT)]
            dateien = []
            for i in range(s32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)):
                n = s32.DragQueryFileW(hdrop, i, None, 0)
                puffer = ctypes.create_unicode_buffer(n + 1)
                s32.DragQueryFileW(hdrop, i, puffer, n + 1)
                dateien.append(puffer.value)
            pt = wintypes.POINT()
            s32.DragQueryPoint(hdrop, ctypes.byref(pt))
            s32.DragFinish(hdrop)
            if ziel is not None:
                ziel.dateien_abgelegt(dateien, pt.x, pt.y)
            return True, 0
        except Exception:
            return False, 0
