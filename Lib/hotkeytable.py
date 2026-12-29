"""Die Tafel im Hotkeys-Tab: alle Tasten des Hubs in drei Spalten, jede mit einem Klick änderbar (29.12.).
Klick auf die Tastenkappe -> Taste drücken, fertig. ↺ holt die alte zurück, › öffnet die Schritte eines Makros.
Liegt auf einer Taste noch etwas anderes, steht es klein darunter bzw. in der Zeile ganz unten: nur zur Info."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen

from .cards import BLAU, TUERKIS, _Tafel, kappe_malen, qf, zeile_malen
from .language import ue
from .steplist import taste_aus
from .ui import A, F, schrift

LV = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
UMBRUCH = int(Qt.TextFlag.TextWordWrap)
UNTEN = 30                                                 # Infozeile


class TastenTafel(_Tafel):
    """gruppen = [(key, titel, farbe, [zeile])], zeile = {"id", "taste", "text", "kurz", "info", "doppelt", "zurueck", "makro"}"""
    umgeschaltet = Signal(bool)
    gewaehlt = Signal(str, int, list)                      # (Kennung, vk, Zusatztasten), vk 0 = Taste entfernen
    zurueck = Signal(str)
    schritte = Signal(str)
    wartet = Signal(bool)
    nimmt = ""                                             # Kennung, die gerade auf eine Taste wartet (event() kommt schon im Aufbau)

    def __init__(self, eltern, x, y, w, h, titel, unter, symbol, gruppen, schalter=("", ""), schalter_gruppe="", kompakt=False):
        super().__init__(eltern, x, y, w, h, titel, unter, symbol, kompakt)
        self.gruppen = list(gruppen)
        self.schalter_titel, self.schalter_unter = schalter
        self.schalter_gruppe = schalter_gruppe
        self.wert, self.meldung = True, ("", "")
        self._uhr = QTimer(self)
        self._uhr.setSingleShot(True)
        self._uhr.timeout.connect(lambda: self.melden("", "", 0))
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def setzen(self, wert: bool) -> None:
        if bool(wert) != self.wert:
            self.wert = bool(wert)
            self.update()

    def melden(self, text: str, art: str = "ok", ms: int = 7000) -> None:
        self.meldung = text, art
        self._uhr.stop()
        if ms:
            self._uhr.start(ms)
        self.update()

    # --- Taste aufnehmen ------------------------------------------------------------------------------------------------
    def aufnehmen(self, id_: str) -> None:
        war, self.nimmt = self.nimmt, id_
        if id_:
            self.meldung = "", ""
            self.setFocus()
        if bool(war) != bool(id_):
            self.wartet.emit(bool(id_))
        self.update()

    def klick(self, ziel) -> None:
        if ziel == "schalter":
            self.wert = not self.wert
            self.update()
            self.umgeschaltet.emit(self.wert)
            return
        was, id_ = ziel
        nochmal = was == "taste" and id_ == self.nimmt
        self.aufnehmen("")
        if was == "taste" and not nochmal:
            self.aufnehmen(id_)
        elif was == "zurueck":
            self.zurueck.emit(id_)
        elif was == "schritte":
            self.schritte.emit(id_)

    def mousePressEvent(self, e) -> None:
        if self.nimmt and self._treffer(e.position()) is None:
            self.aufnehmen("")
        super().mousePressEvent(e)

    def event(self, e) -> bool:                            # auch Tab und Kürzel gehören jetzt hierher
        if self.nimmt and e.type() == QEvent.Type.ShortcutOverride:
            e.accept()
            return True
        if self.nimmt and e.type() == QEvent.Type.KeyPress:
            t, id_ = taste_aus(e), self.nimmt
            if t:
                self.aufnehmen("")
                if t[0] == 0x08 and not t[1]:              # Rücktaste: keine Taste mehr
                    self.gewaehlt.emit(id_, 0, [])
                elif t[0] != 0x1B:
                    self.gewaehlt.emit(id_, *t)
            return True
        return super().event(e)

    def focusOutEvent(self, e) -> None:
        self.aufnehmen("")
        super().focusOutEvent(e)

    # --- Maße -----------------------------------------------------------------------------------------------------------
    engpass, luft = 0.0, 6.0                               # viele eigene Makros: Zeilen rücken zusammen

    def zeile_hoehe(self) -> float:
        return self.engpass or (38.0 if self.kompakt else 44.0)

    def gruppen_setzen(self, gruppen: list) -> None:
        self.gruppen = gruppen
        self.update()

    def einpassen(self, hoechst: int) -> None:
        """So hoch wie nötig, höchstens hoechst"""
        self.engpass, self.luft = 0.0, 6.0
        zu_viel = self.natuerliche_hoehe() - hoechst
        if zu_viel > 0:
            n = max(len(g[3]) for g in self.gruppen)
            platz = self.zeile_hoehe() + 6 - (zu_viel + 1) / n     # je Zeile samt Abstand
            self.luft = 2.0 if platz < 30 else 4.0
            self.engpass = max(14.0, platz - self.luft)
        self.resize(self.width(), min(hoechst, self.natuerliche_hoehe()))
        self.update()

    def natuerliche_hoehe(self) -> int:
        n = max((len(g[3]) for g in self.gruppen), default=0)
        return int(self.PAD + 50 + (66 if self.schalter_titel else 0) + 18 + 36 + n * (self.zeile_hoehe() + self.luft)
                   + UNTEN + self.PAD - 6 + 2)

    # --- Malen ----------------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        y, x0 = self._kopf(p), self.PAD + 1.0
        innen = self.width() - 2 * x0
        self._ziele = []
        if self.schalter_titel:                            # Schalter-Karte quer über die ganze Breite
            self._schalter(p, QRectF(x0, y, innen, 52))
            y += 64
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.drawLine(QPointF(x0, y + 6), QPointF(x0 + innen, y + 6))
            y += 18
        n, gap = max(1, len(self.gruppen)), 14.0
        sw = (innen - (n - 1) * gap) / n
        hoch = max(len(g[3]) for g in self.gruppen) * (self.zeile_hoehe() + self.luft) if self.gruppen else 0
        for i, (key, titel, farbe, liste) in enumerate(self.gruppen):
            cx, normal = x0 + i * (sw + gap), 38.0 if self.kompakt else 44.0
            passt = len(liste) * (normal + 6) <= hoch + 1  # nur die volle Spalte rückt zusammen
            zh, luft = (normal, 6.0) if passt else (self.zeile_hoehe(), self.luft)
            c = qf(farbe)
            p.save()
            if key == self.schalter_gruppe and not self.wert:
                p.setOpacity(0.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(QRectF(cx + 2, y + 5, 8, 8))
            p.setFont(schrift(8.5, 800))
            p.setPen(qf(c, 235))
            p.drawText(QRectF(cx + 16, y, sw - 16, 18), LV, titel)
            for nr, z in enumerate(liste):
                self._zeile(p, QRectF(cx, y + 36 + nr * (zh + luft), sw, zh), z)
            p.restore()
        self._infozeile(p, QRectF(x0, self.height() - self.PAD + 6 - UNTEN, innen, UNTEN - 4))
        p.end()

    def _schalter(self, p, sr: QRectF) -> None:
        hv = self._hover == "schalter"
        p.setPen(QPen(QColor(255, 255, 255, 40 if hv else 22), 1))
        p.setBrush(QColor(255, 255, 255, 16 if hv else 8))
        p.drawRoundedRect(sr, 11, 11)
        sw, sh = 40.0, 22.0
        kr = QRectF(sr.right() - 14 - sw, sr.center().y() - sh / 2, sw, sh)
        if self.wert:
            g = QLinearGradient(kr.topLeft(), kr.topRight())
            g.setColorAt(0, TUERKIS)
            g.setColorAt(1, BLAU)
            p.setBrush(QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
        else:
            p.setBrush(QColor(255, 255, 255, 26))
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawRoundedRect(kr, sh / 2, sh / 2)
        kd = sh - 6
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF") if self.wert else QColor("#B7BEC8"))
        p.drawEllipse(QRectF(kr.right() - 3 - kd if self.wert else kr.left() + 3, kr.top() + 3, kd, kd))
        tl, tb = sr.left() + 14, kr.left() - sr.left() - 24
        p.setFont(schrift(10, 700))
        p.setPen(QColor("#EEF2F6") if self.wert else QColor("#AAB2BD"))
        p.drawText(QRectF(tl, sr.top() + 8, tb, 18), LV, self.schalter_titel)
        f = schrift(8.5)
        p.setFont(f)
        p.setPen(QColor("#7D8794"))
        p.drawText(QRectF(tl, sr.top() + 27, tb, 16), LV, QFontMetricsF(f).elidedText(self.schalter_unter, Qt.TextElideMode.ElideRight, tb))
        self._ziele.append((sr, "schalter"))

    def _zeile(self, p, r: QRectF, z: dict) -> None:
        id_, h = z["id"], r.height()
        zone = self._hover[0] if isinstance(self._hover, tuple) and self._hover[1] == id_ else ""
        zeile_malen(p, r, 9, bool(zone))
        eng = min(6.0, max(1.5, h * 0.15))
        kw = min(118.0, max(66.0, r.width() * 0.30))
        kappe, gr = QRectF(r.left() + 7, r.top() + eng, kw, h - 2 * eng - 2), min(9.5, max(7.0, h * 0.34))
        nimmt = id_ == self.nimmt
        kappe_malen(p, kappe, "…" if nimmt else z["taste"] or "–", gr, aktiv=bool(z["taste"]) or nimmt, kante=160 if zone == "taste" else 70)
        if nimmt or zone == "taste":
            p.setBrush(QColor(*A.RGB, 60 if nimmt else 22))
            p.setPen(QPen(QColor(*A.RGB, 255 if nimmt else 170), 1.6 if nimmt else 1))
            p.drawRoundedRect(kappe.adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
        if z["info"] and not nimmt:                        # Punkt an der Kappe: hier liegt noch etwas
            p.setPen(QPen(QColor(10, 14, 18), 1.5))
            p.setBrush(qf(F.GELB) if z["doppelt"] else QColor(140, 151, 166))
            p.drawEllipse(QPointF(kappe.right() - 2, kappe.top() + 2), 3.6, 3.6)
        rechts = r.right() - 6
        for was, zeichen in (("schritte", "›"), ("zurueck", "↺")):
            if z["makro"] if was == "schritte" else z["zurueck"]:
                k = QRectF(rechts - 18, r.top(), 18, h)
                p.setFont(schrift(12 if was == "schritte" else 10, 700))
                p.setPen(QColor(*A.RGB) if zone == was else QColor("#8C97A6"))
                p.drawText(k, int(Qt.AlignmentFlag.AlignCenter), zeichen)
                self._ziele.append((k, (was, id_)))
                rechts -= 19
        tx = kappe.right() + 11
        tr, zwei = QRectF(tx, r.top() + 1, rechts - 2 - tx, h - 2), bool(z["info"]) and not self.kompakt and h >= 38
        f = schrift(9.5 if h > 22 else 8, 600)
        if QFontMetricsF(f).horizontalAdvance(z["text"]) > tr.width():
            f = schrift(8, 600)                            # passt nicht: kleiner und bis zu zwei Zeilen
        p.setFont(f)
        p.setPen(QColor("#D5DBE2"))
        if zwei:
            p.drawText(QRectF(tr.left(), tr.top() + 4, tr.width(), h / 2 - 4), LV, QFontMetricsF(f).elidedText(z["text"], Qt.TextElideMode.ElideRight, tr.width()))
            f = schrift(8)
            p.setFont(f)
            p.setPen(qf(F.GELB) if z["doppelt"] else QColor("#7D8794"))
            p.drawText(QRectF(tr.left(), r.top() + h / 2, tr.width(), h / 2 - 5), LV,
                       QFontMetricsF(f).elidedText(z["kurz"], Qt.TextElideMode.ElideRight, tr.width()))
        else:
            if h < 30:                                     # nur eine Zeile Platz
                p.drawText(tr, LV, QFontMetricsF(f).elidedText(z["text"], Qt.TextElideMode.ElideRight, tr.width()))
            else:
                p.drawText(tr, LV | UMBRUCH, z["text"])
        self._ziele.append((QRectF(r.left(), r.top(), rechts - r.left(), h), ("taste", id_)))   # die ganze Zeile ist der Knopf

    def _infozeile(self, p, r: QRectF) -> None:
        z = {q["id"]: q for g in self.gruppen for q in g[3]}
        id_ = self._hover[1] if isinstance(self._hover, tuple) else ""
        farbe = "#8C97A6"
        if self.nimmt in z:
            t, farbe = ue("Neue Taste für „{1}“ drücken, auch mit Strg, Alt oder Shift. Esc bricht ab, Rücktaste entfernt sie", z[self.nimmt]["text"]), F.WEISS
        elif self.meldung[0]:
            t, farbe = self.meldung[0], {"ok": F.GRUEN, "warn": F.GELB, "fehler": F.ROT}[self.meldung[1]]
        elif id_ in z and self._hover[0] == "zurueck":
            t = ue("Zurück auf {1}", z[id_]["zurueck"])
        elif id_ in z and self._hover[0] == "schritte":
            t = ue("Schritte und Zeiten von „{1}“ öffnen", z[id_]["text"])
        elif id_ in z and z[id_]["info"]:
            t, farbe = f"{z[id_]['taste']}:  {z[id_]['info']}", F.GELB if z[id_]["doppelt"] else "#AAB4C0"
        else:
            t = ue("Klick auf eine Zeile und drück die neue Taste. Ein Punkt heißt: Auf der Taste liegt noch etwas anderes")
        f = schrift(8.5 if self.kompakt else 9.5, 600 if farbe != "#8C97A6" else 400)
        if QFontMetricsF(f).horizontalAdvance(t) > r.width():
            f = schrift(8, 500)
        p.setFont(f)
        p.setPen(qf(farbe))
        p.drawText(r, LV | UMBRUCH, t)
