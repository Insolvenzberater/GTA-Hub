"""Ränge der Crew im Chat-Overlay (1.1.88, Wunsch 23.12.: „die Farben signalisieren Level – je höher, desto krasser“).

Discord zeigt den Level-Rang nur als Namensfarbe. Der Hub liest diese Farbe exakt, also lässt sich der Rang daraus
ablesen. Keine Zahlen, nur der Name der Rolle. Wer eine eigene Farbe trägt (Booster …), bekommt kein Abzeichen –
raten wäre schlimmer als nichts. 1.1.90: jeder Rang hat einen Rahmen, ab Public Enemy eine eigene Form.
1.1.95 (Wünsche 23.12.: „an der Pille sehen, welcher höher ist“, „ab Thug hochzählen“, „subtiler, keine Pfeile“,
„Stein – veredle die Idee“): Thug bis Facilitator haben dieselbe Pille mit einem Edelstein vor dem Namen, der von Rang
zu Rang feiner geschliffen ist: Dreieck, Raute, Fünfeck, Sechseck, Smaragdschliff, Diamant. Die Schilder darüber haben
Streifen und Pfeilspitzen außen. 1.1.97 („mit der Größe arbeiten“ – der Steine): sie wachsen mit dem Rang (STEIN_R)."""
import math
import re
from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

SERVER = "673720693208383489"        # nur hier bedeuten die Farben diese Ränge
NAH = 2                              # so weit darf jeder Farbkanal abweichen. Eng: Namen mit Farbverlauf misst der Hub
                                     # nur im Schnitt, so ein Mischwert soll nie zufällig wie ein Rang aussehen


class Rang(NamedTuple):
    name: str                        # wie in Discord
    kurz: str                        # wenn der volle Name nicht mehr in die Zeile passt
    stufe: int                       # 1 … 6: wie auffällig
    farbe: str                       # im Overlay
    farbe2: str = ""                 # zweite Farbe für den Verlauf ab Stufe 5
    form: str = "stein"
    mehr: int = 0                    # Stein: Schliff 1 … 6; sonst Streifen (schräg) bzw. Pfeilspitzen (spitz)


RAENGE = {"B57171": Rang("THUG", "THUG", 1, "BE7E7E", mehr=1),
          "A8356D": Rang("HUSTLER", "HUSTLER", 2, "CA4083", mehr=2),
          "35B29A": Rang("SOLDIER", "SOLDIER", 2, "3ABFA6", mehr=3),
          "D5DE84": Rang("TRIGGER", "TRIGGER", 3, "D5DE84", mehr=4),
          "228DFA": Rang("ENFORCER", "ENFORCER", 3, "3E9DFF", mehr=5),
          "00FFD6": Rang("FACILITATOR", "FACILITATOR", 3, "00FFD6", mehr=6),
          "00FF20": Rang("PUBLIC ENEMY", "ENEMY", 4, "22F53E", form="schraeg", mehr=1),
          "E91E63": Rang("PUBIC ENEMY", "ENEMY", 4, "F5336F", form="schraeg", mehr=2),
          "A5BE7F": Rang("SHOT CALLER", "CALLER", 4, "B2CC8B", form="spitz", mehr=2),
          "FF00A0": Rang("STREET BOSS", "BOSS", 5, "FF2BB0", "B44DFF", "banner"),
          "FFA000": Rang("KINGPIN", "KINGPIN", 5, "FFA31A", "FF4D2E", "krone"),
          "FFFA00": Rang("FIB MOST WANTED", "WANTED", 6, "FFF43A", "FF3B3B", "schwingen")}
SEITE = {"stein": 8, "schraeg": 9, "spitz": 10, "banner": 12, "krone": 11, "schwingen": 16}   # Platz links/rechts vom Text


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
    if r.stufe < 5:
        return r.farbe
    c = QColor("#" + r.farbe)
    return "".join(f"{round(k + (255 - k) * 0.72):02X}" for k in (c.red(), c.green(), c.blue()))


def _rand(r: Rang) -> float:
    """Platz außen neben dem Körper für Zacken, Streifen und Pfeilspitzen (vor dem Skalieren)."""
    if not r.mehr:
        return 0.0
    return 0.0 if r.form == "stein" else 4.2 * r.mehr


# Stein je Schliff: Halbmesser (wächst mit dem Rang) und wie breit er im Verhältnis dazu ist
STEIN_R = {1: 3.5, 2: 4.2, 3: 4.8, 4: 5.3, 5: 5.7, 6: 6.5}
STEIN_B = {1: 0.87, 2: 0.84, 3: 0.95, 4: 0.87, 5: 0.8, 6: 1.0}


def _stein_x(r: Rang) -> float:
    """Mitte des Steins, vom linken Rand aus."""
    return 4.6 + STEIN_R[r.mehr] * STEIN_B[r.mehr]


def text_links(r: Rang, s: float) -> float:
    """So weit rechts vom Rand des Abzeichens beginnt der Name."""
    if r.form == "stein":
        return (_stein_x(r) + STEIN_R[r.mehr] * STEIN_B[r.mehr] + 3.6) * s
    return (SEITE[r.form] + _rand(r)) * s


def breite(r: Rang, text: str, fm, s: float) -> float:
    return text_links(r, s) + fm.horizontalAdvance(text) + (SEITE[r.form] + _rand(r)) * s


def _vieleck(punkte) -> QPainterPath:
    p = QPainterPath()
    for i, (x, y) in enumerate(punkte):
        p.lineTo(x, y) if i else p.moveTo(x, y)
    p.closeSubpath()
    return p


def umriss(form: str, r: QRectF, s: float) -> QPainterPath:
    l, o, re, u, m, h = r.left(), r.top(), r.right(), r.bottom(), r.center().y(), r.height()
    if form == "schraeg":                                # Fahndungsschild: schräg gestellt
        d = 5 * s
        return _vieleck(((l + d, o), (re, o), (re - d, u), (l, u)))
    if form == "spitz":                                  # beide Enden laufen spitz zu
        d = 6 * s
        return _vieleck(((l + d, o), (re - d, o), (re, m), (re - d, u), (l + d, u), (l, m)))
    if form == "banner":                                 # Banner mit eingeschnittenen Enden
        d = 6 * s
        return _vieleck(((l, o), (re, o), (re - d, m), (re, u), (l, u), (l + d, m)))
    if form == "krone":                                  # Krone: außen zwei Spitzen, in der Mitte die höchste
        z, c, b = h * 0.34, r.center().x(), 7 * s
        return _vieleck(((l, o - z * 0.8), (l + 7 * s, o + h * 0.06), (c - b, o + h * 0.06), (c, o - z),
                         (c + b, o + h * 0.06), (re - 7 * s, o + h * 0.06), (re, o - z * 0.8),
                         (re - 3.5 * s, u), (l + 3.5 * s, u)))
    if form == "schwingen":                              # Enden wie Schwingen: drei Federn, oben die längste
        x = [(0, 0.0), (5.5, 0.30), (3.5, 0.34), (8, 0.62), (6.5, 0.66), (11, 1.0)]
        links = [(l + a * s, o + b * h) for a, b in x]
        rechts = [(re - a * s, o + b * h) for a, b in x]
        return _vieleck(rechts + links[::-1])
    p = QPainterPath()
    p.addRoundedRect(r, h / 2, h / 2)
    return p


def _regel(n: int, dreh: float = -90, rx: float = 1.0, ry: float = 1.0) -> list:
    return [(rx * math.cos(math.radians(dreh + 360 * i / n)), ry * math.sin(math.radians(dreh + 360 * i / n))) for i in range(n)]


# Umriss je Schliff (Mitte 0/0, Halbmesser 1) und wie groß die Tafel in der Mitte ist
SCHLIFF = {1: ([(x, y + 0.2) for x, y in _regel(3)], 0.36),
           2: (_regel(4, rx=0.84), 0.42),
           3: ([(x, y + 0.04) for x, y in _regel(5)], 0.48),
           4: (_regel(6), 0.52),
           5: ([(-0.42, -1), (0.42, -1), (0.8, -0.62), (0.8, 0.62), (0.42, 1), (-0.42, 1), (-0.8, 0.62), (-0.8, -0.62)], 0.54)}
_O = ((-0.6, -0.86), (0.0, -0.86), (0.6, -0.86))         # Diamant von der Seite: Tafel, Gürtel, Spitze
_G = ((-1.0, -0.3), (-0.4, -0.3), (0.4, -0.3), (1.0, -0.3))
_S = (0.0, 0.88)
DIAMANT = (((_O[0], _G[0], _G[1]), 0.30), ((_O[0], _G[1], _O[1]), 0.62), ((_O[1], _G[1], _G[2]), 0.42), ((_O[1], _G[2], _O[2]), 0.14),
           ((_O[2], _G[2], _G[3]), -0.18), ((_G[0], _G[1], _S), 0.12), ((_G[1], _G[2], _S), -0.12), ((_G[2], _G[3], _S), -0.42))


def _facetten(schliff: int) -> tuple:
    """(Umriss, [(Punkte, Helligkeit -1 … 1)]) – Licht von oben links."""
    if schliff >= 6:
        return (_O[0], _O[2], _G[3], _S, _G[0]), DIAMANT
    aussen, tafel = SCHLIFF[schliff]
    mx, my = (sum(p[i] for p in aussen) / len(aussen) for i in (0, 1))
    innen = [(mx + (x - mx) * tafel, my + (y - my) * tafel) for x, y in aussen]
    f = []
    for i, a in enumerate(aussen):
        j = (i + 1) % len(aussen)
        w = math.atan2((a[1] + aussen[j][1]) / 2 - my, (a[0] + aussen[j][0]) / 2 - mx)
        f.append(((a, aussen[j], innen[j], innen[i]), 0.55 * math.cos(w - math.radians(-125))))
    f.append((innen, 0.22))
    return aussen, f


def _ton(f: str, h: float) -> QColor:
    """h > 0: Richtung Weiß, h < 0: Richtung Dunkel."""
    c, z = QColor("#" + f), 255 if h > 0 else 14
    return QColor(*(round(k + (z - k) * min(abs(h), 1.0)) for k in (c.red(), c.green(), c.blue())))


def _stein_malen(p: QPainter, rg: Rang, pille: QPainterPath, c: QPointF, rad: float, s: float) -> None:
    glanz = 0.55 + 0.11 * rg.mehr                        # Thug stumpf, Facilitator poliert
    aussen, facetten = _facetten(rg.mehr)

    def pfad(punkte) -> QPainterPath:
        return _vieleck([(c.x() + x * rad, c.y() + y * rad) for x, y in punkte])
    u = pfad(aussen)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    if rg.mehr >= 4:                                     # Hauch von Schein um die besten drei
        g = QRadialGradient(c, rad * 1.9)
        g.setColorAt(0.35, _a(rg.farbe, 34 + 16 * (rg.mehr - 4)))
        g.setColorAt(1, _a(rg.farbe, 0))
        p.fillPath(pille, QBrush(g))
    st = QPen(_a("070B12", 210), 1.5 * s)
    st.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.strokePath(u, st)
    p.fillPath(u, _ton(rg.farbe, -0.1))
    for punkte, h in facetten:
        p.fillPath(pfad(punkte), _ton(rg.farbe, h * glanz * (1.0 if h > 0 else 1.05)))
    if rg.mehr >= 5:                                     # Funkeln oben links
        x, y, l = c.x() - 0.5 * rad, c.y() - (0.62 if rg.mehr == 5 else 0.5) * rad, (0.42 if rg.mehr == 5 else 0.62) * rad
        d = l * 0.16
        p.fillPath(_vieleck(((x, y - l), (x + d, y - d), (x + l, y), (x + d, y + d), (x, y + l), (x - d, y + d), (x - l, y),
                             (x - d, y - d))), QColor(255, 255, 255, 235))
    p.restore()


def _beiwerk(rg: Rang, k: QRectF, s: float) -> list:
    """Linien neben dem Körper k: Streifen und Pfeilspitzen."""
    o, u, m, z = k.top(), k.bottom(), k.center().y(), []

    def linie(*pkt):
        p = QPainterPath()
        p.moveTo(*pkt[0])
        for q in pkt[1:]:
            p.lineTo(*q)
        z.append(p)
    for i in range(1, rg.mehr + 1 if rg.form in ("schraeg", "spitz") else 0):
        a = 4.2 * s * i
        if rg.form == "schraeg":
            d = 5 * s
            linie((k.left() + d - a, o), (k.left() - a, u))
            linie((k.right() + a, o), (k.right() - d + a, u))
        else:
            d = 6 * s
            linie((k.left() + d - a, o), (k.left() - a, m), (k.left() + d - a, u))
            linie((k.right() - d + a, o), (k.right() + a, m), (k.right() - d + a, u))
    return z


def _a(f: str, a: int) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


def malen(p: QPainter, r: QRectF, rg: Rang, text, s: float, text_malen) -> None:
    """text = fertiges Stück Text (schon an seiner Stelle). Stufe 1–3 schlichte Pille mit Edelstein, 4 satter Rand mit Füllung,
    5/6 Verlauf mit Schein."""
    f1, f2, stufe = rg.farbe, rg.farbe2 or rg.farbe, rg.stufe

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
    dick = {1: 1.0, 2: 1.0, 3: 1.1, 4: 1.3, 5: 1.5, 6: 1.7}[stufe] * s
    rand = _rand(rg) * s
    k = r.adjusted(dick / 2 + rand, dick / 2, -dick / 2 - rand, -dick / 2)
    pfad = umriss(rg.form, k, s)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if stufe == 4:                                       # nur ein Hauch von Schein
        p.strokePath(pfad, stift(verlauf(30, 30), 4.0 * s))
    if stufe >= 5:                                       # weicher Schein nach außen
        for d, a in ((9.0, 16), (6.0, 26), (3.2, 40)):
            a += 12 * (stufe - 5)
            p.strokePath(pfad, stift(verlauf(a, a), d * s))
    p.fillPath(pfad, _a("0B1220", {1: 130, 2: 160, 3: 180}.get(stufe, 205)))
    if stufe <= 3:                                       # Schimmer von oben, je höher desto mehr
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, _a(f1, 14 + 9 * rg.mehr))
        g.setColorAt(1, _a(f1, 6 + 3 * rg.mehr))
        p.fillPath(pfad, QBrush(g))
    if stufe >= 4:
        p.fillPath(pfad, verlauf(60, 60 if rg.farbe2 else 35))
    if stufe == 4:                                       # Glas: obere Hälfte heller, harte Kante in der Mitte
        g = QLinearGradient(0, k.top(), 0, k.bottom())
        for x, a in ((0, 120), (0.49, 52), (0.51, 8), (1, 46)):
            g.setColorAt(x, _a(f1, a))
        p.fillPath(pfad, QBrush(g))
    p.setOpacity(0.42 + 0.09 * rg.mehr if stufe <= 3 else 1.0)
    p.strokePath(pfad, stift(verlauf(255, 255), dick))
    if stufe == 4:                                       # Lichtkante oben
        rein = 7 * s
        g = QLinearGradient(k.left() + rein, 0, k.right() - rein, 0)
        for x, a in ((0, 0), (0.3, 210), (0.75, 0)):
            g.setColorAt(x, QColor(255, 255, 255, a))
        p.setPen(QPen(QBrush(g), 1.0 * s))
        p.drawLine(QPointF(k.left() + rein, k.top()), QPointF(k.right() - rein, k.top()))
    for i, z in enumerate(_beiwerk(rg, k, s)):           # nach außen schwächer
        st = stift(QBrush(_a(f1, 235 if i < 2 else 125)), 1.7 * s)
        st.setCapStyle(Qt.PenCapStyle.FlatCap)
        st.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        p.strokePath(z, st)
    p.restore()
    text_malen(p, text, s, 0.75)
    if rg.form == "stein":
        _stein_malen(p, rg, pfad, QPointF(r.left() + _stein_x(rg) * s, k.center().y()), STEIN_R[rg.mehr] * s, s)
