"""Die Tafel im Hotkeys-Tab: oben, was der Hub kann, unten die Tastatur mit allem, was belegt ist (29.12.).
Zeile anklicken, dann im Bild die neue Taste anklicken oder sie drücken. Es geht auch andersherum: Eine farbige Taste im Bild
anklicken nimmt sie auf. Farben statt Texte: Jede Gruppe hat ihre Farbe, GTAs eigene Tasten sind grau, der Rest ist frei."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen, QPolygonF

from . import custommacros
from .cards import BLAU, TUERKIS, _Tafel, kappe_malen, qf, zeile_malen
from .gtakeyboard import BREIT, HOCH, TASTEN_BREIT, Tastatur
from .language import ue
from .steplist import taste_aus
from .ui import A, schrift

LV = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
MITTE = int(Qt.AlignmentFlag.AlignCenter)
GTA_FARBE = QColor(148, 163, 184)
_MOD = {"KEY_LCONTROL": "ctrl", "KEY_RCONTROL": "ctrl", "KEY_LMENU": "alt", "KEY_LSHIFT": "shift", "KEY_RSHIFT": "shift"}


def _vk_tafel() -> dict:
    """{GTA-Name der Taste: vk} für alles, was sich im Bild anklicken lässt"""
    aus = {}
    for vk in range(1, 0xFF):
        t = custommacros.gta_taste(vk) if vk not in custommacros.NUR_MODS else ""
        if t:
            aus.setdefault(t, vk)
    return aus


class Belegung(Tastatur):
    """Tastatur-Bild mit den Farben der Gruppen. stand = {taste: (farben, gta, ecken, zustand)}, zustand = "" | "wahl" | "fest" """
    taste_da = Signal(int, list)                           # (vk, Zusatztasten) angeklickt oder gedrückt; vk 0 = entfernen

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.vk, self.mods, self.zeige = _vk_tafel(), set(), ""

    def _bunt(self, p, r: QRectF, rund: float, st: tuple, hv: bool) -> QColor:
        farben, gta, ecken, zustand = st
        hv = hv or bool(self.zeige) and self.zeige in farben + ecken
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        text = QColor("#8F9AA7")
        if zustand == "wahl":
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor("#" + A.H1))
            g.setColorAt(1, QColor("#" + A.H2))
            p.setBrush(QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
            text = QColor("#06120E")
        elif zustand == "fest":                            # geht für diese Funktion nicht: dunkel, die Farbe nur als Hauch
            p.setBrush(qf(farben[0], 38) if farben else QColor(0, 0, 0, 100))
            p.setPen(QPen(QColor(255, 255, 255, 14), 1))
            text = QColor("#4A525D")
        elif farben:
            g = QLinearGradient(r.topLeft(), r.topRight())
            for i, f in enumerate(farben):                 # zwei Funktionen auf einer Taste: halb und halb
                g.setColorAt(min(1.0, i / len(farben) + (0.001 if i else 0)), qf(f, 200 if hv else 130))
                g.setColorAt((i + 1) / len(farben), qf(f, 200 if hv else 130))
            p.setBrush(QBrush(g))
            p.setPen(QPen(qf(farben[0], 255), 1.3))
            text = QColor("#FFFFFF")
        elif gta:
            p.setBrush(qf(GTA_FARBE, 95 if hv else 62))
            p.setPen(QPen(qf(GTA_FARBE, 170 if hv else 105), 1))
            text = QColor("#E2E8F0")
        else:
            p.setBrush(QColor(255, 255, 255, 30 if hv else 7))
            if hv:
                p.setPen(QPen(QColor(*A.RGB, 220), 1.2))
                text = QColor("#F2F5F8")
        p.drawRoundedRect(r, rund, rund)
        if farben and gta and not zustand:           # auch in GTA belegt: grauer Streifen unten
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qf(GTA_FARBE, 235))
            p.drawRoundedRect(QRectF(r.left() + 4, r.bottom() - 4.5, r.width() - 8, 2.4), 1.2, 1.2)
        if ecken:                                          # nur zusammen mit Strg, Alt oder Shift
            e = min(r.width(), r.height()) * 0.42
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qf(ecken[0]))
            p.drawPolygon(QPolygonF([QPointF(r.right() - e, r.top() + 1), QPointF(r.right() - 1, r.top() + 1),
                                     QPointF(r.right() - 1, r.top() + e)]))
        return text

    def _legende(self, p, gr: float) -> None:
        """Die Gruppen stehen mit ihren Farben schon oben, hier fehlen nur GTA und frei."""
        f = schrift(gr, 600)
        x, h, d = self.legende_ab + 4, self.tote[0][1].height(), gr + 3
        for farbe, text in ((qf(GTA_FARBE, 110), "GTA"), (QColor(255, 255, 255, 10), ue("frei"))):
            p.setPen(QPen(QColor(255, 255, 255, 90), 1))
            p.setBrush(farbe)
            p.drawRoundedRect(QRectF(x, self.reihe + h / 2 - d / 2, d, d), 3, 3)
            b = QFontMetricsF(f).horizontalAdvance(text) + 2
            p.setFont(f)
            p.setPen(QColor("#9AA4B1"))
            p.drawText(QRectF(x + d + 6, self.reihe, b, h), int(Qt.AlignmentFlag.AlignVCenter), text)
            x += d + b + 6 + gr * 1.8

    def geht(self, t: str) -> bool:
        return t in _MOD or t in self.vk and self.stand.get(t, ((), False, (), ""))[3] != "fest"

    def aufnehmen(self, an: bool) -> None:
        self.mods = set()
        super().aufnehmen(an)

    def mousePressEvent(self, e) -> None:
        t = self._unter(e.position())
        if not t or e.button() != Qt.MouseButton.LeftButton:
            return
        if not self.nimmt_auf:
            self.geklickt.emit(t)
        elif t in _MOD:                                    # Strg, Alt, Shift: rasten ein, dann die eigentliche Taste
            self.mods ^= {_MOD[t]}
            self.geklickt.emit("")
        elif self.geht(t):
            self.taste_da.emit(self.vk[t], [m for m in custommacros.MODS if m in self.mods])

    def event(self, e) -> bool:
        if self.nimmt_auf and e.type() == QEvent.Type.KeyPress:
            t = taste_aus(e)
            if t and t[0] == 0x1B:
                self.aufnehmen(False)
            elif t and t[0] == 0x08 and not t[1]:
                self.taste_da.emit(0, [])
            elif t:
                self.taste_da.emit(*t)
            return True
        return super().event(e)


class TastenTafel(_Tafel):
    """gruppen = [(key, titel, farbe, [zeile])], zeile = {"id", "vk", "mods", "taste", "text", "zurueck", "makro"}"""
    umgeschaltet = Signal(bool)
    gewaehlt = Signal(str, int, list)                      # (Kennung, vk, Zusatztasten), vk 0 = Taste entfernen
    zurueck = Signal(str)
    schritte = Signal(str)
    neues = Signal()
    wartet = Signal(bool)
    nimmt = ""                                             # Kennung, die gerade auf eine Taste wartet

    def __init__(self, eltern, x, y, w, h, kompakt: bool, pruefen):
        """pruefen(vk, mods, Kennung) -> True, wenn die Taste dafür geht"""
        super().__init__(eltern, x, y, w, h, "", "", "", kompakt)
        self.PAD = 12 if kompakt else 22
        self.gruppen, self.pruefen, self.wert, self.voll, self.gta = [], pruefen, True, False, set()
        breit = TASTEN_BREIT if kompakt else BREIT
        gross = 42 if h < 850 else 52                      # Pixel je Taste
        kb = min(w - 2 * self.PAD, int(breit * gross))
        kh = int(min(kb / breit, 27 if kompakt else gross) * HOCH)
        self.bild = Belegung(self, (w - kb) // 2, h - self.PAD - kh + 2, kb, kh, maus_daneben=not kompakt)
        self.bild.geklickt.connect(self._bild_klick)
        self.bild.taste_da.connect(self._taste)
        self.bild.gezeigt.connect(self._bild_hover)
        self.bild.aufnahme.connect(self._aufnahme)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # die Tastatur im Bild behält die Tasten

    def setzen(self, wert: bool, gruppen: list, gta: set, voll: bool) -> None:
        """gta = Tasten, die GTA selbst benutzt; voll = kein Platz für weitere eigene Makros"""
        if (bool(wert), gruppen, gta, voll) != (self.wert, self.gruppen, self.gta, self.voll):
            self.wert, self.gruppen, self.gta, self.voll = bool(wert), gruppen, gta, voll
            self._faerben()

    def _zeilen(self):
        return [(g, z) for g in self.gruppen for z in g[3]]

    def _faerben(self) -> None:
        voll, ecken = {}, {}
        ich = next((z for _, z in self._zeilen() if z["id"] == self.nimmt), None)
        for g, z in self._zeilen():
            t = custommacros.gta_taste(z["vk"]) if z["vk"] and (self.wert or g[0] != "makros") else ""
            if t:
                (ecken if z["mods"] else voll).setdefault(t, []).append(g[2])
        stand, mods = {}, self.bild.mods or (set(ich["mods"]) if ich else set())
        for t, _ in self.bild.felder + self.bild.tote:
            vk = self.bild.vk.get(t, 0)
            zustand = ""
            if ich and (vk and vk == ich["vk"] and not self.bild.mods or t in _MOD and _MOD[t] in mods):
                zustand = "wahl"
            elif ich and t not in _MOD and not (vk and self.pruefen(vk, tuple(self.bild.mods), ich["id"])):
                zustand = "fest"
            stand[t] = tuple(voll.get(t, ())), t in self.gta, tuple(ecken.get(t, ())), zustand
        self.bild.setzen(stand)
        self.update()

    # --- wählen ---------------------------------------------------------------------------------------------------------
    def aufnehmen(self, id_: str) -> None:
        self.nimmt = id_
        self.bild.aufnehmen(bool(id_))
        self._faerben()

    def _aufnahme(self, an: bool) -> None:                 # Esc oder Klick woanders hin
        if not an:
            self.nimmt = ""
            self._faerben()
        self.wartet.emit(an)

    def _taste(self, vk: int, mods: list) -> None:
        id_ = self.nimmt
        if id_ and (not vk or self.pruefen(vk, tuple(mods), id_)):       # geht sie nicht, wartet er einfach weiter
            self.aufnehmen("")
            self.gewaehlt.emit(id_, vk, mods)

    def _auf(self, t: str) -> list:
        return [z for _, z in self._zeilen() if t and z["vk"] and custommacros.gta_taste(z["vk"]) == t]

    def _bild_klick(self, t: str) -> None:
        if self.nimmt:
            self._faerben()                                # Strg, Alt oder Shift eingerastet
        elif self._auf(t):
            self.aufnehmen(self._auf(t)[0]["id"])

    def _bild_hover(self, t: str) -> None:
        auf = self._auf(t)
        self._hover = ("bild", auf[0]["id"]) if auf else None
        self.bild.setToolTip("\n".join(z["text"] for z in auf))
        self.update()

    def klick(self, ziel) -> None:
        was, id_ = ziel
        war = self.nimmt
        self.aufnehmen("")
        if was == "schalter":
            self.umgeschaltet.emit(not self.wert)
        elif was == "neu":
            self.neues.emit()
        elif was == "taste" and id_ != war:
            self.aufnehmen(id_)
        elif was == "zurueck":
            self.zurueck.emit(id_)
        elif was == "weg":
            self.gewaehlt.emit(id_, 0, [])
        elif was == "schritte":
            self.schritte.emit(id_)

    # --- malen ----------------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        y, x0 = self._kopf(p), self.PAD + 1.0
        innen, self._ziele = self.width() - 2 * x0, []
        n, gap, kopf = max(1, len(self.gruppen)), 8.0 if self.kompakt else 14.0, 24.0 if self.kompakt else 30.0
        sw, platz = (innen - (n - 1) * gap) / n, self.bild.y() - y - kopf - (6 if self.kompakt else 16)
        normal = 28.0 if self.kompakt else 40.0
        for i, (key, titel, farbe, liste) in enumerate(self.gruppen):
            cx, reihen = x0 + i * (sw + gap), len(liste) + (key == "makros" and not self.voll)
            schritt = min(normal + 6, platz / max(1, reihen))      # viele eigene Makros: nur diese Spalte rückt zusammen
            zh = schritt - (6 if schritt > 30 else 3 if schritt > 20 else 1.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qf(farbe))
            p.drawRoundedRect(QRectF(cx + 2, y + 3, 11, 11), 3, 3)
            p.setFont(schrift(8.5, 800))
            p.setPen(qf(farbe, 235))
            p.drawText(QRectF(cx + 20, y, sw - 60, 18), LV, titel)
            if key == "makros":
                self._schalter(p, QRectF(cx + sw - 34, y - 1, 34, 19))
                if not self.wert:
                    p.setOpacity(0.45)
            for nr, z in enumerate(liste):
                self._zeile(p, QRectF(cx, y + kopf + nr * schritt, sw, zh), z, farbe)
            p.setOpacity(1)
            if key == "makros" and not self.voll:
                self._neu(p, QRectF(cx, y + kopf + len(liste) * schritt, sw, zh), farbe)
        p.end()

    def _schalter(self, p, kr: QRectF) -> None:
        if self.wert:
            g = QLinearGradient(kr.topLeft(), kr.topRight())
            g.setColorAt(0, TUERKIS)
            g.setColorAt(1, BLAU)
            p.setBrush(QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
        else:
            p.setBrush(QColor(255, 255, 255, 26))
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawRoundedRect(kr, kr.height() / 2, kr.height() / 2)
        d = kr.height() - 6
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF") if self.wert else QColor("#B7BEC8"))
        p.drawEllipse(QRectF(kr.right() - 3 - d if self.wert else kr.left() + 3, kr.top() + 3, d, d))
        self._ziele.append((kr.adjusted(-6, -4, 2, 4), ("schalter", "")))

    def _gestrichelt(self, p, r: QRectF, farbe, hell: bool) -> None:
        p.setBrush(qf(farbe, 34 if hell else 12))
        p.setPen(QPen(qf(farbe, 230 if hell else 130), 1.2, Qt.PenStyle.DashLine))
        p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 7, 7)

    def _neu(self, p, r: QRectF, farbe) -> None:
        hell = self._hover == ("neu", "")
        self._gestrichelt(p, r, farbe, hell)
        p.setFont(schrift(min(9.5, max(7.0, r.height() * 0.42)), 700))
        p.setPen(qf(farbe, 255 if hell else 210))
        p.drawText(r, MITTE, ue("＋ Neues Makro"))
        self._ziele.append((r, ("neu", "")))

    def _zeile(self, p, r: QRectF, z: dict, farbe) -> None:
        id_, h = z["id"], r.height()
        zone = self._hover[0] if isinstance(self._hover, tuple) and self._hover[1] == id_ else ""
        nimmt = id_ == self.nimmt
        zeile_malen(p, r, 9, bool(zone), farbe if nimmt else None)
        eng, gr = min(5.0, max(1.2, h * 0.13)), min(9.5, max(7.0, h * 0.34))
        kappe = QRectF(r.left() + 6, r.top() + eng, min(118.0, max(64.0, r.width() * 0.30)), h - 2 * eng - 1)
        if z["taste"]:
            kappe_malen(p, kappe, z["taste"], gr, kante=190 if nimmt or zone == "taste" else 80)
        else:                                              # noch keine Taste: hier fehlt eine
            self._gestrichelt(p, kappe, farbe, nimmt or bool(zone))
            p.setFont(schrift(gr, 700))
            p.setPen(qf(farbe))
            p.drawText(kappe, MITTE, ue("Taste wählen") if kappe.width() > 90 else "＋")
        rechts = r.right() - 6
        for was, zeichen, da in (("schritte", "›", z["makro"]), ("zurueck", "↺", z["zurueck"]), ("weg", "✕", nimmt and z["taste"])):
            if da:
                k = QRectF(rechts - 18, r.top(), 18, h)
                p.setFont(schrift(12 if was == "schritte" else 9.5, 700))
                p.setPen(QColor(*A.RGB) if zone == was else QColor("#8C97A6"))
                p.drawText(k, MITTE, zeichen)
                self._ziele.append((k, (was, id_)))
                rechts -= 19
        tr = QRectF(kappe.right() + 10, r.top(), rechts - 2 - kappe.right() - 10, h)
        f = schrift(9.5 if h > 30 else 8.5 if h > 20 else 7.5, 600)
        if QFontMetricsF(f).horizontalAdvance(z["text"]) > tr.width():
            f = schrift(min(8.0, f.pointSizeF() if f.pointSizeF() > 0 else 8.0), 600)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF") if nimmt else QColor("#D5DBE2"))
        p.drawText(tr, LV, QFontMetricsF(f).elidedText(z["text"], Qt.TextElideMode.ElideRight, tr.width()))
        self._ziele.append((QRectF(r.left(), r.top(), rechts - r.left(), h), ("taste", id_)))   # die ganze Zeile ist der Knopf

    def mouseMoveEvent(self, e) -> None:
        super().mouseMoveEvent(e)
        self.setToolTip({"zurueck": ue("Alte Taste zurückholen"), "weg": ue("Taste entfernen"), "schritte": ue("Schritte öffnen"),
                         "schalter": ue("Makros an oder aus")}.get(self._hover[0] if self._hover else "", ""))
