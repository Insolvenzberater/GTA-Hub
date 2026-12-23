"""Ränge der Crew im Chat-Overlay (1.1.88, Wunsch 23.12.: „die Farben signalisieren Level – je höher, desto krasser“).

Discord zeigt den Level-Rang nur als Namensfarbe. Der Hub liest diese Farbe exakt, also lässt sich der Rang daraus
ablesen. Keine Zahlen, nur der Name der Rolle. Wer eine eigene Farbe trägt (Booster …), bekommt kein Abzeichen –
raten wäre schlimmer als nichts. 1.1.90: jeder Rang hat einen Rahmen, ab Public Enemy eine eigene Form.
1.1.99 (Wunsch 23.12.: „zu random, man erkennt keine richtige Reihenfolge“ -> „Flügel wachsen“): eine Regel für alle.
Thug ist ein Kasten, dann wird das Abzeichen je Rang oben breiter und bekommt Federn (FLUEGEL), Glanz und Schein nehmen
mit zu (_stil). Kingpin (Krone) und FIB Most Wanted (volle Schwingen) gefielen schon vorher und sind unverändert."""
import re
from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

SERVER = "673720693208383489"        # nur hier bedeuten die Farben diese Ränge
NAH = 2                              # so weit darf jeder Farbkanal abweichen. Eng: Namen mit Farbverlauf misst der Hub
                                     # nur im Schnitt, so ein Mischwert soll nie zufällig wie ein Rang aussehen


class Rang(NamedTuple):
    name: str                        # wie in Discord
    kurz: str                        # wenn der volle Name nicht mehr in die Zeile passt
    stufe: int                       # 1 … 6: wie auffällig
    farbe: str                       # im Overlay
    farbe2: str = ""                 # zweite Farbe für den Verlauf (ab Facilitator)
    form: str = "fluegel"


RAENGE = {"B57171": Rang("THUG", "THUG", 1, "BE7E7E"),
          "A8356D": Rang("HUSTLER", "HUSTLER", 2, "CA4083"),
          "35B29A": Rang("SOLDIER", "SOLDIER", 2, "3ABFA6"),
          "D5DE84": Rang("TRIGGER", "TRIGGER", 3, "D5DE84"),
          "228DFA": Rang("ENFORCER", "ENFORCER", 3, "3E9DFF"),
          "00FFD6": Rang("FACILITATOR", "FACILITATOR", 3, "00FFD6", "14C4FF"),
          "00FF20": Rang("PUBLIC ENEMY", "ENEMY", 4, "22F53E", "B4FF3C"),
          "E91E63": Rang("PUBIC ENEMY", "ENEMY", 4, "F5336F", "FF6A4D"),
          "A5BE7F": Rang("SHOT CALLER", "CALLER", 4, "B2CC8B", "E9E27C"),
          "FF00A0": Rang("STREET BOSS", "BOSS", 5, "FF2BB0", "B44DFF"),
          "FFA000": Rang("KINGPIN", "KINGPIN", 5, "FFA31A", "FF4D2E", "krone"),
          "FFFA00": Rang("FIB MOST WANTED", "WANTED", 6, "FFF43A", "FF3B3B", "schwingen")}
PLATZ = {x.farbe: i for i, x in enumerate(RAENGE.values())}      # 0 = Thug … 11 = FIB Most Wanted
# So viel ist es oben je Seite breiter als unten, und wie viele Federn: Thug … Street Boss
FLUEGEL = ((0, 0), (2.5, 0), (5, 0), (6, 1), (7, 1), (8, 1), (8.5, 2), (9.2, 2), (9.9, 2), (10.6, 2))


class Stil(NamedTuple):
    rand: int                        # Deckkraft des Rahmens
    dick: float
    glas: tuple                      # Füllung oben, über der Mitte, unter der Mitte, unten
    kante: int                       # Lichtkante oben
    schein: int


def _stil(rg: Rang) -> Stil:
    """Wird vom matten Thug bis zum leuchtenden Street Boss gleichmäßig mehr."""
    n = PLATZ[rg.farbe]
    a = n / (len(FLUEGEL) - 1)
    return Stil(round(105 + 150 * min(1.0, a * 1.6)), 1.0 + 0.5 * a,
                tuple(round(u + v * a) for u, v in ((14, 140), (12, 70), (10, 16), (10, 72))),
                round(235 * a) if n > 1 else 0, max(0, n - 3) * 6)


def _seite(r: Rang) -> float:
    """Platz links und rechts vom Text (vor dem Skalieren)."""
    if r.form == "fluegel":
        return 5.5 + FLUEGEL[PLATZ[r.farbe]][0] * 0.72
    return {"krone": 11, "schwingen": 16}[r.form]


def rang(farbe: str):
    """"RRGGBB" aus Discord -> Rang oder None."""
    if len(farbe or "") != 6:
        return None
    if farbe.upper() in RAENGE:
        return RAENGE[farbe.upper()]
    k = [int(farbe[i:i + 2], 16) for i in (0, 2, 4)]
    for f, r in RAENGE.items():
        if all(abs(int(f[i:i + 2], 16) - v) <= NAH for i, v in zip((0, 2, 4), k)):
            return r
    return None


def aus_rollen(rollen):
    """Rollen aus dem Discord-Profil („Kingpin (lvl 90)“) -> höchster Rang oder None."""
    best, r = -1, None
    for t in rollen:
        m = re.match(r"\s*(.+?)\s*\(\s*lvl\s*(\d+)\s*\)", t or "", re.I)
        x = next((x for x in RAENGE.values() if m and x.name == m.group(1).upper()), None)
        if x and int(m.group(2)) > best:
            best, r = int(m.group(2)), x
    return r


def schrift_farbe(r: Rang) -> str:
    """Im Abzeichen ab Stufe 5 fast weiß mit einem Hauch der Rangfarbe – sonst geht die Schrift im Schein unter."""
    if r.stufe < 5 and r.name != "SHOT CALLER":
        return r.farbe
    c, hell = QColor("#" + r.farbe), 0.72 if r.stufe >= 5 else 0.5
    return "".join(f"{round(k + (255 - k) * hell):02X}" for k in (c.red(), c.green(), c.blue()))


def breite(r: Rang, text: str, fm, s: float) -> float:
    return fm.horizontalAdvance(text) + 2 * _seite(r) * s


def _vieleck(punkte) -> QPainterPath:
    p = QPainterPath()
    for i, (x, y) in enumerate(punkte):
        p.lineTo(x, y) if i else p.moveTo(x, y)
    p.closeSubpath()
    return p


def umriss(rg: Rang, r: QRectF, s: float) -> QPainterPath:
    l, o, re, u, h = r.left(), r.top(), r.right(), r.bottom(), r.height()
    if rg.form == "krone":                               # Krone: außen zwei Spitzen, in der Mitte die höchste
        z, c, b = h * 0.34, r.center().x(), 7 * s
        return _vieleck(((l, o - z * 0.8), (l + 7 * s, o + h * 0.06), (c - b, o + h * 0.06), (c, o - z),
                         (c + b, o + h * 0.06), (re - 7 * s, o + h * 0.06), (re, o - z * 0.8),
                         (re - 3.5 * s, u), (l + 3.5 * s, u)))
    if rg.form == "schwingen":                           # Enden wie Schwingen: drei Federn, oben die längste
        x = [(0, 0.0), (5.5, 0.30), (3.5, 0.34), (8, 0.62), (6.5, 0.66), (11, 1.0)]
    else:
        breit, federn = FLUEGEL[PLATZ[rg.farbe]]
        x = [(0, 0.0)]
        for i in range(1, federn + 1):
            y = i / (federn + 1)
            x += [(breit * y + 2.0, y), (breit * y - 0.2, y + 0.05)]
        x.append((breit, 1.0))
    links = [(l + a * s, o + b * h) for a, b in x]
    rechts = [(re - a * s, o + b * h) for a, b in x]
    return _vieleck(rechts + links[::-1])


def _a(f: str, a: int) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


def malen(p: QPainter, r: QRectF, rg: Rang, text, s: float, text_malen) -> None:
    """text = fertiges Stück Text (schon an seiner Stelle)."""
    f1, f2 = rg.farbe, rg.farbe2 or rg.farbe

    def verlauf(a1: int, a2: int) -> QBrush:
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, _a(f1, a1))
        g.setColorAt(1, _a(f2, a2))
        return QBrush(g)

    def stift(pinsel: QBrush, dick: float) -> QPen:
        st = QPen(pinsel, dick)
        st.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return st
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    if rg.form == "fluegel":
        _schild(p, r, rg, _stil(rg), s, verlauf, stift)
    else:                                                # Kingpin, FIB Most Wanted: Verlauf mit starkem Schein
        dick = {5: 1.5, 6: 1.7}[rg.stufe] * s
        pfad = umriss(rg, r.adjusted(dick / 2, dick / 2, -dick / 2, -dick / 2), s)
        for d, a in ((9.0, 16), (6.0, 26), (3.2, 40)):
            a += 12 * (rg.stufe - 5)
            p.strokePath(pfad, stift(verlauf(a, a), d * s))
        p.fillPath(pfad, _a("0B1220", 205))
        p.fillPath(pfad, verlauf(60, 60))
        p.strokePath(pfad, stift(verlauf(255, 255), dick))
    p.restore()
    text_malen(p, text, s, 0.75)


def _schild(p: QPainter, r: QRectF, rg: Rang, st: Stil, s: float, verlauf, stift) -> None:
    dick = st.dick * s
    k = r.adjusted(dick / 2, dick / 2, -dick / 2, -dick / 2)
    pfad = umriss(rg, k, s)
    if st.schein:                                        # Schein nach außen
        for d, a in ((7.5, 0.4), (5.0, 0.7), (2.8, 1.0)):
            p.strokePath(pfad, stift(verlauf(round(st.schein * a), round(st.schein * a)), d * s))
    p.fillPath(pfad, _a("0B1220", 130 if rg.stufe == 1 else 185))
    g = QLinearGradient(0, k.top(), 0, k.bottom())       # Metall/Glas: obere Hälfte heller, harte Kante in der Mitte
    for x, a in zip((0, 0.48, 0.52, 1), st.glas):
        g.setColorAt(x, _a(rg.farbe, a))
    p.fillPath(pfad, QBrush(g))
    if rg.farbe2:
        p.fillPath(pfad, verlauf(0, 55))
    p.strokePath(pfad, stift(verlauf(st.rand, st.rand), dick))
    if st.kante:                                         # Lichtkante oben
        links, rechts = k.left() + 7 * s, k.right() - 7 * s
        g = QLinearGradient(links, 0, rechts, 0)
        for x, a in ((0, 0), (0.3, st.kante), (0.8, 0)):
            g.setColorAt(x, QColor(255, 255, 255, a))
        p.setPen(QPen(QBrush(g), 1.0 * s))
        p.drawLine(QPointF(links, k.top()), QPointF(rechts, k.top()))
