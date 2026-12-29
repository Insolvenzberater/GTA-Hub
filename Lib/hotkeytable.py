"""Hotkeys-Seite (29.12.: „Makros und Hub-Tasten sollen zusammenarbeiten, sie belegen dieselbe Tastatur“): eine Liste mit allem,
was eine Taste hat, und ein Tastatur-Bild dazu. Drei Zustände statt vieler Farben: hell umrandet = frei, leuchtet = Hub, grau = GTA.
Liste und Bild zeigen aufeinander: Maus auf eine Zeile hebt ihre Taste hervor und umgekehrt, ein Klick auf die Taste wählt die Zeile."""
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen

from . import custommacros
from .gtakeyboard import BREIT, HOCH, TASTEN_BREIT, Tastatur
from .gtaoptions import LINKS, GruppenWahl
from .language import ue
from .steplist import taste_aus
from .ui import A, schrift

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
    """Nach waehlen(Kennung) legt der nächste Klick oder Tastendruck diese Funktion auf die Taste -> umgelegt.
    stand = {taste: (art, punkt, hell)}: art "wahl" | "hub" | "gta" | "frei" | "fest", punkt = belegt zusammen mit Strg, Alt oder Shift,
    hell = die Maus liegt in der Liste auf ihrer Zeile"""
    umgelegt = Signal(str, int, list)                      # (Kennung, vk, Zusatztasten); vk 0 = keine Taste mehr
    wartet = Signal(bool)
    nimmt = ""                                             # Kennung, die gerade auf eine Taste wartet
    zeigt = ""                                             # gewählte Kennung
    hell = ""                                              # Kennung unter der Maus in der Liste

    def __init__(self, eltern, x, y, w, h, maus: bool, pruefen):
        """Sucht sich im Platz w x h die passende Größe. pruefen(vk, mods, Kennung) -> True, wenn die Taste dafür geht"""
        breit = BREIT if maus else TASTEN_BREIT
        je_ = min(w / breit, h / HOCH)
        super().__init__(eltern, x + (w - int(je_ * breit)) // 2, y + (h - int(je_ * HOCH)) // 2, int(je_ * breit), int(je_ * HOCH), maus_daneben=maus)
        self.vk, self.mods, self.pruefen = _vk_tafel(), set(), pruefen
        self.zeilen, self.gta = [], set()
        self.aufnahme.connect(self._aufnahme)

    def belegen(self, zeilen: list, gta: set) -> None:
        """zeilen = [{"id", "vk", "mods", "text", "an"}] (an = Taste wirkt gerade), gta = GTAs eigene Tasten"""
        if (zeilen, gta) != (self.zeilen, self.gta):
            self.zeilen, self.gta = zeilen, gta
            self.faerben()

    def zeigen(self, id_: str) -> None:
        if id_ != self.zeigt:
            self.zeigt = id_
            self.faerben()

    def hervorheben(self, id_: str) -> None:
        if id_ != self.hell:
            self.hell = id_
            self.faerben()

    def auf(self, t: str) -> list:
        """Zeilen, die auf dieser Taste liegen"""
        return [z for z in self.zeilen if t and z["vk"] and custommacros.gta_taste(z["vk"]) == t]

    def faerben(self) -> None:
        voll, dazu, heller = set(), set(), set()
        ich = next((z for z in self.zeilen if z["id"] == self.nimmt), None)
        wahl = ich or next((z for z in self.zeilen if z["id"] == self.zeigt), None)
        for z in self.zeilen:
            t = custommacros.gta_taste(z["vk"]) if z["vk"] else ""
            if t and z["an"]:
                (dazu if z["mods"] else voll).add(t)
            if t and z["id"] == self.hell:
                heller |= {t} | {m for m, art in _MOD.items() if art in z["mods"]}
        stand, mods = {}, self.mods or (set(wahl["mods"]) if wahl else set())
        for t, _ in self.felder + self.tote:
            vk = self.vk.get(t, 0)
            if wahl and (vk and vk == wahl["vk"] and not self.mods or t in _MOD and _MOD[t] in mods):
                art = "wahl"
            elif t not in _MOD and (ich or t not in voll) and not (vk and self.pruefen(vk, tuple(self.mods), ich["id"] if ich else "")):
                art = "fest"
            else:
                art = "hub" if t in voll else "gta" if t in self.gta or t in _MOD else "frei"
            stand[t] = art, t in dazu, t in heller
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

    @staticmethod
    def farben(art: str, hv: bool) -> tuple:
        """(Fläche, Rand, Schrift) – eine Farbe für den Hub, alles andere bleibt neutral"""
        if art == "hub":
            return QColor(*A.RGB, 170 if hv else 92), QColor(*A.RGB, 255), QColor("#FFFFFF")
        if art == "frei":
            return QColor(255, 255, 255, 70 if hv else 26), QColor(255, 255, 255, 255 if hv else 190), QColor("#FFFFFF")
        if art == "gta":
            return QColor(255, 255, 255, 40 if hv else 20), QColor(255, 255, 255, 70 if hv else 0), QColor("#C3CAD3" if hv else "#7F8996")
        return QColor(0, 0, 0, 0), QColor(255, 255, 255, 14), QColor("#39404A")

    def _bunt(self, p, r: QRectF, rund: float, st: tuple, hv: bool) -> QColor:
        art, punkt, hell = st
        if art == "wahl":
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, QColor("#" + A.H1))
            g.setColorAt(1, QColor("#" + A.H2))
            flaeche, rand, text = QBrush(g), QColor("#FFFFFF"), QColor("#06120E")
        else:
            flaeche, rand, text = self.farben(art, hv or hell)
        if hell:
            rand = QColor("#FFFFFF")
        p.setBrush(flaeche)
        p.setPen(QPen(rand, 1.8 if art == "wahl" or hell else 1.2) if rand.alpha() else QPen(Qt.PenStyle.NoPen))
        p.drawRoundedRect(r, rund, rund)
        if punkt and art != "wahl":
            d = max(4.0, r.height() * 0.16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#" + A.H1))
            p.drawEllipse(QRectF(r.right() - d - 4, r.top() + 4, d, d))
        return text

    def _legende(self, p, gr: float) -> None:
        f = schrift(gr, 600)
        p.setFont(f)
        d, h, fm, teile = gr + 4, self.tote[0][1].height(), QFontMetricsF(f), (("frei", ue("frei")), ("hub", "Hub"), ("gta", "GTA"))
        breit = sum(d + 7 + fm.horizontalAdvance(t) for _, t in teile) + 2 * gr * 2.4
        x = self.legende_ab + 4 if self.legende_ab > 2 else (self.width() - breit) / 2
        for art, text in teile:
            flaeche, rand, _ = self.farben(art, False)
            p.setPen(QPen(rand if rand.alpha() else QColor(255, 255, 255, 40), 1.2))
            p.setBrush(flaeche)
            p.drawRoundedRect(QRectF(x, self.reihe + h / 2 - d / 2, d, d), 3.5, 3.5)
            p.setPen(QColor("#C3CAD3"))
            b = fm.horizontalAdvance(text) + 2
            p.drawText(QRectF(x + d + 7, self.reihe, b, h), LINKS, text)
            x += d + 7 + b + gr * 2.4

    def frei(self, t: str) -> bool:
        return self.stand.get(t, ("",))[0] == "frei"

    def geht(self, t: str) -> bool:
        return t in _MOD or t in self.vk and self.stand.get(t, ("",))[0] != "fest"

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


class TastenListe(GruppenWahl):
    """Links alles, was eine Taste hat: Makros und die festen Funktionen des Hubs, jeweils unter ihrer Überschrift.
    Eintrag = (kennung, name, taste), kennung "" = Überschrift. Passen nicht alle hin, rollt das Mausrad."""
    gezeigt = Signal(str)                                  # Maus liegt auf dieser Zeile ("" = auf keiner)
    MIN = 22.0
    oben = 0.0
    hell = ""                                              # Kennung, deren Taste im Bild unter der Maus liegt

    def _kopf(self) -> float:
        return self.zeile * 0.95

    def _zeilenhoehe(self) -> float:
        koepfe = sum(not g[0] for g in self.gruppen)
        platz = (self.height() - koepfe * self._kopf()) / max(1, len(self.gruppen) - koepfe)
        return max(self.MIN, min(float(self.zeile), platz))

    def _hoch(self) -> float:
        h = self._zeilenhoehe()
        return sum(h if g[0] else self._kopf() for g in self.gruppen)

    def feld(self, i: int) -> QRectF:
        h = self._zeilenhoehe()
        y = sum(h if g[0] else self._kopf() for g in self.gruppen[:i]) - self.oben
        return QRectF(1, y + 1, self.width() - 2, (h if self.gruppen[i][0] else self._kopf()) - 3)

    def setzen(self, gruppen: list, wahl: str) -> None:
        neu = wahl != self.wahl
        super().setzen(gruppen, wahl)
        self.rollen(0)
        i = next((n for n, g in enumerate(gruppen) if g[0] and g[0] == wahl), -1)
        if neu and i >= 0:                                 # die gewählte Zeile ist immer zu sehen
            r = self.feld(i)
            if not gruppen[i - 1][0]:                      # die erste unter einer Überschrift: die Überschrift mit
                r = r.united(self.feld(i - 1))
            self.rollen(min(0.0, r.top() - 1) or max(0.0, r.bottom() + 2 - self.height()))

    def rollen(self, d: float) -> None:
        o = max(0.0, min(self._hoch() - self.height(), self.oben + d))
        if o != self.oben:
            self.oben = o
            self.update()

    def wheelEvent(self, e) -> None:
        self.rollen(-e.angleDelta().y() / 120 * self._zeilenhoehe() * 2)
        e.accept()

    def hervorheben(self, id_: str) -> None:
        if id_ != self.hell:
            self.hell = id_
            self.update()

    def _zeile_malen(self, p, i: int, k: str, name: str, taste: list, r: QRectF) -> None:
        if k:
            super()._zeile_malen(p, i, k, name, taste, r)
            if k == self.hell and k != self.wahl:
                p.setPen(QPen(QColor(255, 255, 255, 190), 1.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
            return
        f = schrift(self.gr - 1.5, 800)
        p.setFont(f)
        p.setPen(QColor("#" + A.H1))
        p.drawText(r.adjusted(2, 0, 0, 0), LINKS, name)
        x = r.left() + QFontMetricsF(f).horizontalAdvance(name) + 12
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawLine(QPointF(x, int(r.center().y()) + 0.5), QPointF(r.right(), int(r.center().y()) + 0.5))

    def _unter(self, pos) -> int:
        i = super()._unter(pos)
        return i if i >= 0 and self.gruppen[i][0] else -1

    def mouseMoveEvent(self, e) -> None:
        war = self._hover
        super().mouseMoveEvent(e)
        if self._hover != war:
            self.gezeigt.emit(self.gruppen[self._hover][0] if self._hover >= 0 else "")

    def leaveEvent(self, e) -> None:
        super().leaveEvent(e)
        self.gezeigt.emit("")
