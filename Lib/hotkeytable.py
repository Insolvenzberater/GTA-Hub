"""Hotkeys-Seite: eine Liste mit allem, was eine Taste hat, und ein Tastatur-Bild dazu. Hell = frei, mint = Hub, grau = GTA.
Liste und Bild zeigen aufeinander: Maus auf eine Zeile hebt ihre Taste hervor und umgekehrt, ein Klick auf die Taste wählt die Zeile."""
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPen

from . import custommacros
from .gtakeyboard import BREIT, TASTEN_BREIT, Tastatur, hoch
from .gtaoptions import LINKS, GruppenWahl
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
    """Links eine Funktion wählen, hier ihre neue Taste anklicken (oder drücken). Strg, Alt und Shift rasten beim Anklicken ein und
    gelten für die nächste Taste. Liegt auf einer Taste schon etwas vom Hub, zeigt der Klick das; nimmt sie GTA, fragt er einmal nach."""
    umgelegt = Signal(str, int, list)                      # (Kennung, vk, Zusatztasten); vk 0 = keine Taste mehr
    fragt = Signal(str)                                    # GTA nutzt diese Taste: erst ein zweiter Klick nimmt sie
    wartet = Signal(bool)                                  # hört auf echte Tasten
    legende_arten = (("frei", "frei"), ("hub", "Hub"), ("gta", "GTA"))
    zeigt = ""                                             # gewählte Kennung
    hell = ""                                              # Kennung unter der Maus in der Liste
    _gefragt = ("", 0.0)

    def __init__(self, eltern, x, y, w, h, maus: bool, pruefen):
        """Sucht sich im Platz w x h die passende Größe. pruefen(vk, mods, Kennung) -> True, wenn die Taste dafür geht"""
        breit = BREIT if maus else TASTEN_BREIT
        je_ = min(w / breit, h / hoch(maus))
        super().__init__(eltern, x + (w - int(je_ * breit)) // 2, y + (h - int(je_ * hoch(maus))) // 2, int(je_ * breit), int(je_ * hoch(maus)), maus_daneben=maus)
        self.vk, self.mods, self.pruefen = _vk_tafel(), set(), pruefen
        self.zeilen, self.gta = [], set()

    def belegen(self, zeilen: list, gta: set) -> None:
        """zeilen = [{"id", "vk", "mods", "text"}], gta = GTAs eigene Tasten"""
        if (zeilen, gta) != (self.zeilen, self.gta):
            self.zeilen, self.gta = zeilen, gta
            self.faerben()

    def zeigen(self, id_: str) -> None:
        if id_ != self.zeigt:
            self.zeigt, self.mods, self._gefragt = id_, set(), ("", 0.0)
            self.faerben()

    def hervorheben(self, id_: str) -> None:
        if id_ != self.hell:
            self.hell = id_
            self.faerben()

    def auf(self, t: str) -> list:
        """Zeilen, die auf dieser Taste liegen"""
        return [z for z in self.zeilen if t and z["vk"] and custommacros.gta_taste(z["vk"]) == t]

    def _hier(self, t: str) -> list:
        """… und zwar genau mit den eingerasteten Zusatztasten"""
        return [z for z in self.auf(t) if set(z["mods"]) == self.mods]

    def faerben(self) -> None:
        ringe, punkte, belegt = {}, set(), set()
        for z in self.zeilen:
            t = custommacros.gta_taste(z["vk"]) if z["vk"] else ""
            if not t:
                continue
            (belegt if set(z["mods"]) == self.mods else punkte).add(t)
            ring = "wahl" if z["id"] == self.zeigt and not self.mods else "hell" if z["id"] == self.hell else ""
            if ring:
                for k in (t, *(m for m, art in _MOD.items() if art in z["mods"] and m not in ("KEY_RCONTROL", "KEY_RSHIFT"))):
                    if ringe.get(k) != "wahl":
                        ringe[k] = ring
        stand = {}
        for t, _ in self.felder:
            vk = self.vk.get(t, 0)
            if t in _MOD:
                art = "hub" if _MOD[t] in self.mods else "gta"
                if _MOD[t] in self.mods:
                    ringe[t] = "wahl"
            elif t in belegt:
                art = "hub"
            elif not (vk and self.pruefen(vk, tuple(self.mods), self.zeigt)):
                art = "fest"
            else:                                          # F-Tasten mit Strg, Alt oder Shift nimmt in GTA niemand
                art = "gta" if t in self.gta and not (self.mods and t[4:5] == "F" and t[5:].isdigit()) else "frei"
            stand[t] = art, t in punkte, ringe.get(t, "")
        self.setzen(stand)

    def klickbar(self, t: str) -> bool:
        return bool(t) and (t in _MOD or self.stand.get(t, ("",))[0] in ("hub", "frei") or self.stand.get(t, ("",))[0] == "gta" and bool(self.zeigt))

    def mousePressEvent(self, e) -> None:
        if self._umschalten(e):
            return
        t = self._unter(e.position())
        if not t or e.button() != Qt.MouseButton.LeftButton:
            e.ignore()
            return
        self.setFocus()
        if t in _MOD:                                      # Strg, Alt, Shift: rasten ein, dann die eigentliche Taste
            self.mods ^= {_MOD[t]}
            self.faerben()
        elif self.klickbar(t):
            self._nehmen(t, self.vk.get(t, 0))

    def _nehmen(self, t: str, vk: int) -> None:
        mods = [m for m in custommacros.MODS if m in self.mods]
        schon = self._hier(t)
        if schon and self.zeigt not in [z["id"] for z in schon] or not self.zeigt:
            self.geklickt.emit(t)
            return
        if schon or not vk or not self.pruefen(vk, tuple(mods), self.zeigt):
            return
        jetzt = time.monotonic()
        if self.stand.get(t, ("",))[0] == "gta" and not (self._gefragt[0] == t and jetzt - self._gefragt[1] < 6):
            self._gefragt = t, jetzt
            self.fragt.emit(t)
            return
        self.mods, self._gefragt = set(), ("", 0.0)
        self.umgelegt.emit(self.zeigt, vk, mods)
        self.faerben()

    # --- echte Tasten, solange das Bild den Fokus hat
    def event(self, e) -> bool:
        if self.hasFocus() and self.zeigt and e.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            e.accept()
            t = taste_aus(e) if e.type() == QEvent.Type.KeyPress else None
            if t and t[0] == 0x1B:
                self.mods = set()
                self.clearFocus()
                self.faerben()
            elif t and t[0] == 0x08 and not t[1]:
                self.umgelegt.emit(self.zeigt, 0, [])
            elif t:
                self.mods = set(t[1])
                self.faerben()
                self._nehmen(custommacros.gta_taste(t[0]), t[0])
                self.mods = set()
                self.faerben()
            return True
        return super().event(e)

    def focusInEvent(self, e) -> None:
        self.wartet.emit(True)
        super().focusInEvent(e)

    def focusOutEvent(self, e) -> None:
        self.wartet.emit(False)
        super().focusOutEvent(e)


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
