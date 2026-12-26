"""Ränge der Crew im Chat-Overlay (1.1.88, Wunsch 23.12.: „die Farben signalisieren Level – je höher, desto krasser“).

Discord zeigt den Level-Rang nur als Namensfarbe. Der Hub liest diese Farbe exakt, also lässt sich der Rang daraus
ablesen. Wer eine eigene Farbe trägt (Booster …), bekommt kein Abzeichen –
raten wäre schlimmer als nichts. 1.1.90: jeder Rang hat einen Rahmen, ab Public Enemy eine eigene Form.
1.1.100 (Wunsch 23.12.: „probier mal einfach lv 5 und lv 10 dranzuschreiben“): hinter dem Namen steht das Level, ab dem
es die Rolle gibt – so ist die Reihenfolge klar, ohne dass die Form sie erklären muss. Dazu die ruhigen Abzeichen aus
1.1.90, Thug am kleinsten. Wird es eng, bleibt nur das Level stehen."""
import re
from typing import NamedTuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

SERVER = "673720693208383489"        # nur hier bedeuten die Farben diese Ränge
NAH = 2                              # so weit darf jeder Farbkanal abweichen. Eng: Namen mit Farbverlauf misst der Hub
                                     # nur im Schnitt, so ein Mischwert soll nie zufällig wie ein Rang aussehen


class Rang(NamedTuple):
    name: str                        # wie in Discord
    lv: int                          # ab diesem Level gibt es die Rolle (aus der Rollenliste in Discord)
    stufe: int                       # 0 (Neuling) … 6: wie auffällig
    farbe: str                       # im Overlay
    farbe2: str = ""                 # zweite Farbe für den Verlauf ab Stufe 5
    form: str = "pille"


RAENGE = {"B57171": Rang("THUG", 5, 1, "BE7E7E"),
          "A8356D": Rang("HUSTLER", 10, 2, "CA4083"),
          "35B29A": Rang("SOLDIER", 20, 2, "3ABFA6"),
          "D5DE84": Rang("TRIGGER", 30, 3, "D5DE84"),
          "228DFA": Rang("ENFORCER", 40, 3, "3E9DFF"),
          "00FFD6": Rang("FACILITATOR", 50, 3, "00FFD6"),
          "00FF20": Rang("PUBLIC ENEMY", 60, 4, "22F53E", form="schraeg"),
          "E91E63": Rang("PUBIC ENEMY", 69, 4, "F5336F", form="schraeg"),
          "A5BE7F": Rang("SHOT CALLER", 70, 4, "B2CC8B", form="spitz"),
          "FF00A0": Rang("STREET BOSS", 80, 5, "FF2BB0", "B44DFF", "banner"),
          "FFA000": Rang("KINGPIN", 90, 5, "FFA31A", "FF4D2E", "krone"),
          "FFFA00": Rang("FIB MOST WANTED", 100, 6, "FFF43A", "FF3B3B", "schwingen")}
# 1.3.8 (Wunsch 26.12.): Die erste Rolle gibt es ab Level 5. Wer sicher gar keine Rollenfarbe hat, ist neu dabei.
NEULING = Rang("NEULING", 1, 0, "9AA5B4")
SEITE = {"pille": 6, "schraeg": 9, "spitz": 10, "banner": 12, "krone": 11, "schwingen": 16}   # Platz links/rechts vom Text


GROESSE = 0.84
DEZENT = 0.75                        # Rahmen, Füllung und Schein treten zurück, die Schrift bleibt voll


def groesse(r: Rang) -> float:
    """Wunsch 23.12.: Die Namen sind die Hauptsache, das Abzeichen ist nur Info – klein, aber lesbar.
    Neuling und Thug am kleinsten."""
    return GROESSE * {1: 0.9, 5: 0.95}.get(r.lv, 1.0)


def seite(r: Rang) -> float:
    return SEITE[r.form]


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


def _hell(f: str) -> str:
    c = QColor("#" + f)
    return "".join(f"{round(k + (255 - k) * 0.72):02X}" for k in (c.red(), c.green(), c.blue()))


def schrift_farbe(r: Rang) -> str:
    """Im Abzeichen ab Stufe 5 fast weiß mit einem Hauch der Rangfarbe – sonst geht die Schrift im Schein unter."""
    if r.stufe < 5:
        return r.farbe
    return _hell(r.farbe)


def level_farbe(r: Rang) -> str:
    """Das Level steht heller hinter dem Namen."""
    return _hell(r.farbe)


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


def _a(f: str, a: int) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


def malen(p: QPainter, r: QRectF, rg: Rang, texte, s: float, text_malen) -> None:
    """texte = fertige Stücke Text (schon an ihrer Stelle). Stufe 1–3 immer klarerer Rand, 4 satter Rand mit Füllung,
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
    dick = {0: 0.9, 1: 1.0, 2: 1.0, 3: 1.1, 4: 1.3, 5: 1.5, 6: 1.7}[stufe] * s
    pfad = umriss(rg.form, r.adjusted(dick / 2, dick / 2, -dick / 2, -dick / 2), s)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if stufe >= 5:                                       # weicher Schein nach außen
        for d, a in ((9.0, 16), (6.0, 26), (3.2, 40)):
            a = round((a + 12 * (stufe - 5)) * DEZENT * 0.7)
            p.strokePath(pfad, stift(verlauf(a, a), d * s))
    p.fillPath(pfad, _a("0B1220", {0: 70, 1: 90, 2: 110, 3: 160}.get(stufe, 205)))
    if stufe >= 4:
        p.fillPath(pfad, verlauf(round(60 * DEZENT), round((60 if rg.farbe2 else 35) * DEZENT)))
    p.setOpacity({0: 0.32, 1: 0.45, 2: 0.55, 3: 0.85}.get(stufe, 1.0) * DEZENT)
    p.strokePath(pfad, stift(verlauf(255, 255), dick))
    p.restore()
    for x in texte:
        text_malen(p, x, s, 0.75)
