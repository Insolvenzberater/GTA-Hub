"""Ränge der Crew im Chat-Overlay (1.1.88, Wunsch 23.12.: „die Farben signalisieren Level – je höher, desto krasser“).

Discord zeigt den Level-Rang nur als Namensfarbe. Der Hub liest diese Farbe exakt, also lässt sich der Rang daraus
ablesen. Keine Zahlen, nur der Name der Rolle. Wer eine eigene Farbe trägt (Booster …), bekommt kein Abzeichen –
raten wäre schlimmer als nichts. 1.1.90: jeder Rang hat einen Rahmen, ab Public Enemy eine eigene Form.
1.1.92/93 (Wunsch 23.12.: „an der Pille sehen, welcher höher ist“, „Soldier sieht unclean aus“): Thug ist eine
zerbrochene Platte, Hustler eine heile, dann je Rang ein Streifen mehr (1, 2, 3, dazu doppelter Rahmen), bei den
Schildern Streifen und Pfeilspitzen außen."""
import re
from typing import NamedTuple

from PySide6.QtCore import QRectF, Qt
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
    form: str = "platte"
    mehr: int = 0                    # Rangstreifen je Seite (Platte), Streifen (schräg) bzw. Pfeilspitzen (spitz)
    doppelt: bool = False            # zweiter Rahmen innen


RAENGE = {"B57171": Rang("THUG", "THUG", 1, "BE7E7E", form="bruch"),
          "A8356D": Rang("HUSTLER", "HUSTLER", 2, "CA4083"),
          "35B29A": Rang("SOLDIER", "SOLDIER", 2, "3ABFA6", mehr=1),
          "D5DE84": Rang("TRIGGER", "TRIGGER", 3, "D5DE84", mehr=2),
          "228DFA": Rang("ENFORCER", "ENFORCER", 3, "3E9DFF", mehr=3),
          "00FFD6": Rang("FACILITATOR", "FACILITATOR", 3, "00FFD6", mehr=3, doppelt=True),
          "00FF20": Rang("PUBLIC ENEMY", "ENEMY", 4, "22F53E", form="schraeg", mehr=1),
          "E91E63": Rang("PUBIC ENEMY", "ENEMY", 4, "F5336F", form="schraeg", mehr=2),
          "A5BE7F": Rang("SHOT CALLER", "CALLER", 4, "B2CC8B", form="spitz", mehr=2),
          "FF00A0": Rang("STREET BOSS", "BOSS", 5, "FF2BB0", "B44DFF", "banner"),
          "FFA000": Rang("KINGPIN", "KINGPIN", 5, "FFA31A", "FF4D2E", "krone"),
          "FFFA00": Rang("FIB MOST WANTED", "WANTED", 6, "FFF43A", "FF3B3B", "schwingen")}
SEITE = {"bruch": 12, "platte": 7, "schraeg": 9, "spitz": 10, "banner": 12, "krone": 11, "schwingen": 16}   # Platz links/rechts vom Text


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
    return 0.0 if r.form == "platte" else 4.2 * r.mehr


STREIFEN, SCHRITT = 2.7, 4.5         # Breite eines Rangstreifens, Abstand zum nächsten


def _streifen_platz(r: Rang) -> float:
    return SCHRITT * r.mehr + 1.0 if r.form == "platte" and r.mehr else 0.0


def breite(r: Rang, text: str, fm, s: float) -> float:
    return fm.horizontalAdvance(text) + 2 * (SEITE[r.form] + _rand(r) + _streifen_platz(r) + (3 if r.doppelt else 0)) * s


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
    e = 4.2 * s                                          # Platte: rechteckig mit schrägen Ecken
    p = _vieleck(((l + e, o), (re - e, o), (re, o + e), (re, u - e), (re - e, u), (l + e, u), (l, u - e), (l, o + e)))
    if form == "bruch":                                  # Ecke abgeschlagen, rechts ein Stück abgebrochen und verrutscht
        x = re - 8.5 * s
        riss = ((x + 3.4 * s, o - s), (x + 0.6 * s, o + 0.36 * h), (x + 2.8 * s, o + 0.52 * h), (x - 1.2 * s, u + s))
        gross = _vieleck(riss + ((l - s, u + s), (l - s, o - s)))
        rest = _vieleck(tuple((a + 1.9 * s, b) for a, b in riss) + ((re + 3 * s, u + s), (re + 3 * s, o - s)))
        ecke = _vieleck(((l - s, u - 0.62 * h), (l + 2.6 * s, u - 0.46 * h), (l + 3.6 * s, u - 0.2 * h), (l + 7.5 * s, u + s),
                         (l - s, u + s)))
        stueck = p.intersected(rest)
        stueck.translate(0.3 * s, 1.5 * s)
        p = p.intersected(gross).subtracted(ecke)
        p.addPath(stueck)
    return p


def _rangstreifen(rg: Rang, k: QRectF, s: float) -> list:
    """Gefüllte schräge Streifen innen an beiden Enden, gespiegelt: \\\\ NAME //"""
    z, luft, d = [], 2.9 * s, 2.6 * s
    o, u = k.top() + luft, k.bottom() - luft
    for i in range(rg.mehr if rg.form == "platte" else 0):
        a = (3.2 + (2.4 if rg.doppelt else 0) + i * SCHRITT) * s
        b = STREIFEN * s
        z.append(_vieleck(((k.left() + a, o), (k.left() + a + b, o), (k.left() + a + b + d, k.center().y()),
                           (k.left() + a + b, u), (k.left() + a, u), (k.left() + a + d, k.center().y()))))
        z.append(_vieleck(((k.right() - a, o), (k.right() - a - b, o), (k.right() - a - b - d, k.center().y()),
                           (k.right() - a - b, u), (k.right() - a, u), (k.right() - a - d, k.center().y()))))
    return z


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
    """text = fertiges Stück Text (schon an seiner Stelle). Stufe 1–3 immer klarerer Rand, 4 satter Rand mit Füllung,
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
    if stufe >= 5:                                       # weicher Schein nach außen
        for d, a in ((9.0, 16), (6.0, 26), (3.2, 40)):
            a += 12 * (stufe - 5)
            p.strokePath(pfad, stift(verlauf(a, a), d * s))
    p.fillPath(pfad, _a("0B1220", {1: 130, 2: 160, 3: 180}.get(stufe, 205)))
    if stufe <= 3:                                       # Metall-Schimmer: oben heller
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, _a(f1, {1: 34, 2: 58, 3: 72}[stufe]))
        g.setColorAt(1, _a(f1, 10))
        p.fillPath(pfad, QBrush(g))
    if stufe >= 4:
        p.fillPath(pfad, verlauf(60, 60 if rg.farbe2 else 35))
    p.setOpacity({1: 0.75, 2: 0.85, 3: 0.95}.get(stufe, 1.0))
    p.strokePath(pfad, stift(verlauf(255, 255), dick))
    for z in _rangstreifen(rg, k, s):
        p.fillPath(z, verlauf(255, 255))
    for z in _beiwerk(rg, k, s):
        st = stift(verlauf(190, 190), 1.2 * s)
        st.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.strokePath(z, st)
    if rg.doppelt:
        d = 2.2 * s
        p.setOpacity(0.6)
        p.strokePath(umriss("platte", k.adjusted(d, d, -d, -d), s), stift(verlauf(255, 255), 0.8 * s))
    p.restore()
    text_malen(p, text, s, 0.75)
