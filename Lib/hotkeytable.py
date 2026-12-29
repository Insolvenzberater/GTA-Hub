"""Tasten im Hotkeys-Tab wählen (29.12.): das Tastatur-Bild mit allem, was belegt ist, und die Tafel „Hub-Tasten“ darüber.
Zeile anklicken, dann im Bild die neue Taste anklicken oder sie drücken. Es geht auch andersherum: Eine farbige Taste im Bild
anklicken nimmt sie auf. Farben statt Texte: Grün ist frei, GTAs eigene Tasten sind grau, jede Gruppe des Hubs hat ihre Farbe."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen, QPolygonF

from . import custommacros
from .cards import _Tafel, kappe_malen, qf, zeile_malen
from .gtakeyboard import BREIT, HOCH, TASTEN_BREIT, Tastatur
from .language import ue
from .steplist import taste_aus
from .ui import A, schrift

LV = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
MITTE = int(Qt.AlignmentFlag.AlignCenter)
GTA_FARBE = "94A3B8"
FREI = "4ADE80"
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
    """Tastatur-Bild: grün = frei, grau = GTA, sonst die Farbe der Gruppe. Nach waehlen(Kennung) legt der nächste Klick oder Tastendruck
    diese Funktion auf die Taste -> umgelegt. stand = {taste: (farben, gta, ecken, zustand)}, zustand = "" | "wahl" | "fest" """
    umgelegt = Signal(str, int, list)                      # (Kennung, vk, Zusatztasten); vk 0 = keine Taste mehr
    wartet = Signal(bool)
    nimmt = ""                                             # Kennung, die gerade auf eine Taste wartet
    zeigt = ""                                             # Kennung, deren Taste hervorgehoben ist

    def __init__(self, eltern, x, y, w, h, maus: bool, pruefen):
        """Sucht sich im Platz w x h die passende Größe. pruefen(vk, mods, Kennung) -> True, wenn die Taste dafür geht"""
        self.unter = 26 if maus else 20                    # darunter: was die Farben heißen
        breit = BREIT if maus else TASTEN_BREIT
        je_ = min(w / breit, (h - self.unter) / HOCH, 52)
        b = int(je_ * breit)
        super().__init__(eltern, x + (w - b) // 2, y, b, int(je_ * HOCH), maus_daneben=maus)
        self.resize(self.width(), self.height() + self.unter)
        self.vk, self.mods, self.zeige, self.pruefen = _vk_tafel(), set(), "", pruefen
        self.gruppen, self.wert, self.gta = [], True, set()
        self.aufnahme.connect(self._aufnahme)

    def belegen(self, gruppen: list, wert: bool, gta: set) -> None:
        """gruppen = [(key, titel, farbe, [zeile])], zeile = {"id", "vk", "mods", …}; wert = Makros an, gta = GTAs eigene Tasten"""
        if (gruppen, bool(wert), gta) != (self.gruppen, self.wert, self.gta):
            self.gruppen, self.wert, self.gta = gruppen, bool(wert), gta
            self.faerben()

    def zeigen(self, id_: str) -> None:
        if id_ != self.zeigt:
            self.zeigt = id_
            self.faerben()

    def zeilen(self) -> list:
        return [(g, z) for g in self.gruppen for z in g[3]]

    def auf(self, t: str) -> list:
        """[(Gruppe, zeile)] auf dieser Taste"""
        return [(g[0], z) for g, z in self.zeilen() if t and z["vk"] and custommacros.gta_taste(z["vk"]) == t]

    def faerben(self) -> None:
        voll, ecken = {}, {}
        ich = next((z for _, z in self.zeilen() if z["id"] == self.nimmt), None)
        hell = ich or next((z for g, z in self.zeilen() if z["id"] == self.zeigt and (self.wert or g[0] != "makros")), None)
        for g, z in self.zeilen():
            t = custommacros.gta_taste(z["vk"]) if z["vk"] and (self.wert or g[0] != "makros") else ""
            if t:
                (ecken if z["mods"] else voll).setdefault(t, []).append(g[2])
        stand, mods = {}, self.mods or (set(hell["mods"]) if hell else set())
        for t, _ in self.felder + self.tote:
            vk, farben, zustand = self.vk.get(t, 0), tuple(voll.get(t, ())), ""
            if hell and (vk and vk == hell["vk"] and not self.mods or t in _MOD and _MOD[t] in mods):
                zustand = "wahl"
            elif t not in _MOD and not (vk and self.pruefen(vk, tuple(self.mods), ich["id"] if ich else "")) and (ich or not farben):
                zustand = "fest"
            stand[t] = farben, t in self.gta or t in _MOD, tuple(ecken.get(t, ())), zustand
        self.setzen(stand)

    def waehlen(self, id_: str) -> None:
        self.nimmt = id_
        self.aufnehmen(bool(id_))
        self.faerben()

    def _aufnahme(self, an: bool) -> None:                 # auch bei Esc oder Klick woanders hin
        if not an:
            self.nimmt = ""
            self.faerben()
        self.wartet.emit(an)

    def _taste(self, vk: int, mods: list) -> None:
        id_ = self.nimmt
        if id_ and (not vk or self.pruefen(vk, tuple(mods), id_)):       # geht sie nicht, wartet er einfach weiter
            self.waehlen("")
            self.umgelegt.emit(id_, vk, mods)

    def _bunt(self, p, r: QRectF, rund: float, st: tuple, hv: bool) -> QColor:
        farben, gta, ecken, zustand = st
        hv = hv or bool(self.zeige) and self.zeige in farben + ecken
        if zustand == "wahl":
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor("#" + A.H1))
            g.setColorAt(1, QColor("#" + A.H2))
            p.setBrush(QBrush(g))
            p.setPen(QPen(QColor("#FFFFFF"), 1.6))
            text = QColor("#06120E")
        elif zustand == "fest":                            # geht für diese Funktion nicht: dunkel, die Farbe nur als Hauch
            p.setBrush(qf(farben[0], 38) if farben else QColor(0, 0, 0, 110))
            p.setPen(QPen(QColor(255, 255, 255, 12), 1))
            text = QColor("#3F4650")
        elif farben:
            g = QLinearGradient(r.topLeft(), r.topRight())
            for i, f in enumerate(farben):                 # zwei Funktionen auf einer Taste: halb und halb
                g.setColorAt(min(1.0, i / len(farben) + (0.001 if i else 0)), qf(f, 215 if hv else 150))
                g.setColorAt((i + 1) / len(farben), qf(f, 215 if hv else 150))
            p.setBrush(QBrush(g))
            p.setPen(QPen(qf(farben[0], 255), 1.3))
            text = QColor("#FFFFFF")
        elif gta:                                          # vergeben: tritt zurück
            p.setBrush(qf(GTA_FARBE, 60 if hv else 30))
            p.setPen(QPen(qf(GTA_FARBE, 110 if hv else 40), 1))
            text = QColor("#A8B2C0" if hv else "#77828F")
        else:                                              # frei: die sollen auffallen
            p.setBrush(qf(FREI, 150 if hv else 62))
            p.setPen(QPen(qf(FREI, 255 if hv else 210), 1.4))
            text = QColor("#FFFFFF")
        p.drawRoundedRect(r, rund, rund)
        if farben and gta and not zustand:                 # auch in GTA belegt: grauer Streifen unten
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
        pass                                               # steht hier immer da, siehe paintEvent

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gr = 9.5 if self.unter > 20 else 8
        f, d, y = schrift(gr, 700), gr + 4, self.height() - self.unter / 2 + 1
        namen = {"makros": ue("Makros"), "overlay": "Overlay", "hub": "Hub"}
        teile = [(FREI, ue("frei"), 150), (GTA_FARBE, "GTA", 90)] + [(g[2], namen[g[0]], 200) for g in self.gruppen]
        breit = [QFontMetricsF(f).horizontalAdvance(t) for _, t, _ in teile]
        x = (self.width() - sum(breit) - len(teile) * (d + 7) - (len(teile) - 1) * 2.2 * gr) / 2
        p.setFont(f)
        for (farbe, text, alpha), b in zip(teile, breit):
            p.setPen(QPen(qf(farbe, 255), 1))
            p.setBrush(qf(farbe, alpha))
            p.drawRoundedRect(QRectF(x, y - d / 2, d, d), 3, 3)
            p.setPen(QColor("#D5DBE2"))
            p.drawText(QRectF(x + d + 7, y - 12, b + 2, 24), LV, text)
            x += d + 7 + b + 2.2 * gr
        p.end()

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
            self.faerben()
        elif self.geht(t):
            self._taste(self.vk[t], [m for m in custommacros.MODS if m in self.mods])

    def event(self, e) -> bool:
        if self.nimmt_auf and e.type() == QEvent.Type.KeyPress:
            t = taste_aus(e)
            if t and t[0] == 0x1B:
                self.aufnehmen(False)
            elif t and t[0] == 0x08 and not t[1]:
                self._taste(0, [])
            elif t:
                self._taste(*t)
            return True
        return super().event(e)


class TastenTafel(_Tafel):
    """Reiter „Hub-Tasten“: die festen Funktionen des Hubs nebeneinander, darunter das Tastatur-Bild. zeile = {"id", "vk", "mods",
    "taste", "text", "zurueck"}"""
    gewaehlt = Signal(str, int, list)                      # (Kennung, vk, Zusatztasten), vk 0 = Taste entfernen
    zurueck = Signal(str)
    makro = Signal(str)                                    # Makro im Bild angeklickt
    wartet = Signal(bool)

    def __init__(self, eltern, x, y, w, h, kompakt: bool, pruefen):
        super().__init__(eltern, x, y, w, h, "", "", "", kompakt)
        self.PAD = 14 if kompakt else 24
        self.kopf, self.zeile = (24.0, 34.0) if kompakt else (30.0, 46.0)
        oben = int(self.PAD + self.kopf + 4 * self.zeile + (10 if kompakt else 30))
        self.bild = Belegung(self, self.PAD, oben, w - 2 * self.PAD, h - oben - self.PAD // 2, not kompakt, pruefen)
        self.bild.geklickt.connect(self._bild_klick)
        self.bild.umgelegt.connect(self.gewaehlt)
        self.bild.wartet.connect(self._wartet)
        self.bild.gezeigt.connect(self._bild_hover)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # die Tastatur im Bild behält die Tasten

    @property
    def gruppen(self) -> list:
        return [g for g in self.bild.gruppen if g[0] != "makros"]

    @property
    def nimmt(self) -> str:
        return self.bild.nimmt

    def setzen(self, wert: bool, gruppen: list, gta: set) -> None:
        self.bild.belegen(gruppen, wert, gta)
        self.update()

    def aufnehmen(self, id_: str) -> None:
        self.bild.waehlen(id_)
        self.update()

    def _wartet(self, an: bool) -> None:
        self.update()
        self.wartet.emit(an)

    def _bild_klick(self, t: str) -> None:
        for g, z in self.bild.auf(t)[:1]:
            if g == "makros":
                self.makro.emit(z["id"])
            else:
                self.aufnehmen(z["id"])

    def _bild_hover(self, t: str) -> None:
        auf = [z for _, z in self.bild.auf(t)]
        self._hover = ("bild", auf[0]["id"]) if auf else None
        self.bild.setToolTip("\n".join(z["text"] for z in auf))
        self.update()

    def klick(self, ziel) -> None:
        was, id_ = ziel
        war = self.nimmt
        self.aufnehmen("")
        if was == "taste" and id_ != war:
            self.aufnehmen(id_)
        elif was == "zurueck":
            self.zurueck.emit(id_)
        elif was == "weg":
            self.gewaehlt.emit(id_, 0, [])

    # --- malen ----------------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        x0, y, gap = float(self.PAD), float(self.PAD), 14.0 if self.kompakt else 24.0
        self._ziele = []
        sw = (self.width() - 2 * x0 - gap) / 2
        for i, (_, titel, farbe, liste) in enumerate(self.gruppen):
            cx = x0 + i * (sw + gap)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qf(farbe))
            p.drawRoundedRect(QRectF(cx + 2, y + 3, 11, 11), 3, 3)
            p.setFont(schrift(8.5, 800))
            p.setPen(qf(farbe, 235))
            p.drawText(QRectF(cx + 20, y, sw - 20, 18), LV, titel)
            for nr, z in enumerate(liste):
                self._zeile(p, QRectF(cx, y + self.kopf + nr * self.zeile, sw, self.zeile - 6), z, farbe)
        p.end()

    def _gestrichelt(self, p, r: QRectF, farbe, hell: bool) -> None:
        p.setBrush(qf(farbe, 34 if hell else 12))
        p.setPen(QPen(qf(farbe, 230 if hell else 130), 1.2, Qt.PenStyle.DashLine))
        p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 7, 7)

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
        for was, zeichen, da in (("zurueck", "↺", z["zurueck"]), ("weg", "✕", nimmt and z["taste"])):
            if da:
                k = QRectF(rechts - 18, r.top(), 18, h)
                p.setFont(schrift(9.5, 700))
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
        self.setToolTip({"zurueck": ue("Alte Taste zurückholen"), "weg": ue("Taste entfernen")}.get(self._hover[0] if self._hover else "", ""))
