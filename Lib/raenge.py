"""Ränge der Crew im Chat-Overlay (1.1.88, Wunsch 23.12.: „die Farben signalisieren Level – je höher, desto krasser“).

Discord zeigt den Level-Rang nur als Namensfarbe. Der Hub liest diese Farbe exakt, also lässt sich der Rang daraus
ablesen. Keine Zahlen: angezeigt wird nur die grobe Stufe. Wer eine eigene Farbe trägt (Booster …), bekommt kein
Abzeichen – raten wäre schlimmer als nichts."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen

SERVER = "673720693208383489"        # nur hier bedeuten die Farben diese Ränge
NAH = 6                              # so weit darf jeder Farbkanal abweichen

# Farbe in Discord -> (Name im Abzeichen, Stufe 1 … 6, Farbe im Overlay, zweite Farbe für den Verlauf ab Stufe 5)
RAENGE = {"B57171": ("THUG", 1, "BE7E7E", ""), "A8356D": ("HUSTLER", 2, "CA4083", ""),
          "35B29A": ("SOLDIER", 2, "3ABFA6", ""), "D5DE84": ("TRIGGER", 3, "D5DE84", ""),
          "228DFA": ("ENFORCER", 3, "3E9DFF", ""), "00FFD6": ("FIXER", 3, "00FFD6", ""),
          "00FF20": ("ENEMY", 4, "22F53E", ""), "E91E63": ("ENEMY", 4, "F5336F", ""),
          "A5BE7F": ("CALLER", 4, "B2CC8B", ""), "FF00A0": ("BOSS", 5, "FF2BB0", "B44DFF"),
          "FFA000": ("KINGPIN", 5, "FFA31A", "FF4D2E"), "FFFA00": ("WANTED", 6, "FFF43A", "FF3B3B")}


def rang(farbe: str):
    """"RRGGBB" aus Discord -> (Name, Stufe, Farbe, zweite Farbe) oder None."""
    if len(farbe or "") != 6:
        return None
    if farbe.upper() in RAENGE:
        return RAENGE[farbe.upper()]
    k = [int(farbe[i:i + 2], 16) for i in (0, 2, 4)]
    for f, r in RAENGE.items():
        if all(abs(int(f[i:i + 2], 16) - v) <= NAH for i, v in zip((0, 2, 4), k)):
            return r
    return None


def sterne(stufe: int) -> int:
    return {5: 1, 6: 2}.get(stufe, 0)


def schrift_farbe(r) -> str:
    """Im Abzeichen ab Stufe 5 fast weiß mit einem Hauch der Rangfarbe – sonst geht die Schrift im Schein unter."""
    if r[1] < 5:
        return r[2]
    c = QColor("#" + r[2])
    return "".join(f"{round(k + (255 - k) * 0.72):02X}" for k in (c.red(), c.green(), c.blue()))


def breite(r, fm, s: float) -> float:
    rand = 0 if r[1] == 1 else 12 * s
    return fm.horizontalAdvance(r[0]) + rand + sterne(r[1]) * (fm.ascent() * 0.82 + 3 * s)


def _stern(x: float, y: float, rad: float) -> QPainterPath:
    p = QPainterPath()
    for i in range(10):
        w, q = -math.pi / 2 + i * math.pi / 5, rad if i % 2 == 0 else rad * 0.44
        pt = QPointF(x + q * math.cos(w), y + q * math.sin(w))
        p.moveTo(pt) if i == 0 else p.lineTo(pt)
    p.closeSubpath()
    return p


def _a(f: str, a: int) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


def malen(p: QPainter, r: QRectF, rg, text, s: float, text_malen) -> None:
    """text = fertiges Stück Text (schon an seiner Stelle). Stufe 1 nur farbige Schrift, 2 zarter Rand, 3 klarer
    Rand, 4 satter Rand mit Füllung, 5/6 Verlaufsrahmen, Schein und Sterne."""
    name, stufe, f1, f2 = rg
    rund = r.height() / 2
    p.save()
    if stufe >= 2:
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, _a(f1, 255))
        g.setColorAt(1, _a(f2 or f1, 255))
        if stufe >= 5:                                   # weicher Schein nach außen
            p.setPen(Qt.PenStyle.NoPen)
            for d, a in ((4.5, 16), (3.0, 26), (1.6, 40)):
                sg = QLinearGradient(r.left(), 0, r.right(), 0)
                sg.setColorAt(0, _a(f1, a + 12 * (stufe - 5)))
                sg.setColorAt(1, _a(f2, a + 12 * (stufe - 5)))
                p.setBrush(QBrush(sg))
                p.drawRoundedRect(r.adjusted(-d * s, -d * s, d * s, d * s), rund + d * s, rund + d * s)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_a("0B1220", {2: 110, 3: 160}.get(stufe, 205)))
        p.drawRoundedRect(r, rund, rund)
        if stufe >= 4:
            fg = QLinearGradient(r.left(), 0, r.right(), 0)
            fg.setColorAt(0, _a(f1, 60))
            fg.setColorAt(1, _a(f2 or f1, 60 if f2 else 35))
            p.setBrush(QBrush(fg))
            p.drawRoundedRect(r, rund, rund)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setOpacity({2: 0.55, 3: 0.85}.get(stufe, 1.0))
        dick = {2: 1.0, 3: 1.1, 4: 1.3, 5: 1.6, 6: 1.8}[stufe] * s
        p.setPen(QPen(QBrush(g), dick))
        p.drawRoundedRect(r.adjusted(dick / 2, dick / 2, -dick / 2, -dick / 2), rund, rund)
        p.setOpacity(1.0)
    n = sterne(stufe)
    if n:
        rad = r.height() * 0.29
        for i in range(n):
            x = r.left() + 6 * s + rad if i == 0 else r.right() - 6 * s - rad
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_a(f1 if i == 0 else f2, 255))
            p.drawPath(_stern(x, r.center().y() + rad * 0.06, rad))
    p.restore()
    text_malen(p, text, s, 0.75)
