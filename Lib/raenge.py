"""Ränge der Crew im Chat-Overlay (1.1.88, Wunsch 23.12.: „die Farben signalisieren Level – je höher, desto krasser“).

Discord zeigt den Level-Rang nur als Namensfarbe. Der Hub liest diese Farbe exakt, also lässt sich der Rang daraus
ablesen. Keine Zahlen, nur der Name der Rolle. Wer eine eigene Farbe trägt (Booster …), bekommt kein Abzeichen –
raten wäre schlimmer als nichts. 1.1.90: jeder Rang hat einen Rahmen, ab Public Enemy eine eigene Form.
1.1.98 (Wunsch 23.12.: „mit zunehmendem Rang schöner, mit mehreren Beispielen gemischt, nicht nur einem Ding“): jeder
Rang hat eine eigene Form und es kommt je Stufe etwas dazu – Ecken, Metallglanz, Schliff, Innenrahmen, Neigung, zweite
Farbe, Schein (siehe STIL). Kingpin und FIB Most Wanted gefielen schon vorher und sind unverändert."""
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
    farbe2: str = ""                 # zweite Farbe für den Verlauf ab Stufe 5
    form: str = "kasten"
    mehr: int = 0                    # Streifen neben dem Schild (schräg)


RAENGE = {"B57171": Rang("THUG", "THUG", 1, "BE7E7E"),
          "A8356D": Rang("HUSTLER", "HUSTLER", 2, "CA4083"),
          "35B29A": Rang("SOLDIER", "SOLDIER", 2, "3ABFA6", form="kanten"),
          "D5DE84": Rang("TRIGGER", "TRIGGER", 3, "D5DE84", form="plakette"),
          "228DFA": Rang("ENFORCER", "ENFORCER", 3, "3E9DFF", form="spitz"),
          "00FFD6": Rang("FACILITATOR", "FACILITATOR", 3, "00FFD6", "14C4FF", "spitz"),
          "00FF20": Rang("PUBLIC ENEMY", "ENEMY", 4, "22F53E", "B4FF3C", "schraeg", 1),
          "E91E63": Rang("PUBIC ENEMY", "ENEMY", 4, "F5336F", "FF6A4D", "schraeg", 2),
          "A5BE7F": Rang("SHOT CALLER", "CALLER", 4, "B2CC8B", "E9E27C", "fluegel"),
          "FF00A0": Rang("STREET BOSS", "BOSS", 5, "FF2BB0", "B44DFF", "banner"),
          "FFA000": Rang("KINGPIN", "KINGPIN", 5, "FFA31A", "FF4D2E", "krone"),
          "FFFA00": Rang("FIB MOST WANTED", "WANTED", 6, "FFF43A", "FF3B3B", "schwingen")}


class Stil(NamedTuple):
    rand: int                        # Deckkraft des Rahmens
    dick: float = 1.0
    ecken: int = 0                   # betonte Ecken
    glas: tuple = (0, 0, 0, 0)       # Füllung oben, über der Mitte, unter der Mitte, unten
    kante: int = 0                   # Lichtkante oben
    innen: int = 0                   # zweiter Rahmen innen
    schein: int = 0


STIL = {"THUG": Stil(105, glas=(16, 14, 12, 10)),
        "HUSTLER": Stil(105, ecken=255, glas=(34, 26, 18, 12)),
        "SOLDIER": Stil(215, 1.1, glas=(70, 40, 14, 28), kante=90),
        "TRIGGER": Stil(230, 1.1, glas=(84, 46, 14, 34), kante=130),
        "ENFORCER": Stil(255, 1.2, glas=(110, 60, 16, 46), kante=170, schein=10),
        "FACILITATOR": Stil(255, 1.2, glas=(110, 60, 16, 50), kante=190, innen=120, schein=18),
        "PUBLIC ENEMY": Stil(255, 1.3, glas=(140, 74, 22, 62), kante=210, schein=22),
        "PUBIC ENEMY": Stil(255, 1.3, glas=(150, 80, 24, 70), kante=215, innen=110, schein=26),
        "SHOT CALLER": Stil(255, 1.4, glas=(120, 62, 14, 48), kante=230, schein=30),
        "STREET BOSS": Stil(255, 1.5, glas=(150, 80, 26, 80), kante=235, schein=34)}
SEITE = {"kasten": 6.5, "kanten": 7.5, "plakette": 8.5, "fluegel": 13.5, "schraeg": 9, "spitz": 10, "banner": 12, "krone": 11, "schwingen": 16}   # Platz links/rechts vom Text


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
    if r.stufe < 5 and r.form != "fluegel":
        return r.farbe
    c, hell = QColor("#" + r.farbe), 0.72 if r.stufe >= 5 else 0.5
    return "".join(f"{round(k + (255 - k) * hell):02X}" for k in (c.red(), c.green(), c.blue()))


def _rand(r: Rang) -> float:
    """Platz außen neben dem Körper für Zacken, Streifen und Pfeilspitzen (vor dem Skalieren)."""
    if not r.mehr:
        return 0.0
    return 4.2 * r.mehr


def breite(r: Rang, text: str, fm, s: float) -> float:
    return fm.horizontalAdvance(text) + 2 * (SEITE[r.form] + _rand(r)) * s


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
    if form == "kanten":                                 # alle vier Ecken schräg
        e = 4 * s
        return _vieleck(((l + e, o), (re - e, o), (re, o + e), (re, u - e), (re - e, u), (l + e, u), (l, u - e), (l, o + e)))
    if form == "plakette":                               # zwei Ecken gegenüber weit abgeschrägt
        e = h * 0.52
        return _vieleck(((l + e, o), (re, o), (re, u - e), (re - e, u), (l, u), (l, o + e)))
    if form == "fluegel":                                # oben breiter, mit einer Feder je Seite
        x = [(0, 0.0), (6.0, 0.52), (4.0, 0.56), (9.0, 1.0)]
        return _vieleck([(re - a * s, o + b * h) for a, b in x] + [(l + a * s, o + b * h) for a, b in x][::-1])
    p = QPainterPath()
    p.addRoundedRect(r, 2.6 * s, 2.6 * s)
    return p


def _streifen(rg: Rang, k: QRectF, s: float) -> list:
    """Schräge Streifen links und rechts neben dem Schild, von innen nach außen."""
    z, d = [], 5 * s
    for i in range(1, rg.mehr + 1):
        a, b = (4.2 * i + 0.75) * s, 1.5 * s
        z.append((i, _vieleck(((k.left() + d - a, k.top()), (k.left() + d - a + b, k.top()), (k.left() - a + b, k.bottom()),
                               (k.left() - a, k.bottom())))))
        z.append((i, _vieleck(((k.right() + a, k.top()), (k.right() + a - b, k.top()), (k.right() - d + a - b, k.bottom()),
                               (k.right() - d + a, k.bottom())))))
    return z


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
    st = STIL.get(rg.name)
    if st:
        _schild(p, r, rg, st, s, verlauf, stift)
    else:                                                # Kingpin, FIB Most Wanted: Verlauf mit starkem Schein
        dick = {5: 1.5, 6: 1.7}[rg.stufe] * s
        pfad = umriss(rg.form, r.adjusted(dick / 2, dick / 2, -dick / 2, -dick / 2), s)
        for d, a in ((9.0, 16), (6.0, 26), (3.2, 40)):
            a += 12 * (rg.stufe - 5)
            p.strokePath(pfad, stift(verlauf(a, a), d * s))
        p.fillPath(pfad, _a("0B1220", 205))
        p.fillPath(pfad, verlauf(60, 60))
        p.strokePath(pfad, stift(verlauf(255, 255), dick))
    p.restore()
    text_malen(p, text, s, 0.75)


def _schild(p: QPainter, r: QRectF, rg: Rang, st: Stil, s: float, verlauf, stift) -> None:
    dick, rand = st.dick * s, _rand(rg) * s
    k = r.adjusted(dick / 2 + rand, dick / 2, -dick / 2 - rand, -dick / 2)
    pfad = umriss(rg.form, k, s)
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
    if st.innen:
        d = 2.1 * s
        p.strokePath(umriss(rg.form, k.adjusted(d * 1.5, d, -d * 1.5, -d), s), stift(verlauf(st.innen, st.innen), 0.7 * s))
    if st.ecken:                                         # nur die Ecken des Rahmens kräftig nachziehen
        lx, ly = 5.2 * s, k.height() * 0.3
        ecken = QPainterPath()
        for x in (k.left() - dick, k.right() - lx):
            for y in (k.top() - dick, k.bottom() - ly):
                ecken.addRect(QRectF(x, y, lx + dick, ly + dick))
        p.save()
        p.setClipPath(ecken, Qt.ClipOperation.IntersectClip)
        p.strokePath(pfad, stift(verlauf(st.ecken, st.ecken), 1.3 * s))
        p.restore()
    if rg.form == "plakette":                            # die abgeschrägten Ecken sitzen als kleine Dreiecke daneben
        e, l, o, re, u = k.height() * 0.52 - 2.4 * s, r.left(), r.top(), r.right(), r.bottom()
        for z in (((l, o), (l + e, o), (l, o + e)), ((re, u), (re - e, u), (re, u - e))):
            p.fillPath(_vieleck(z), _a(rg.farbe, 235))
    if st.kante:                                         # Lichtkante oben
        rein = (k.height() * 0.52 if rg.form == "plakette" else 7 * s)
        links, rechts = k.left() + rein, k.right() - (3 * s if rg.form == "plakette" else rein)
        g = QLinearGradient(links, 0, rechts, 0)
        for x, a in ((0, 0), (0.3, st.kante), (0.8, 0)):
            g.setColorAt(x, QColor(255, 255, 255, a))
        p.setPen(QPen(QBrush(g), 1.0 * s))
        p.drawLine(QPointF(links, k.top()), QPointF(rechts, k.top()))
    for i, z in _streifen(rg, k, s):                     # nach außen schwächer
        p.fillPath(z, verlauf(255 if i == 1 else 140, 255 if i == 1 else 140))
