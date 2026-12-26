"""1.1.0 (Wunsch 20.12.): gemeinsame Bausteine der Hub-Oberfläche – alles im Stil der Karte „Töne & Bilder“:
dunkles Glas, feine Ränder, Verlaufsrahmen Türkis → Blau bei Hover/Aktiv, weiche Animationen.

- Knopf:     abgerundeter Knopf (ersetzt die eckigen Text-Flächen), mit Hover
- Karte:     Glas-Fläche für einen Bereich (Titel + Symbol), optional klickbar mit ›
- Kachel:    klickbare Karte mit Vorschau-Werten (öffnet einen Bereich)
- Schalter:  An/Aus-Schalter
- Taste:     Tastenkappe (Hotkeys)
- Navigation: Seitenleiste mit Symbol, aktivem Eintrag und leisen Aktivitätspunkten
"""
import math

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QGradient, QLinearGradient, QPainter, QPainterPath,
                           QRadialGradient,
                           QPen)
from PySide6.QtWidgets import QLineEdit, QWidget

from .ui import F, Text, schrift
from .ui import A, MODERN                         # 1.1.29: Nachtgrün und Blau teilen den modernen Stil

TUERKIS, BLAU = QColor("#22D3EE"), QColor("#3B82F6")
from .ui import AKZENT_WAHL as _AW
if _AW == "nacht":                                    # 1.1.34: Mint -> Türkis wie Logo und Konto-Karte
    TUERKIS, BLAU = QColor("#6EE7A0"), QColor("#22D3EE")

# 1.1.8 (Wunsch 21.12.): alle Karten im Look der Konto-Karte – Glas mit Verlauf und Verlaufsrahmen.
# Zwei Farbwelten: „gruen“ (Nachtgrün, wie die Konto-Karte) und „blau“ (Türkis → Blau, wie die Töne-Karte).
THEMEN = {
    "gruen": dict(r1="6EE7A0", r2="22D3EE", f1=(26, 38, 35), f2=(14, 18, 23), knopf1="6EE7A0", knopf2="22D3EE"),
    # 1.1.29: Blau im modernen Stil – Nachtblau-Glas, Türkis -> Blau wie die Töne-Karte
    "blau": dict(r1="22D3EE", r2="3B82F6", f1=(20, 30, 50), f2=(4, 7, 14), knopf1="22D3EE", knopf2="3B82F6",
                 rahmen=(240, 190, 255, 225), rahmen_breite=1.6),
    # Nachtgrün v2: tiefere Fläche, kräftigerer Rahmen, feiner Glanz oben – auf fast schwarzem Grund (ui.py)
    # 1.1.34: Nachtgrün = genau der Look der Konto-Karte (Mint -> Türkis, graphitgrünes Glas) auf allen Kacheln
    "nacht": dict(r1="6EE7A0", r2="22D3EE", f1=(26, 38, 35), f2=(14, 18, 23), knopf1="6EE7A0", knopf2="22D3EE",
                  rahmen=(225, 205, 255, 235), rahmen_breite=1.6),
    # 1.1.83: Konto-Karten im blauen Thema – Rand wie bei „gruen“ leise, nur das angemeldete Konto leuchtet
    "konto_blau": dict(r1="22D3EE", r2="3B82F6", f1=(24, 36, 60), f2=(9, 13, 24), knopf1="22D3EE", knopf2="3B82F6"),
}


from .ui import AKZENT_WAHL as THEMA          # 1.1.8: blau (Standard) | gruen | nacht


def thema(name=None) -> dict:
    return THEMEN[name or THEMA]


def qf(hexfarbe, alpha: int = 255) -> QColor:
    c = QColor(hexfarbe if isinstance(hexfarbe, QColor) else "#" + str(hexfarbe).lstrip("#"))
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def heller(c: QColor, f: float) -> QColor:
    """f > 0 heller, f < 0 dunkler (Anteil 0..1)."""
    if f >= 0:
        return QColor(int(c.red() + (255 - c.red()) * f), int(c.green() + (255 - c.green()) * f),
                      int(c.blue() + (255 - c.blue()) * f), c.alpha())
    f = -f
    return QColor(int(c.red() * (1 - f)), int(c.green() * (1 - f)), int(c.blue() * (1 - f)), c.alpha())


# 1.1.34 (Wunsch 21.12.): der Verlaufsrand der Konto-Karte auf ALLEN Kacheln – aber als ein Farbfeld über das ganze
# Fenster statt je Kachel. Jede Kachel zeigt den Ausschnitt an ihrer Stelle; wo zwei Kacheln sich gegenüberliegen,
# haben ihre Ränder dieselbe Farbe (vorher traf Grün auf Türkis, darum waren die Ränder einfarbig geworden).
# Der Verlauf läuft schräg Mint -> Türkis und gespiegelt wieder zurück (eine Welle ≈ eine große Kachel).
def rahmen_paar(name=None):
    """Die beiden Randfarben: Konto-Karten immer Mint -> Türkis, sonst nach Thema."""
    th = THEMEN.get(name or THEMA) or THEMEN["gruen"]
    return th["r1"], th["r2"]


def feld_rahmen(feld: QPointF, fenster, alpha: int, name=None) -> QBrush:
    """Randfarbe aus dem Fenster-Farbfeld. feld = Lage der Kachel im Fenster, fenster = (Breite, Höhe)."""
    c1, c2 = rahmen_paar(name)
    fw, fh = fenster
    welle = max(380.0, 0.32 * (fw + fh))                     # x+y-Strecke von Mint bis Türkis
    x0, y0 = 0.14 * fw - feld.x(), 0.13 * fh - feld.y()      # Anker: oben links im Inhalt
    g = QLinearGradient(x0, y0, x0 + welle / 2, y0 + welle / 2)
    g.setSpread(QGradient.Spread.ReflectSpread)
    g.setColorAt(0, qf(c1, alpha))
    g.setColorAt(1, qf(c2, alpha))
    return QBrush(g)


def fenster_lage(w: QWidget):
    """(Lage im Fenster, (Breite, Höhe) des Fensters) – für feld_rahmen."""
    f = w.window()
    return QPointF(w.mapTo(f, QPoint(0, 0))), (float(f.width()), float(f.height()))


# 1.1.34: klare Windows-Symbole (Segoe Fluent Icons, auf Windows 10 Segoe MDL2 Assets) statt bunter Emojis –
# einheitlich in einer Farbe, wirken nicht mehr wie „KI-Blasen“. Fehlt ein Zeichen, bleibt das Emoji.
SYMBOLE = {
    "⬅": "\uE72B",
    "💬": "\uE8BD", "⌨️": "\uE765", "⌨": "\uE765", "🚗": "\uE804", "⚡": "\uE945", "🛠️": "\uEC7A", "🛠": "\uEC7A",
    "⚙️": "\uE713", "⚙": "\uE713", "🎮": "\uE7FC", "👏": "\uE8E1", "👍": "\uE8E1", "🗺️": "\uE81E", "🗺": "\uE81E",
    "📞": "\uE717", "🅿️": "\uE80F", "🅿": "\uE80F", "💸": "\uE825", "💰": "\uE719", "🧑‍💼": "\uE716",
    "✋": "\uE815", "🏟️": "\uECAD", "🏟": "\uECAD", "🛡️": "\uEA18", "🛡": "\uEA18", "🖥️": "\uE7F4", "🖥": "\uE7F4",
    "🧾": "\uE71D", "🧩": "\uEA86", "🎛️": "\uE9E9", "🎛": "\uE9E9", "📁": "\uE8B7", "📂": "\uE838",
    "🔔": "\uEA8F", "🔕": "\uE7ED", "🔑": "\uE8D7", "⏳": "\uE823", "⌛": "\uE823", "✨": "\uF4A5", "🔍": "\uE721",
    "📌": "\uE718", "🔊": "\uE767", "🔇": "\uE74F", "⏱️": "\uE916", "⏱": "\uE916", "🚧": "\uE90F",
    "✂": "\uE8C6", "✂️": "\uE8C6", "⏻": "\uE7E8", "⬇": "\uE896", "⬇️": "\uE896", "🗑": "\uE74D", "🗑️": "\uE74D",
    "✎": "\uE70F", "✏️": "\uE70F", "⚠": "\uE7BA", "⚠️": "\uE7BA", "↺": "\uE72C", "↻": "\uE72C", "🔄": "\uE72C",
    "📱": "\uE8EA", "⏹️": "\uE71A", "⏹": "\uE71A", "🌐": "\uE774", "🔥": "\uECAD", "▶": "\uE768", "▸": "\uE768",
    "■": "\uE71A", "⏸": "\uE769", "✕": "\uE711", "✓": "\uE73E", "＋": "\uE710", "+": "\uE710", "☁": "\uE753",
    "🎵": "\uE8D6", "🖼️": "\uEB9F", "🖼": "\uEB9F", "📋": "\uF0E3", "🔗": "\uE71B", "👤": "\uE77B", "👥": "\uE716",
    "💡": "\uEA80", "❄": "\uE9CA", "🌙": "\uE708", "🖱": "\uE962", "🖱️": "\uE962",
}
_SYM_SCHLUESSEL = sorted(SYMBOLE, key=len, reverse=True)
_SYM_FAMILIE = None
_SYM_DA = {}


def symbol_familie() -> str:
    global _SYM_FAMILIE
    if _SYM_FAMILIE is None:
        from PySide6.QtGui import QFontDatabase
        fam = set(QFontDatabase.families())
        _SYM_FAMILIE = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fam), "")
    return _SYM_FAMILIE


def symbol_schrift(px: float) -> QFont:
    f = QFont(symbol_familie())
    f.setPixelSize(max(6, int(round(px))))
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def glyphe(sym: str) -> str:
    """Windows-Symbol für ein Emoji – "" wenn es keins gibt (dann malt der Aufrufer das Emoji wie bisher)."""
    if not sym:
        return ""
    g = SYMBOLE.get(sym) or SYMBOLE.get(sym.replace("\ufe0f", ""))
    if not g or not symbol_familie():
        return ""
    da = _SYM_DA.get(g)
    if da is None:
        da = _SYM_DA[g] = QFontMetricsF(symbol_schrift(16)).inFontUcs4(ord(g))
    return g if da else ""


def symbol_abtrennen(text: str):
    """„💸  Einmal“ -> (Windows-Symbol, „Einmal“); ohne bekanntes Symbol vorn -> ("", text)."""
    if text and ord(text[0]) > 0x2000 or text[:1] == "+":
        for k in _SYM_SCHLUESSEL:
            if text.startswith(k):
                rest = text[len(k):]
                if k == "+" and rest[:1] not in ("", " "):
                    break
                g = glyphe(k)
                return (g, rest.strip()) if g else ("", text)
    return "", text


def symbol_malen(p: QPainter, r: QRectF, sym: str, px: float, farbe, emoji_gr: float = 10.5) -> None:
    """Symbol mittig in r: Windows-Symbol in farbe (QColor oder Verlauf), sonst das Emoji.
    sym darf das Emoji oder schon das Windows-Zeichen sein (Bereich U+E000–U+F8FF)."""
    g = sym if len(sym) == 1 and 0xE000 <= ord(sym) <= 0xF8FF and symbol_familie() else glyphe(sym)
    if g:
        p.setFont(symbol_schrift(px))
        p.setPen(QPen(farbe if isinstance(farbe, QBrush) else QBrush(farbe), 1))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), g)
    else:
        p.setFont(schrift(emoji_gr))
        p.setPen(QColor("#FFFFFF"))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), sym)


def paar_verlauf(r: QRectF, a1: int = 255, a2: int = 255, name=None, quer: bool = False) -> QBrush:
    """Mint -> Türkis (bzw. Türkis -> Blau) über r: schräg oder quer."""
    c1, c2 = rahmen_paar(name)
    g = QLinearGradient(r.topLeft(), r.topRight() if quer else r.bottomRight())
    g.setColorAt(0, qf(c1, a1))
    g.setColorAt(1, qf(c2, a2))
    return QBrush(g)


def verlauf_rahmen(r: QRectF, a1: int = 220, a2: int = 160, name=None, einfarbig: bool = False) -> QBrush:
    th = thema(name)
    if einfarbig and (name or THEMA) in ("nacht", "blau"):   # 1.1.22: Kacheln nebeneinander – eine Farbe, kein Verlauf
        return QBrush(qf(_rahmen_farbe(), int((a1 + a2) / 2 * 0.78)))
    if (name or THEMA) in ("nacht", "blau"):          # 1.1.19: senkrecht – Nachbar-Kanten haben auf gleicher Höhe
        g = QLinearGradient(r.left(), r.top(), r.left(), r.bottom())   # dieselbe Farbe, nichts beißt sich
        g.setColorAt(0, qf(th["r1"], a1))
        g.setColorAt(1, qf(th["r2"], a2))
        return QBrush(g)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, qf(th["r1"], a1))
    g.setColorAt(1, qf(th["r2"], a2))
    return QBrush(g)


_NACHT_CACHE = {}


def _nacht_bild(w: int, h: int, hell: float, name=None):
    """1.1.14: Nachtgrün-Fläche pixelgenau in Gleitkomma gerechnet und auf 8 Bit mit unsichtbarem ±½-Stufen-Rauschen
    gerundet (Dithering) – so entstehen im Dunkeln keine Kreisringe. Wird je Größe einmal gerechnet und gemerkt."""
    key = (w, h, round(hell, 1), name or THEMA)
    img = _NACHT_CACHE.get(key)
    if img is not None:
        return img
    import numpy as np
    from PySide6.QtGui import QImage
    th = thema(name)
    c1 = np.array(th["f1"], dtype=np.float32) + np.array((6, 8, 7), dtype=np.float32) * hell
    c2 = np.array(th["f2"], dtype=np.float32)
    w, h = max(1, w), max(1, h)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    m = float(max(w, h))
    s = np.clip(np.hypot(xx - w * 0.12, yy + h * 0.08) / (m * 1.15), 0, 1)
    k = (1 - s) ** 2.2
    farbe = c2 + (c1 - c2) * k[..., None]
    s2 = np.clip(np.hypot(xx - w * 0.15, yy) / (m * 0.7), 0, 1)
    ga = (8 / 255) * (1 - s2) ** 2.5                 # leiser grüner Schein oben links, mit eingerechnet
    farbe = farbe * (1 - ga[..., None]) + np.array((110, 231, 160), dtype=np.float32) * ga[..., None]
    rng = np.random.default_rng(w * 7919 + h)
    farbe += (rng.random((h, w, 1), dtype=np.float32) + rng.random((h, w, 1), dtype=np.float32) - 1.0) * 0.6
    rgb = np.clip(np.rint(farbe), 0, 255).astype(np.uint8)
    roh = np.empty((h, w, 4), dtype=np.uint8)
    roh[..., :3] = rgb
    roh[..., 3] = 255
    img = QImage(roh.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    if len(_NACHT_CACHE) > 80:
        _NACHT_CACHE.clear()
    _NACHT_CACHE[key] = img
    return img


# 1.1.29 (Wunsch 21.12.): Nachtgrün – große Kacheln einfarbig statt Verlauf (der Verlauf hatte gestört).
# Verlauf bleibt nur bei der GTA-Box (verlauf=True) und der Konto-/Profilkarte (eigenes Thema „gruen“).
# Machart wie früher der blaue Chat und die Töne-Karte: deckendes dunkles Glas in einem Ton, oben nur ein Hauch
# heller (senkrecht, gedithert – keine Stufen), dazu der feine scharfe Rand. Blau genau in den Tönen von damals.
FLACH = {"nacht": ((26, 38, 35), (14, 18, 23)), "blau": ((28, 34, 47), (13, 16, 24))}   # oben, unten
FLACH_SCHRAEG = {"nacht": 0.0, "blau": 1.0}         # 1.1.34: Nachtgrün schräg wie die Konto-Karte, Blau senkrecht


def glas_flaeche(r: QRectF, name=None, hell: float = 0.0, flach: bool = False) -> QBrush:
    if flach and (name or THEMA) in FLACH:
        from PySide6.QtGui import QTransform
        oben, unten = FLACH[name or THEMA]
        oben = tuple(min(255, c + 5 * hell) for c in oben)            # Hover: oben eine Spur heller
        br = QBrush(verlauf_bild(int(r.width() + 1.999), int(r.height() + 1.999), oben, unten,
                                 FLACH_SCHRAEG.get(name or THEMA, 1.0)))
        br.setTransform(QTransform.fromTranslate(r.left(), r.top()))
        return br
    th = thema(name)
    if th.get("glanz"):                               # Nachtgrün: stufenloser Verlauf als fertiges Bild (1.1.14)
        from PySide6.QtGui import QTransform
        br = QBrush(_nacht_bild(int(r.width() + 1.999), int(r.height() + 1.999), hell, name))
        br.setTransform(QTransform.fromTranslate(r.left(), r.top()))
        return br
    from PySide6.QtGui import QTransform              # 1.1.18: als gedithertes Bild – keine Schlieren mehr
    c1 = tuple(min(255, c + 10 * hell) for c in th["f1"])
    br = QBrush(verlauf_bild(int(r.width() + 1.999), int(r.height() + 1.999), c1, th["f2"]))
    br.setTransform(QTransform.fromTranslate(r.left(), r.top()))
    return br


_VERLAUF_CACHE = {}


_HG_CACHE = {}


def hintergrund_bild(w: int, h: int):
    """1.1.19: Hintergrund des Hubs – tiefes Nachtgrün, ultra glatt: zwei sehr weiche Lichtflecken (oben links
    grünlich, unten rechts tief petrol) auf fast schwarzem Grund, mit unsichtbarem Rauschen gegen Stufen."""
    w, h = max(1, int(w)), max(1, int(h))
    img = _HG_CACHE.get((w, h))
    if img is not None:
        return img
    import numpy as np
    from PySide6.QtGui import QImage
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    m = float(max(w, h))
    basis = np.array((2.0, 5.0, 4.0), np.float32)
    d1 = np.hypot((xx - w * 0.18) / m, (yy - h * 0.0) / m) / 0.75
    d2 = np.hypot((xx - w * 0.95) / m, (yy - h * 1.05) / m) / 0.65
    k1 = np.exp(-(d1 ** 2) * 2.2)
    k2 = np.exp(-(d2 ** 2) * 2.6)
    farbe = basis + np.array((7.0, 22.0, 15.0), np.float32) * k1[..., None] \
        + np.array((2.0, 13.0, 13.0), np.float32) * k2[..., None]
    rng = np.random.default_rng(w * 13 + h * 7)
    farbe += rng.random((h, w, 1), dtype=np.float32) + rng.random((h, w, 1), dtype=np.float32) - 1.0
    roh = np.empty((h, w, 4), np.uint8)
    roh[..., :3] = np.clip(np.rint(farbe), 0, 255).astype(np.uint8)
    roh[..., 3] = 255
    img = QImage(roh.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    _HG_CACHE.clear()
    _HG_CACHE[(w, h)] = img
    return img


def verlauf_bild(w: int, h: int, c1, c2, senkrecht: float = 0.0):
    """Schräger Verlauf (oben links -> unten rechts; senkrecht=1 -> oben -> unten) in Gleitkomma gerechnet und mit
    unsichtbarem Rauschen auf 8 Bit gerundet: dunkle Verläufe ohne Stufen/Schlieren. Je Größe einmal gerechnet."""
    w, h = max(1, int(w)), max(1, int(h))
    key = (w, h, tuple(round(c, 1) for c in c1), tuple(c2), senkrecht)
    img = _VERLAUF_CACHE.get(key)
    if img is not None:
        return img
    import numpy as np
    from PySide6.QtGui import QImage
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = (1.0 - senkrecht) * w, float(h)
    s = np.clip((xx * dx + yy * dy) / (dx * dx + dy * dy) if dx or dy else xx * 0, 0, 1)
    s = s * s * (3 - 2 * s)                                       # weich an beiden Enden
    a, b = np.array(c1, np.float32), np.array(c2, np.float32)
    farbe = a + (b - a) * s[..., None]
    rng = np.random.default_rng(w * 7919 + h * 31)
    farbe += rng.random((h, w, 1), dtype=np.float32) + rng.random((h, w, 1), dtype=np.float32) - 1.0
    roh = np.empty((h, w, 4), np.uint8)
    roh[..., :3] = np.clip(np.rint(farbe), 0, 255).astype(np.uint8)
    roh[..., 3] = 252
    img = QImage(roh.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    if len(_VERLAUF_CACHE) > 120:
        _VERLAUF_CACHE.clear()
    _VERLAUF_CACHE[key] = img
    return img


def glas(p: QPainter, r: QRectF, rund: float, hover: bool = False, aktiv: bool = False, akzent=None,
         name=None, verlauf: bool = False, feld=None) -> None:
    """1.1.8: Glas wie die Konto-Karte – Verlaufsfläche, Verlaufsrahmen (Hover/Aktiv kräftiger).
    1.1.34: feld = fenster_lage(widget) -> Rand aus dem Farbfeld über das ganze Fenster (Nachbarn passen zusammen)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glas_flaeche(r, name, 1.0 if hover else 0.0, flach=not verlauf and name is None))
    p.drawRoundedRect(r, rund, rund)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if aktiv and akzent is not None:
        p.setPen(QPen(qf(akzent, 220), 1.5))
    elif feld is not None and MODERN and name in (None, "gruen", "konto_blau"):
        ra = thema(name).get("rahmen", (115, 55, 165, 100))
        a = 250 if aktiv else (ra[2] + ra[3]) // 2 if hover else (ra[0] + ra[1]) // 2
        p.setPen(QPen(feld_rahmen(feld[0], feld[1], a, name), 1.6 if (aktiv or name is None) else 1.3))
    elif verlauf and MODERN:                          # Einzelstück (GTA-Box): Verlauf je Kachel wie die Konto-Karte
        ra = thema(name).get("rahmen", (115, 55, 165, 100))
        p.setPen(QPen(paar_verlauf(r, ra[2] if hover else ra[0], ra[3] if hover else ra[1], name),
                      thema(name).get("rahmen_breite", 1.2)))
    elif aktiv:
        p.setPen(QPen(verlauf_rahmen(r, 240, 190, name, not verlauf and name is None), 1.6))
    else:
        ra = thema(name).get("rahmen", (115, 55, 165, 100))
        p.setPen(QPen(verlauf_rahmen(r, ra[2] if hover else ra[0], ra[3] if hover else ra[1], name,
                                     not verlauf and name is None),
                      thema(name).get("rahmen_breite", 1.2)))      # 1.1.16: Nachtgrün mit dem Rand der Konto-Karte
    p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rund, rund)
    glanz_malen(p, r, rund, name)


_KORN = None


RAHMEN_FARBEN = {"gruen": "6EE7A0", "blau": "38BDF8", "tuerkis": "2DE6C8", "gruentuerkis": "3EE8C0", "petrol": "15EBC6"}
_RAHMEN = None


def _rahmen_farbe() -> str:
    """1.1.23: Farbe der einfarbigen Kachel-Ränder (hub.ini [Hub] Rahmen = gruen/blau/tuerkis, env HUB_RAHMEN)."""
    global _RAHMEN
    if _RAHMEN is None:
        import os
        w = os.environ.get("HUB_RAHMEN", "")
        if not w:
            try:
                from . import ini, pfade
                w = ini.lesen(pfade.daten("hub.ini"), "Hub", "Rahmen", "")
            except Exception:
                w = ""
        _RAHMEN = RAHMEN_FARBEN.get(w.strip().lower(), RAHMEN_FARBEN["petrol"])   # 1.1.26: Farben wie das Wunsch-Bild
        if THEMA == "blau":                           # 1.1.29: Blau hat immer den hellblauen Rand
            _RAHMEN = RAHMEN_FARBEN["blau"]
    return _RAHMEN


def _korn_staerke() -> float:
    """1.1.12: Körnung der Nachtgrün-Kacheln (hub.ini [Hub] Koernung, 0 = glatt (Standard seit 1.1.13), 1 = sandig)."""
    import os
    w = os.environ.get("HUB_KORN", "")
    if not w:
        try:
            from . import ini, pfade
            w = ini.lesen(pfade.daten("hub.ini"), "Hub", "Koernung", "0")
        except Exception:
            w = "0"
    try:
        return max(0.0, min(1.5, float(w)))
    except ValueError:
        return 1.0


KORN = _korn_staerke()


def _koernung():
    """Kachel 96×96 aus winzigem Hell/Dunkel-Rauschen (Dithering) – macht dunkle Verläufe stufenlos."""
    global _KORN
    if _KORN is None:
        import random
        from PySide6.QtGui import QImage, QPixmap
        img = QImage(96, 96, QImage.Format.Format_ARGB32_Premultiplied)
        rnd = random.Random(7)
        for y in range(96):
            for x in range(96):
                v = rnd.random()
                if v < 0.5:
                    a = int(rnd.random() * 9 * KORN)
                    img.setPixelColor(x, y, QColor(0, 0, 0, a))
                else:
                    a = int(rnd.random() * 6 * KORN)
                    img.setPixelColor(x, y, QColor(170, 255, 210, a))
        _KORN = QPixmap.fromImage(img)
    return _KORN


def glanz_malen(p: QPainter, r: QRectF, rund: float, name=None) -> None:
    """Nachtgrün: feiner heller Glanz an der Oberkante und ein leiser grüner Schein oben links."""
    if not thema(name).get("glanz"):
        return
    p.setPen(Qt.PenStyle.NoPen)
    if KORN > 0:
        p.setBrush(QBrush(_koernung()))               # feines Rauschen: bricht Farbstufen im Dunkeln auf
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1), rund, rund)
    lg = QLinearGradient(r.left(), 0, r.right(), 0)
    lg.setColorAt(0, QColor(255, 255, 255, 0))
    lg.setColorAt(0.3, QColor(200, 255, 225, 42))
    lg.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QBrush(lg), 1))
    p.drawLine(QPointF(r.left() + rund, r.top() + 1.2), QPointF(r.right() - rund, r.top() + 1.2))


def tafel_glas(p: QPainter, r: QRectF, rund: float = 16, rahmen: float = 1.6, feld=None) -> None:
    """Die große Glas-Tafel der Töne-Karte: dunkles Glas mit Verlaufsrahmen (1.1.34: aus dem Fenster-Farbfeld)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glas_flaeche(r, flach=True))
    p.drawRoundedRect(r, rund, rund)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if feld is not None and MODERN:
        p.setPen(QPen(feld_rahmen(feld[0], feld[1], 215), rahmen))
    else:
        p.setPen(QPen(verlauf_rahmen(r, 200, 140, einfarbig=True), rahmen))
    p.drawRoundedRect(r, rund, rund)
    glanz_malen(p, r, rund)


def zeile_malen(p: QPainter, r: QRectF, rund: float, hover: bool = False, gewaehlt=None) -> None:
    """Eine Zeile wie in der Töne-Karte: kaum sichtbar, Hover hellt auf, gewählt = in der Farbe getönt."""
    if gewaehlt is not None:
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, qf(gewaehlt, 70))
        g.setColorAt(1, qf(gewaehlt, 22))
        p.setBrush(QBrush(g))
        p.setPen(QPen(qf(gewaehlt, 210), 1.3))
    elif hover:
        p.setBrush(QColor(*A.RGB, 14) if MODERN else QColor(255, 255, 255, 16))
        p.setPen(QPen(QColor(*A.RGB, 60) if MODERN else QColor(255, 255, 255, 30), 1))
    else:
        p.setBrush(QColor(255, 255, 255, 7) if MODERN else QColor(255, 255, 255, 5))   # 1.1.34: kein schwarzes Loch
        p.setPen(QPen(QColor(255, 255, 255, 13), 1) if MODERN else Qt.PenStyle.NoPen)
    p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rund, rund)


def chevron_unten(p: QPainter, c: QPointF, gr: float, farbe: QColor, breite: float = 1.6) -> None:
    p.setPen(QPen(farbe, breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPolyline([QPointF(c.x() - gr * 0.7, c.y() - gr * 0.35), QPointF(c.x(), c.y() + gr * 0.35),
                    QPointF(c.x() + gr * 0.7, c.y() - gr * 0.35)])


def kappe_malen(p: QPainter, r: QRectF, text: str, gr: float = 10.0, aktiv: bool = True) -> None:
    """Flache Tastenkappe: matte Fläche, heller Rand, unten eine dunkle Kante."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawRoundedRect(r.adjusted(0, 2, 0, 2), 7, 7)
    if _AW == "nacht":
        p.setBrush(QColor(12, 26, 20) if aktiv else QColor(7, 14, 11))
    elif _AW == "blau":
        p.setBrush(QColor(14, 22, 38) if aktiv else QColor(8, 12, 22))
    else:
        p.setBrush(QColor(44, 50, 63) if aktiv else QColor(34, 38, 48))
    p.drawRoundedRect(r, 7, 7)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(*A.RGB, 70 if aktiv else 35) if MODERN
                  else QColor(255, 255, 255, 46 if aktiv else 24), 1))
    p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
    f = schrift(gr, 700)
    fm = QFontMetricsF(f)
    while fm.horizontalAdvance(text) > r.width() - 10 and gr > 7:
        gr -= 0.5
        f = schrift(gr, 700)
        fm = QFontMetricsF(f)
    p.setFont(f)
    p.setPen(QColor("#F2F5F8") if aktiv else QColor("#8C95A1"))
    p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), text)


def pfeil_rechts(p: QPainter, c: QPointF, gr: float, farbe: QColor, breite: float = 1.6) -> None:
    p.setPen(QPen(farbe, breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPolyline([QPointF(c.x() - gr * 0.35, c.y() - gr * 0.7), QPointF(c.x() + gr * 0.35, c.y()),
                    QPointF(c.x() - gr * 0.35, c.y() + gr * 0.7)])


class Knopf(Text):
    """Abgerundeter Knopf: Fläche in bg mit leichtem Verlauf, Hover hellt auf, gedrückt dunkelt ab.
    Gleiche Schnittstelle wie Text (setzen, farbe, geklickt) – so kann jede Seite ihn ohne Umbau nutzen."""

    def __init__(self, *a, rund: float = 9, **k):
        self._bg, self._hover, self._druck, self._rund = None, False, False, rund
        self._ikon, self._ikon_text = "", ""
        super().__init__(*a, **k)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def farbe(self, fg, bg=None) -> None:
        if bg is None:                                    # nur die Schriftfarbe ändern: Fläche bleibt
            bg = self._bg
        key = (fg, bg)
        if key == self._farbe:
            return
        self._farbe = key
        self._bg = bg
        self.setStyleSheet(f"color: #{fg}; background: transparent;")
        self.update()

    def setzen(self, text: str) -> None:
        """1.1.34: ein Emoji vorn wird zum klaren Windows-Symbol (selbst gemalt, Text daneben)."""
        if text == self._roh:
            return
        self._ikon, self._ikon_text = symbol_abtrennen(text) if MODERN else ("", text)
        super().setzen(text)
        if self._ikon:
            self.update()

    def _ikon_malen(self, p: QPainter) -> None:
        f = self.font()
        fm = QFontMetricsF(f)
        px = max(12.0, round(fm.ascent() * 1.0))
        luecke = round(px * 0.5) if self._ikon_text else 0
        rand = 6.0
        rechts = 26.0 if getattr(self, "pfeil", False) else 0.0
        frei = self.width() - 2 * rand - rechts - px - luecke
        text = fm.elidedText(self._ikon_text, Qt.TextElideMode.ElideRight, max(0.0, frei)) if self._ikon_text else ""
        tw = fm.horizontalAdvance(text)
        breite = px + luecke + tw
        al = self.alignment()
        if al & Qt.AlignmentFlag.AlignHCenter:
            x0 = (self.width() - rechts - breite) / 2
        elif al & Qt.AlignmentFlag.AlignRight:
            x0 = self.width() - rand - breite
        else:
            x0 = rand
        h = self.height()
        fg = qf(self._farbe[0] if self._farbe else F.TEXT)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        symbol_malen(p, QRectF(x0 - 2, 0, px + 4, h), self._ikon, px, qf(fg, min(255, int(fg.alpha() * 0.92))))
        if text:
            p.setFont(f)
            p.setPen(fg)
            p.drawText(QRectF(x0 + px + luecke, 0, tw + 4, h),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:
        self._hover = self._druck = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e) -> None:
        self._druck = True
        self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        self._druck = False
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, e) -> None:
        if self._bg:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            rund = min(self._rund, r.height() / 2)
            c = qf(self._bg)
            aus = self._farbe and self._farbe[0] in (F.AUS, F.LEISE)          # ausgegraut: kein Hover
            hv = self._hover and not aus
            if (c.hsvSaturation() < 80 or c.value() < 30) and MODERN:
                # 1.1.34: ruhige Fläche – ein Hauch heller als die Kachel, feiner heller Rand; Hover: Rand im Verlauf
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 5 if aus else 9 if self._druck else 15 if hv else 8))
                p.drawRoundedRect(r, rund, rund)
                p.setBrush(Qt.BrushStyle.NoBrush)
                if hv:
                    p.setPen(QPen(paar_verlauf(r, 230, 230, quer=True), 1.3))
                else:
                    p.setPen(QPen(QColor(255, 255, 255, 12 if aus else 26), 1))
                p.drawRoundedRect(r, rund, rund)
            elif c.hsvSaturation() < 70:                    # grau: matte helle Fläche, je heller die Farbe, desto mehr
                a = max(4, min(34, (c.value() - 20) * 0.38))
                if aus:
                    a = min(a, 6)
                elif self._druck:
                    a *= 0.6
                elif hv:
                    a += 8
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, int(a)))
                p.drawRoundedRect(r, rund, rund)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(255, 255, 255, int((12 if aus else 34 if getattr(self, "pfeil", False) else 20)
                                                        + a * (0.9 if hv else 0.5))), 1))
                p.drawRoundedRect(r, rund, rund)
            else:                                         # Farbe: getönt wie der gewählte Ton in der Töne-Karte
                b = heller(c, 0.28)
                a1, a2 = (150, 70) if self._druck else (125, 62) if hv else (100, 48)
                gewaehlt = MODERN and c.value() < 70 and c.hsvSaturation() >= 110
                gewaehlt = gewaehlt or (MODERN and getattr(self, "edel", False))   # 1.1.24: Aktions-Knöpfe edel
                if MODERN and not getattr(self, "kraeftig", False):   # 1.1.25: alle farbigen Knöpfe clean
                    gewaehlt = True
                farbton = c.hsvHue()
                # „gruen“ = in der Akzentfarbe des Themas (Nachtgrün: Grün/Türkis, Blau: Himmelblau bis Blau)
                gruen = getattr(self, "edel", False) or (180 <= farbton <= 240 if THEMA == "blau"
                                                         else 85 <= farbton <= 175)
                if getattr(self, "kraeftig", False):          # 1.1.12: satt statt getönt (z. B. GTA schließen)
                    b = c
                    a1, a2 = (200, 160) if self._druck else (255, 215) if hv else (235, 185)
                if aus:
                    a1, a2 = 40, 20
                if getattr(self, "scharf", False) or gewaehlt:  # 1.1.18: dunkle Fläche, scharfer Rand (wie Versions-Plakette)
                    rc = qf("F87171") if getattr(self, "scharf", False) else qf(A.H1 if THEMA != "blau" else "38BDF8") if gruen \
                        else QColor.fromHsv(farbton, 150, 240)
                    fl = QLinearGradient(r.topLeft(), r.bottomLeft())
                    if getattr(self, "scharf", False):
                        fl.setColorAt(0, QColor(46, 12, 16, 255) if hv else QColor(30, 8, 11, 255))
                        fl.setColorAt(1, QColor(22, 5, 8, 255) if hv else QColor(14, 4, 6, 255))
                    elif not gruen:                            # andere Farbtöne: dieselbe Machart in ihrer Farbe
                        fl.setColorAt(0, QColor.fromHsv(farbton, 200, 58 if hv else 44))
                        fl.setColorAt(1, QColor.fromHsv(farbton, 200, 30 if hv else 22))
                    else:
                        fl.setColorAt(0, QColor(*(A.WAHL_H if hv else A.WAHL)[0], 255))
                        fl.setColorAt(1, QColor(*(A.WAHL_H if hv else A.WAHL)[1], 255))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QBrush(fl))
                    p.drawRoundedRect(r, rund, rund)
                    if not aus:                               # feiner Schein innen an der Oberkante
                        gl = QLinearGradient(r.topLeft(), r.bottomLeft())
                        gl.setColorAt(0, qf(rc, 40 if hv else 26))
                        gl.setColorAt(0.5, qf(rc, 0))
                        p.setBrush(QBrush(gl))
                        p.drawRoundedRect(r, rund, rund)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    if gruen and not getattr(self, "scharf", False):   # 1.1.34: Rand im Verlauf wie die Kacheln
                        a = 90 if aus else 255 if hv else 220
                        p.setPen(QPen(paar_verlauf(r, a, a, quer=True), 1.3))
                    else:
                        p.setPen(QPen(qf(rc, 90 if aus else 255 if hv else 215), 1.2))
                    p.drawRoundedRect(r, rund, rund)
                    if getattr(self, "pfeil", False):
                        chevron_unten(p, QPointF(self.width() - 18, self.height() / 2), 5, QColor(220, 228, 236, 200))
                    if self._ikon:
                        self._ikon_malen(p)
                        p.end()
                        return
                    p.end()
                    super().paintEvent(e)
                    return
                if hv and MODERN and not self._druck:   # 1.1.23: Hover markant – heller, Schein, heller Rand
                    a1, a2 = min(255, a1 + 55), min(255, a2 + 55)
                g = QLinearGradient(r.topLeft(), r.topRight())
                g.setColorAt(0, qf(b, a1))
                g.setColorAt(1, qf(b, a2))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawRoundedRect(r, rund, rund)
                if hv and MODERN:
                    gl = QLinearGradient(r.topLeft(), r.bottomLeft())
                    gl.setColorAt(0, QColor(255, 255, 255, 34))
                    gl.setColorAt(0.55, QColor(255, 255, 255, 0))
                    p.setBrush(QBrush(gl))
                    p.drawRoundedRect(r, rund, rund)
                p.setBrush(Qt.BrushStyle.NoBrush)
                if hv and MODERN:
                    p.setPen(QPen(qf(heller(c, 0.8), 255), 1.6))
                else:
                    p.setPen(QPen(qf(heller(c, 0.45), 120 if aus else 225 if hv else 190), 1.2))
                p.drawRoundedRect(r, rund, rund)
            if getattr(self, "pfeil", False):            # Auswahlfeld: kleiner Pfeil nach unten
                chevron_unten(p, QPointF(self.width() - 18, self.height() / 2), 5, QColor(220, 228, 236, 200))
            if self._ikon:
                self._ikon_malen(p)
                p.end()
                return
            p.end()
        elif self._ikon:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._ikon_malen(p)
            p.end()
            return
        super().paintEvent(e)


class Karte(QWidget):
    """Glas-Fläche für einen Bereich. titel/symbol optional (oben links), klickbar = Hover + › rechts oben."""
    geklickt = Signal()

    def __init__(self, eltern, x, y, w, h, titel: str = "", symbol: str = "", akzent=None, klickbar: bool = False,
                 rund: float = 14):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.titel, self.symbol, self.akzent, self.klickbar, self.rund = titel, symbol, akzent, klickbar, rund
        self.thema = None                                  # None = Hub-Thema, sonst „gruen“/„blau“ fest
        self.verlauf = False                               # 1.1.22: Verlaufsrand nur für Einzelstücke (GTA-Box)
        self.rechts = ""                                   # kleiner Text rechts im Kopf (z. B. „läuft“)
        self.rechts_farbe = F.GEDIMMT
        self.aktiv = False
        self._hover = False
        if klickbar:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def kopf_hoehe(self) -> int:
        return 44 if self.titel else 0

    def setzen(self, titel=None, rechts=None, rechts_farbe=None, aktiv=None) -> None:
        neu = False
        for name, wert in (("titel", titel), ("rechts", rechts), ("rechts_farbe", rechts_farbe), ("aktiv", aktiv)):
            if wert is not None and getattr(self, name) != wert:
                setattr(self, name, wert)
                neu = True
        if neu:
            self.update()

    def enterEvent(self, e) -> None:
        if self.klickbar:
            self._hover = True
            self.update()

    def leaveEvent(self, e) -> None:
        if self._hover:
            self._hover = False
            self.update()

    def mousePressEvent(self, e) -> None:
        if self.klickbar and e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()

    def malen_kopf(self, p: QPainter) -> float:
        x = 16.0
        if not self.titel:
            if self.klickbar:
                pfeil_rechts(p, QPointF(self.width() - 16, self.height() / 2), 6,
                             QColor(255, 255, 255, 200 if (self._hover or self.aktiv) else 100))
            return 0.0
        cy = 23.0
        if self.symbol:
            d = 26.0
            k = QRectF(x, cy - d / 2, d, d)
            if MODERN and glyphe(self.symbol):               # 1.1.34: alle Abzeichen gleich – Symbol im Farbverlauf
                p.setPen(QPen(paar_verlauf(k, 95, 45, self.thema), 1))
                p.setBrush(paar_verlauf(k, 34, 10, self.thema))
                p.drawRoundedRect(k.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
                symbol_malen(p, k, self.symbol, 14, paar_verlauf(k.adjusted(6, 6, -6, -6), name=self.thema))
            else:
                ak = qf(self.akzent or "22D3EE")
                g = QLinearGradient(k.topLeft(), k.bottomRight())
                g.setColorAt(0, qf(ak, 70))
                g.setColorAt(1, qf(ak, 28))
                p.setPen(QPen(qf(ak, 90), 1))
                p.setBrush(QBrush(g))
                p.drawRoundedRect(k, 8, 8)
                p.setFont(schrift(10.5))
                p.setPen(QColor("#FFFFFF"))
                p.drawText(k, int(Qt.AlignmentFlag.AlignCenter), self.symbol)
            x += d + 10
        p.setFont(schrift(10.5, 700))
        p.setPen(QColor("#EEF2F6"))
        rb = self.width() - x - (40 if self.klickbar else 16)
        if self.rechts:
            fr = schrift(8.5, 600)
            wr = QFontMetricsF(fr).horizontalAdvance(self.rechts) + 4
            rb -= wr + 8
        p.drawText(QRectF(x, cy - 11, max(10.0, rb), 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(schrift(10.5, 700)).elidedText(self.titel, Qt.TextElideMode.ElideRight, max(10.0, rb)))
        if self.rechts:
            p.setFont(schrift(8.5, 600))
            p.setPen(qf(self.rechts_farbe))
            xr = self.width() - (40 if self.klickbar else 16) - wr
            p.drawText(QRectF(xr, cy - 11, wr, 22), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                       self.rechts)
        if self.klickbar:
            pfeil_rechts(p, QPointF(self.width() - 22, cy), 7, QColor(255, 255, 255, 200 if self._hover else 110))
        return 44.0

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        glas(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), self.rund, self._hover, self.aktiv,
             self.akzent if self.aktiv and self.thema is None else None, self.thema, self.verlauf,
             None if self.verlauf else fenster_lage(self))
        self.malen_kopf(p)
        self.malen_inhalt(p)
        p.end()

    def malen_inhalt(self, p: QPainter) -> None:
        pass


class MenueKachel(Karte):
    """Kachel, hinter der eine Seite liegt: Symbol, Titel, darunter Stand mit farbigen Punkten, rechts der Pfeil."""

    def __init__(self, eltern, x, y, w, h, titel: str, symbol: str, akzent=None):
        super().__init__(eltern, x, y, w, h, titel, symbol, akzent, klickbar=True, rund=13)
        self.stand = ()                                    # ((Farbe, Text), …)
        self.pfeil = True                                  # 1.3.5: False = kein Menü dahinter (rechts sitzt ein Schalter)

    def stand_setzen(self, stand, rechts: str = "") -> None:
        if (tuple(stand), rechts) != (self.stand, self.rechts):
            self.stand, self.rechts = tuple(stand), rechts
            self.update()

    def malen_kopf(self, p: QPainter) -> float:
        w, h = float(self.width()), float(self.height())
        d = min(34.0, h - 16)
        k = QRectF(min(22.0, (h - d) / 2) + 2, (h - d) / 2, d, d)
        p.setPen(QPen(paar_verlauf(k, 130, 70, self.thema), 1))
        p.setBrush(paar_verlauf(k, 60 if self._hover else 38, 14, self.thema))
        p.drawRoundedRect(k, 9, 9)
        symbol_malen(p, k, self.symbol, d * 0.5, paar_verlauf(k.adjusted(6, 6, -6, -6), name=self.thema))
        x, xr = k.right() + 11, w - (18 if self.pfeil else 66)
        if self.pfeil:
            pfeil_rechts(p, QPointF(xr, h / 2), 8, QColor(255, 255, 255, 235 if self._hover else 170), 1.9)
            xr -= 12
        if self.rechts:
            f = schrift(9, 700)
            p.setFont(f)
            p.setPen(qf(F.TUERKIS))
            b = QFontMetricsF(f).horizontalAdvance(self.rechts) + 2
            p.drawText(QRectF(xr - b, 0, b, h), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), self.rechts)
            xr -= b + 10
        f1, f2 = schrift(10 if h < 48 else 10.5, 700), schrift(7.8 if h < 48 else 8.5, 500)
        h1, h2 = QFontMetricsF(f1).height(), QFontMetricsF(f2).height()
        y = (h - h1 - (h2 if self.stand else 0)) / 2
        p.setFont(f1)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(x, y, xr - x, h1), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.titel)
        p.setFont(f2)
        fm = QFontMetricsF(f2)
        for farbe, text in self.stand:
            if x + 10 >= xr:
                break
            if farbe:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qf(farbe))
                p.drawEllipse(QPointF(x + 3, y + h1 + h2 / 2 + 0.5), 2.6, 2.6)
            else:                                          # 1.3.5: nur eine Beschreibung, kein Zustand
                x -= 10
            text = fm.elidedText(text, Qt.TextElideMode.ElideRight, xr - x - 10)
            p.setPen(qf(F.GEDIMMT))
            p.drawText(QRectF(x + 10, y + h1, xr - x - 10, h2), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
            x += 10 + fm.horizontalAdvance(text) + 14
        return h


class NachtWahl(QWidget):
    """1.3.5 (Wunsch 25.12.: „diese Punkte unten sieht keiner“): ein Teil des Nachtmodus als eigene Fläche – Symbol, was er
    macht und mit welchem Programm. Eingerichtet: rechts ein Schalter. Sonst ausgegraut, mit „So geht's“."""
    geklickt = Signal()

    def __init__(self, eltern, x, y, w, h, symbol: str, titel: str):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.symbol, self.titel, self.unter, self.bereit, self.hilfe, self._hover = symbol, titel, "", False, "", False
        self.schalter = Schalter(self, int(w) - 46, (int(h) - 20) // 2, 36, 20)
        self.schalter.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.schalter.hide()
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setzen(self, bereit: bool, an: bool, unter: str, hilfe: str) -> None:
        self.schalter.setzen(an)
        if self.schalter.isHidden() == bereit:
            self.schalter.setVisible(bereit)
        if (bereit, unter, hilfe) != (self.bereit, self.unter, self.hilfe):
            self.bereit, self.unter, self.hilfe = bereit, unter, hilfe
            self.update()

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:
        self._hover = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        p.setPen(QPen(QColor(255, 255, 255, 60 if self._hover else 26), 1))
        p.setBrush(QColor(255, 255, 255, 20 if self._hover else 11))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)
        blass = 1.0 if self.bereit else 0.5
        d = min(26.0, h - 14)
        k = QRectF(9, (h - d) / 2, d, d)
        p.setOpacity(blass)
        symbol_malen(p, k, self.symbol, d * 0.68, paar_verlauf(k) if self.bereit else qf(F.GEDIMMT))
        x, xr = k.right() + 9, w - 56
        if not self.bereit:                                # „So geht's“ bleibt kräftig: Da soll man draufdrücken
            f = schrift(8.5, 700)
            b = QFontMetricsF(f).horizontalAdvance(self.hilfe) + 2
            p.setOpacity(1.0)
            p.setFont(f)
            p.setPen(qf(F.TUERKIS))
            p.drawText(QRectF(w - 24 - b, 0, b, h), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), self.hilfe)
            pfeil_rechts(p, QPointF(w - 14, h / 2 + 0.5), 5, qf(F.TUERKIS), 1.6)
            p.setOpacity(blass)
            xr = w - 24 - b - 8
        f1, f2 = schrift(9.5, 700), schrift(8, 500)
        m1, m2 = QFontMetricsF(f1), QFontMetricsF(f2)
        y = (h - m1.height() - m2.height()) / 2
        links = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        p.setFont(f1)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(x, y, xr - x, m1.height()), links, m1.elidedText(self.titel, Qt.TextElideMode.ElideRight, xr - x))
        p.setFont(f2)
        p.setPen(qf(F.GEDIMMT if self.bereit else F.TEXT))
        p.drawText(QRectF(x, y + m1.height(), xr - x, m2.height()), links,
                   m2.elidedText(self.unter, Qt.TextElideMode.ElideRight, xr - x))
        p.end()


class ModulWahl(QWidget):
    """1.4.3 (Wunsch 26.12.): ein Modul des Bots als eigene Fläche mit Schalter; unter = kurze Erklärung (höchstens zwei Zeilen)."""
    umgeschaltet = Signal(bool)

    def __init__(self, eltern, x, y, w, h, titel: str, an: bool, unter: str = ""):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.titel, self.unter, self._hover = titel, unter, False
        sw = 32 if h < 40 else 36
        self.schalter = Schalter(self, int(w) - sw - 10, (int(h) - 18) // 2, sw, 18, an)
        self.schalter.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setzen(self, an: bool) -> None:
        if bool(an) != self.schalter.wert:
            self.schalter.setzen(an)
            self.update()

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:
        self._hover = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.setzen(not self.schalter.wert)
            self.umgeschaltet.emit(self.schalter.wert)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, an = float(self.width()), float(self.height()), self.schalter.wert
        p.setPen(QPen(QColor(255, 255, 255, 60 if self._hover else 30 if an else 16), 1))
        p.setBrush(QColor(255, 255, 255, 20 if self._hover else 14 if an else 5))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)
        x = 12.0
        b = self.schalter.x() - x - 8
        f1, f2 = schrift(9 if not self.unter else 10, 700), schrift(8.5, 500)
        m1, m2 = QFontMetricsF(f1), QFontMetricsF(f2)
        links = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        zeilen = []
        if self.unter:                                     # selbst umbrechen: höchstens so viele Zeilen, wie passen
            platz = 2 if h >= m1.height() + 2 * m2.height() + 8 else 1
            rest = self.unter.split()
            while rest and len(zeilen) < platz:
                z = rest.pop(0)
                while rest and m2.horizontalAdvance(z + " " + rest[0]) <= b:
                    z += " " + rest.pop(0)
                if rest and len(zeilen) == platz - 1:
                    z, rest = m2.elidedText(z + " " + " ".join(rest), Qt.TextElideMode.ElideRight, b), []
                zeilen.append(z)
        y = (h - m1.height() - len(zeilen) * m2.height()) / 2
        p.setFont(f1)
        p.setPen(QColor("#FFFFFF") if an else qf(F.GEDIMMT))
        p.drawText(QRectF(x, y, b, m1.height()), links, m1.elidedText(self.titel, Qt.TextElideMode.ElideRight, b))
        y += m1.height()
        p.setFont(f2)
        p.setPen(qf(F.GEDIMMT if an else F.LEISE))
        for z in zeilen:
            p.drawText(QRectF(x, y, b, m2.height()), links, z)
            y += m2.height()
        p.end()


class Haken(QWidget):
    """Kleiner Ankreuzhaken mit Text daneben (1.4.1); ein Klick auf den Text zählt auch."""
    umgeschaltet = Signal(bool)

    def __init__(self, eltern, x, y, w, h, text: str, an: bool = False, gr: float = 9):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.text, self.an, self.gr, self._hover = text, an, gr, False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setzen(self, an: bool) -> None:
        if an != self.an:
            self.an = an
            self.update()

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:
        self._hover = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.setzen(not self.an)
            self.umgeschaltet.emit(self.an)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = 16.0
        r = QRectF(1.5, (self.height() - d) / 2, d, d)
        p.setPen(QPen(paar_verlauf(r, 255, 255), 1.3) if self.an else QPen(QColor(255, 255, 255, 130 if self._hover else 70), 1.2))
        p.setBrush(paar_verlauf(r, 90, 60) if self.an else QColor(255, 255, 255, 10))
        p.drawRoundedRect(r, 4.5, 4.5)
        if self.an:
            p.setPen(QPen(QColor("#FFFFFF"), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([QPointF(r.left() + 4, r.center().y() + 0.3), QPointF(r.left() + 7, r.center().y() + 3.4),
                            QPointF(r.right() - 3.6, r.center().y() - 3.6)])
        f = schrift(self.gr, 600)
        p.setFont(f)
        p.setPen(qf(F.WEISS if self._hover else F.TEXT))
        t = QRectF(r.right() + 9, 0, self.width() - r.right() - 11, self.height())
        p.drawText(t, int(Qt.AlignmentFlag.AlignVCenter), QFontMetricsF(f).elidedText(self.text, Qt.TextElideMode.ElideRight, t.width()))
        p.end()


class SuchFeld(QLineEdit):
    """1.2.9: Suchfeld mit Lupe und ✕ (Klick oder Esc leert es). Holt sich nie von selbst den Fokus."""

    def __init__(self, eltern, x, y, w, h, hinweis: str, groesse: float = 10):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setFont(schrift(groesse))
        self.setTextMargins(int(h), 0, int(h) - 2, 0)
        self.setPlaceholderText(hinweis)
        self.setMaxLength(40)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setMouseTracking(True)
        self.setStyleSheet(f"QLineEdit {{ background: rgba(0, 0, 0, 90); color: #{F.WEISS}; border: 1px solid rgba(255, 255, 255, 38);"
                           f" border-radius: {int(h) // 2}px; padding: 0; }}"
                           f"QLineEdit:hover {{ border: 1px solid rgba(255, 255, 255, 80); }}"
                           f"QLineEdit:focus {{ border: 1px solid #{F.TUERKIS}; }}")

    def _kreuz(self) -> QRectF:
        h = self.height()
        return QRectF(self.width() - h, 0, h, h)

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        h = self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        an = self.hasFocus() or bool(self.text())
        symbol_malen(p, QRectF(4, 0, h - 4, h), "🔍", h * 0.46, qf(F.TUERKIS if an else F.GEDIMMT))
        if self.text():
            m, a = self._kreuz().center(), h * 0.13
            p.setPen(QPen(qf(F.GEDIMMT), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(m.x() - a, m.y() - a), QPointF(m.x() + a, m.y() + a))
            p.drawLine(QPointF(m.x() - a, m.y() + a), QPointF(m.x() + a, m.y() - a))
        p.end()

    def mouseMoveEvent(self, e) -> None:
        weg = self.text() and self._kreuz().contains(e.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if weg else Qt.CursorShape.IBeamCursor)
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e) -> None:
        if self.text() and e.button() == Qt.MouseButton.LeftButton and self._kreuz().contains(e.position()):
            self.clear()
            return
        super().mousePressEvent(e)

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Escape:
            self.clear() if self.text() else self.clearFocus()
            return
        super().keyPressEvent(e)


class ReiterFeld(QWidget):
    """1.2.6 (Wunsch 24.12.: „eine Seite mit mehreren Reitern, zusammenhängend“): Reiter und Inhalt sind eine einzige
    Fläche mit einem durchgehenden Rand – der gewählte Reiter öffnet sich nach unten in das Feld."""
    gewaehlt = Signal(str)
    RUND, KEHLE = 13.0, 8.0

    def __init__(self, eltern, x, y, w, h, reiter, hoch: int = 36, groesse: float = 10):
        """reiter = [(Kennung, Text)]"""
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.hoch, self.groesse, self.reiter, self.felder = hoch, groesse, list(reiter), {}
        fm, lx = QFontMetricsF(schrift(groesse, 700)), 1.0
        for k, name in self.reiter:
            b = fm.horizontalAdvance(name) + 2 * (14 if hoch < 34 else 20)
            self.felder[k] = (lx, lx + b)
            lx += b + 4
        self.breit = lx                                  # bis hier gehen die Reiter, rechts daneben ist Platz
        self.wahl, self._hover = self.reiter[0][0], ""
        self.von, self.bis = self.felder[self.wahl]
        self._weg = QVariantAnimation(self)
        self._weg.setDuration(220)
        self._weg.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._weg.setStartValue(0.0)
        self._weg.setEndValue(1.0)
        self._weg.valueChanged.connect(self._gleiten)
        self._start = (self.von, self.bis)

    def setzen(self, k: str) -> None:
        if k == self.wahl or k not in self.felder:
            return
        self.wahl, self._start = k, (self.von, self.bis)
        self._weg.stop()
        if self.isVisible():
            self._weg.start()
        else:
            self._gleiten(1.0)

    def _gleiten(self, v) -> None:
        ziel, v = self.felder[self.wahl], float(v)
        self.von, self.bis = (a + (b - a) * v for a, b in zip(self._start, ziel))
        self.update()

    def _umriss(self) -> QPainterPath:
        w, h, o, r, k = self.width() - 1.0, self.height() - 1.0, float(self.hoch), self.RUND, self.KEHLE
        x0, x1 = self.von, self.bis
        p = QPainterPath()
        if x0 <= 1.0 + r + k:                            # erster Reiter: linke Kante läuft gerade durch
            p.moveTo(1, h - r)
            x0 = 1.0
        else:
            p.moveTo(1, h - r)
            p.lineTo(1, o + r)
            p.quadTo(1, o, 1 + r, o)
            p.lineTo(x0 - k, o)
            p.quadTo(x0, o, x0, o - k)
        p.lineTo(x0, 1 + r)
        p.quadTo(x0, 1, x0 + r, 1)
        p.lineTo(x1 - r, 1)
        p.quadTo(x1, 1, x1, 1 + r)
        p.lineTo(x1, o - k)
        p.quadTo(x1, o, x1 + k, o)
        p.lineTo(w - r, o)
        p.quadTo(w, o, w, o + r)
        p.lineTo(w, h - r)
        p.quadTo(w, h, w - r, h)
        p.lineTo(1 + r, h)
        p.quadTo(1, h, 1, h - r)
        p.closeSubpath()
        return p

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, pfad = QRectF(self.rect()).adjusted(1, 1, -1, -1), self._umriss()
        p.fillPath(pfad, glas_flaeche(r, None, 0.0, flach=True))
        if MODERN:
            ra, feld = thema(None).get("rahmen", (115, 55, 165, 100)), fenster_lage(self)
            stift = QPen(feld_rahmen(feld[0], feld[1], (ra[0] + ra[1]) // 2, None), 1.6)
        else:
            stift = QPen(verlauf_rahmen(r), 1.3)
        p.strokePath(pfad, stift)
        p.setFont(schrift(self.groesse, 700))
        for k, name in self.reiter:
            a, b = self.felder[k]
            p.setPen(QColor("#FFFFFF") if k == self.wahl else QColor("#EEF2F6") if k == self._hover else qf(F.GEDIMMT))
            p.drawText(QRectF(a, 1, b - a, self.hoch - 1), int(Qt.AlignmentFlag.AlignCenter), name)
        p.end()

    def _unter(self, pos) -> str:
        return next((k for k, (a, b) in self.felder.items() if a <= pos.x() <= b and pos.y() <= self.hoch), "")

    def mouseMoveEvent(self, e) -> None:
        k = self._unter(e.position())
        if k != self._hover:
            self._hover = k
            self.setCursor(Qt.CursorShape.PointingHandCursor if k else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = ""
        self.update()

    def mousePressEvent(self, e) -> None:
        k = self._unter(e.position())
        if k and e.button() == Qt.MouseButton.LeftButton:
            self.gewaehlt.emit(k)


class Kachel(Karte):
    """Klickbare Karte mit Vorschau: zeilen = [(Wert, Bezeichnung, Farbe)] – große Werte, darunter klein der Name."""

    def __init__(self, eltern, x, y, w, h, titel, symbol="", akzent=None, unter: str = ""):
        super().__init__(eltern, x, y, w, h, titel, symbol, akzent, klickbar=True)
        self.unter = unter
        self.zeilen = []
        self.abzeichen = ""                                # z. B. „⏸ pausiert“
        self.gedimmt = False

    def vorschau(self, zeilen, unter=None, abzeichen=None, gedimmt=None) -> None:
        neu = [(str(w), str(b), f) for w, b, f in zeilen]
        geaendert = neu != self.zeilen
        self.zeilen = neu
        for name, wert in (("unter", unter), ("abzeichen", abzeichen), ("gedimmt", gedimmt)):
            if wert is not None and getattr(self, name) != wert:
                setattr(self, name, wert)
                geaendert = True
        if geaendert:
            self.update()

    def malen_inhalt(self, p: QPainter) -> None:
        if self.gedimmt:
            p.setOpacity(0.55)
        x, y = 16.0, 52.0
        w = self.width() - 32.0
        if self.unter:
            f = schrift(9)
            p.setFont(f)
            p.setPen(QColor("#8C97A6"))
            r = QFontMetricsF(f).boundingRect(QRectF(0, 0, w, 200), int(Qt.TextFlag.TextWordWrap), self.unter)
            p.drawText(QRectF(x, y - 4, w, r.height() + 2), int(Qt.TextFlag.TextWordWrap), self.unter)
            y += r.height() + 10
        if self.zeilen:
            n = len(self.zeilen)
            spalten = min(n, 3 if w > 230 else 2)
            sb = w / spalten
            fw, fb = schrift(14, 700), schrift(8, 600)
            for i, (wert, bez, farbe) in enumerate(self.zeilen):
                sx = x + (i % spalten) * sb
                sy = y + (i // spalten) * 52
                gr = 14.0                                  # lange Werte: kleiner statt abgeschnitten
                f_ = fw
                while QFontMetricsF(f_).horizontalAdvance(wert) > sb - 10 and gr > 9:
                    gr -= 0.5
                    f_ = schrift(gr, 700)
                p.setFont(f_)
                p.setPen(qf(farbe or "EEF2F6"))
                p.drawText(QRectF(sx, sy, sb - 8, 24), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                           QFontMetricsF(f_).elidedText(wert, Qt.TextElideMode.ElideRight, sb - 8))
                p.setFont(fb)
                p.setPen(QColor("#6F7884"))
                p.drawText(QRectF(sx, sy + 24, sb - 8, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                           bez.upper())
        if self.abzeichen:
            p.setOpacity(1.0)
            f = schrift(8, 700)
            fm = QFontMetricsF(f)
            pause = self.abzeichen.startswith("⏸")
            text = self.abzeichen.lstrip("⏸").strip()
            ik, text = symbol_abtrennen(text) if MODERN else ("", text)   # 1.1.34: z. B. 🚧 als klares Symbol
            bw = fm.horizontalAdvance(text) + 18 + (12 if pause else 0) + (15 if ik else 0)
            r = QRectF(16, self.height() - 16 - 22, bw, 22)
            p.setPen(QPen(QColor(255, 255, 255, 40), 1))
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(r, 11, 11)
            tx = r.left() + 9
            if pause:                                       # zwei kleine Balken statt Emoji
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#AAB2BD"))
                p.drawRoundedRect(QRectF(tx, r.center().y() - 4, 2.5, 8), 1, 1)
                p.drawRoundedRect(QRectF(tx + 5, r.center().y() - 4, 2.5, 8), 1, 1)
                tx += 13
            if ik:
                symbol_malen(p, QRectF(tx - 1, r.top(), 13, r.height()), ik, 11, QColor("#AAB2BD"))
                tx += 15
            p.setFont(f)
            p.setPen(QColor("#AAB2BD"))
            p.drawText(QRectF(tx, r.top(), r.right() - tx, r.height()),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)


class Plakette(QWidget):
    """1.4.0: kleines Schild neben einer Überschrift („Braucht GTA+“ golden, „Ohne GTA+“ türkis)."""

    def __init__(self, eltern, x, y, w, h, text: str, gold: bool = False):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.text, self.gold = text, gold

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        f = QColor("#F2C565") if self.gold else qf(F.TUERKIS)
        fl = QColor(f)
        fl.setAlpha(26)
        ra = QColor(f)
        ra.setAlpha(150)
        p.setPen(QPen(ra, 1.1))
        p.setBrush(fl)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(schrift(8.5, 700))
        p.setPen(f)
        p.drawText(QRectF(self.rect()), int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()


class Schalter(QWidget):
    """An/Aus-Schalter (Pille mit Knopf), Klick schaltet um und sendet umgeschaltet(bool)."""
    umgeschaltet = Signal(bool)

    def __init__(self, eltern, x, y, w=40, h=22, wert=False):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.wert = bool(wert)
        self._pos = 1.0 if self.wert else 0.0
        self._uhr = QTimer(self)
        self._uhr.timeout.connect(self._tick)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setzen(self, wert: bool) -> None:
        wert = bool(wert)
        if wert != self.wert:
            self.wert = wert
            if self.isVisible():
                self._uhr.start(16)
            else:                                          # noch nicht zu sehen: gleich am Ziel, keine Animation
                self._pos = 1.0 if wert else 0.0
                self.update()

    def _tick(self) -> None:
        ziel = 1.0 if self.wert else 0.0
        self._pos += (ziel - self._pos) * 0.35
        if abs(ziel - self._pos) < 0.02:
            self._pos = ziel
            self._uhr.stop()
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.setzen(not self.wert)
            self.umgeschaltet.emit(self.wert)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        h = r.height()
        a = self._pos
        p.setPen(QPen(QColor(255, 255, 255, int(40 * (1 - a))), 1))
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(r, h / 2, h / 2)
        if a > 0:
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, qf(TUERKIS, int(255 * a)))
            g.setColorAt(1, qf(BLAU, int(255 * a)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, h / 2, h / 2)
        kd = h - 6
        kx = r.left() + 3 + (r.width() - kd - 6) * a
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QRectF(kx, r.top() + 4, kd, kd))
        p.setBrush(QColor("#FFFFFF") if a > 0.5 else QColor("#B7BEC8"))
        p.drawEllipse(QRectF(kx, r.top() + 3, kd, kd))
        p.end()


class Taste(QWidget):
    """Tastenkappe: z. B. „F10“ oder „⇧ F12“ – leicht erhaben, mit Schatten-Kante unten."""

    def __init__(self, eltern, x, y, w, h, text: str, akzent=None):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.text, self.akzent = text, akzent
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def setzen(self, text: str) -> None:
        if text != self.text:
            self.text = text
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        unten = r.adjusted(0, 3, 0, 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(8, 10, 14))
        p.drawRoundedRect(unten, 8, 8)
        kappe = r.adjusted(0, 0, 0, -3)
        g = QLinearGradient(0, kappe.top(), 0, kappe.bottom())
        g.setColorAt(0, QColor(58, 63, 76))
        g.setColorAt(1, QColor(40, 44, 54))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(kappe, 8, 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(qf(self.akzent, 150) if self.akzent else QColor(255, 255, 255, 30), 1))
        p.drawRoundedRect(kappe.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        gr = 11.0 if len(self.text) <= 4 else 9.0
        f = schrift(gr, 700)
        fm = QFontMetricsF(f)
        while fm.horizontalAdvance(self.text) > kappe.width() - 10 and gr > 7:
            gr -= 0.5
            f = schrift(gr, 700)
            fm = QFontMetricsF(f)
        p.setFont(f)
        p.setPen(QColor("#F2F5F8"))
        p.drawText(kappe, int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()


class Navigation(QWidget):
    """Seitenleiste: eintraege = [(schlüssel, text, symbol)], None = kleiner Abstand. Aktiver Eintrag als Glas-Pille
    mit Verlaufsstrich links, rechts ein leiser Punkt, wenn dort gerade etwas läuft."""
    gewaehlt = Signal(str)

    def __init__(self, eltern, x, y, w, eintraege, zeile: int = 38):
        super().__init__(eltern)
        self.eintraege = list(eintraege)
        self.zeile = zeile
        self.aktiv = ""
        self.punkte = {}                                   # schlüssel -> Farbe (hex) oder ""
        self._hover = None
        h = sum(zeile if e else 12 for e in self.eintraege)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)

    def setzen(self, aktiv: str, punkte: dict) -> None:
        if aktiv != self.aktiv or punkte != self.punkte:
            self.aktiv, self.punkte = aktiv, dict(punkte)
            self.update()

    def _rechtecke(self):
        y = 0
        for e in self.eintraege:
            if e is None:
                y += 12
                continue
            yield e, QRectF(0, y, self.width(), self.zeile - 4)
            y += self.zeile

    def _treffer(self, pos):
        for e, r in self._rechtecke():
            if r.contains(pos):
                return e[0]
        return None

    def mouseMoveEvent(self, e) -> None:
        h = self._treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()

    def mousePressEvent(self, e) -> None:
        k = self._treffer(e.position())
        if k and e.button() == Qt.MouseButton.LeftButton:
            self.gewaehlt.emit(k)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        for (k, text, symbol), r in self._rechtecke():
            aktiv, hover = k == self.aktiv, k == self._hover
            if aktiv:
                zeile_malen(p, r, 10, True)
                g = QLinearGradient(0, r.top(), 0, r.bottom())
                g.setColorAt(0, TUERKIS)
                g.setColorAt(1, BLAU)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawRoundedRect(QRectF(r.left() + 1, r.top() + 9, 3, r.height() - 18), 1.5, 1.5)
            elif hover:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 10))
                p.drawRoundedRect(r, 10, 10)
            sr = QRectF(r.left() + 12, r.top(), 24, r.height())
            if glyphe(symbol):                               # 1.1.34: klare Symbole, aktiv im Farbverlauf
                symbol_malen(p, sr, symbol, 16, paar_verlauf(sr.adjusted(4, 8, -4, -8)) if aktiv
                             else QColor(200, 206, 214, 210 if hover else 150))
            else:
                p.setFont(schrift(11))
                p.setPen(QColor("#FFFFFF") if aktiv else QColor(200, 206, 214, 170 if hover else 120))
                p.drawText(sr, int(Qt.AlignmentFlag.AlignCenter), symbol)
            p.setFont(schrift(10, 700 if aktiv else 600))
            p.setPen(QColor("#F2F5F8") if aktiv else QColor("#C5CCD5") if hover else QColor("#8D96A3"))
            p.drawText(QRectF(r.left() + 44, r.top(), r.width() - 64, r.height()),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
            farbe = self.punkte.get(k)
            if farbe:
                c = qf(farbe)
                m = QPointF(r.right() - 16, r.center().y())
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qf(c, 60))
                p.drawEllipse(m, 6, 6)
                p.setBrush(c)
                p.drawEllipse(m, 3, 3)
        p.end()


def beschriften(karte: QWidget, x, y, w, h, text="", **k) -> Text:
    """Text auf einer Karte (Kind der Karte, durchsichtig für die Maus – Klicks gehen an die Karte)."""
    t = Text(karte, x, y, w, h, text, **k)
    t.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return t


class TastenKachel(QWidget):
    """Ein Hotkey als Kachel: Tastenkappe oben mittig, darunter die Funktion (bis 2 Zeilen)."""

    def __init__(self, eltern, x, y, w, h, taste: str, text: str):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.taste, self.text, self.gedimmt = taste, text, False

    def dimmen(self, an: bool) -> None:
        if an != self.gedimmt:
            self.gedimmt = an
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        glas(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), 12)
        if self.gedimmt:
            p.setOpacity(0.42)
        w, h = self.width(), self.height()
        f = schrift(11 if len(self.taste) <= 4 else 9.5, 700)
        fm = QFontMetricsF(f)
        kw = max(54.0, min(w - 24.0, fm.horizontalAdvance(self.taste) + 28))
        klein = h < 110                                   # kleine Kachel: Kappe flacher, Text rückt hoch
        kh = 30.0 if klein else 36.0
        kappe = QRectF((w - kw) / 2, 10 if klein else 14, kw, kh)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 8, 12))
        p.drawRoundedRect(kappe.adjusted(0, 3, 0, 3), 8, 8)
        g = QLinearGradient(0, kappe.top(), 0, kappe.bottom())
        g.setColorAt(0, QColor(62, 68, 82))
        g.setColorAt(1, QColor(42, 46, 57))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(kappe, 8, 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1))
        p.drawRoundedRect(kappe.adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        p.setFont(f)
        p.setPen(QColor("#F2F5F8"))
        p.drawText(kappe, int(Qt.AlignmentFlag.AlignCenter), self.taste)
        ft = schrift(8.5 if klein else 9.5, 600)
        p.setFont(ft)
        p.setPen(QColor("#C3CAD3"))
        p.drawText(QRectF(8, kappe.bottom() + (8 if klein else 12), w - 16, h - kappe.bottom() - 10),
                   int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop) | int(Qt.TextFlag.TextWordWrap), self.text)
        p.end()


class _Tafel(QWidget):
    """1.1.1: große Glas-Tafel wie die Karte „Töne & Bilder“ – Kopf mit rundem Abzeichen, Titel, Untertitel.
    Unterklassen malen den Inhalt und melden Klickziele über self._ziele = [(QRectF, ziel)]."""
    PAD = 22

    def __init__(self, eltern, x, y, w, h, titel: str, unter: str, symbol: str, kompakt: bool = False):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.titel, self.unter, self.symbol, self.kompakt = titel, unter, symbol, kompakt
        self._ziele, self._hover = [], None
        self.setMouseTracking(True)

    def _treffer(self, pos):
        for r, ziel in self._ziele:
            if r.contains(pos):
                return ziel
        return None

    def mouseMoveEvent(self, e) -> None:
        h = self._treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h is not None else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        if self._hover is not None:
            self._hover = None
            self.update()

    def mousePressEvent(self, e) -> None:
        z = self._treffer(e.position())
        if z is not None and e.button() == Qt.MouseButton.LeftButton:
            self.klick(z)

    def klick(self, ziel) -> None:
        pass

    def _kopf(self, p: QPainter) -> float:
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        tafel_glas(p, r, feld=fenster_lage(self))
        x0, y = r.left() + self.PAD, r.top() + self.PAD
        if not self.titel:
            return y
        d = 34.0
        k = QRectF(x0, y, d, d)
        kg = QLinearGradient(k.topLeft(), k.bottomRight())
        kg.setColorAt(0, qf(thema()["r1"]))
        kg.setColorAt(1, qf(thema()["r2"]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(kg))
        p.drawEllipse(k)
        symbol_malen(p, k, self.symbol, 17, QColor("#FFFFFF"), 13)
        tx = x0 + d + 12
        tb = r.right() - self.PAD - tx
        p.setFont(schrift(13, 800))
        p.setPen(QColor("#F4F7FA"))
        p.drawText(QRectF(tx, y - 2, tb, 22), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.titel)
        f = schrift(9)
        p.setFont(f)
        p.setPen(QColor("#8C97A6"))
        p.drawText(QRectF(tx, y + 18, tb, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(f).elidedText(self.unter, Qt.TextElideMode.ElideRight, tb))
        return y + 50


class ListenTafel(_Tafel):
    """Eine Liste in einer Tafel (Seite Debug): Zeile = Symbol, Name + Unterzeile, Bereich, Werte-Spalten, ›.
    zeilen = [dict(key, symbol, name, unter, bereich, farbe, werte=[(text, farbe)])], kopf = Spaltennamen."""
    geklickt = Signal(str)

    def __init__(self, eltern, x, y, w, h, titel, unter, symbol, kopf, kompakt=False):
        super().__init__(eltern, x, y, w, h, titel, unter, symbol, kompakt)
        self.kopf = list(kopf)
        self.zeilen = []

    def setzen(self, zeilen) -> None:
        if zeilen != self.zeilen:
            self.zeilen = [dict(z) for z in zeilen]
            self.update()

    def klick(self, ziel) -> None:
        self.geklickt.emit(ziel)

    def zeile_hoehe(self) -> float:
        return 54.0 if self.kompakt else 64.0

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        y = self._kopf(p)
        x0 = self.PAD + 1.0
        innen = self.width() - 2 * x0
        # Spalten: Name | Bereich | Werte … | ›
        wb = min(170.0, innen * 0.18)                     # Bereich
        ww = min(110.0, innen * 0.11)                     # je Wert
        nw = len(self.kopf) - 2
        xb = x0 + innen - 36 - nw * ww - wb
        p.setFont(schrift(7.5, 700))
        p.setPen(QColor("#6B7480"))
        lauf = [(x0 + 58, xb - x0 - 66, self.kopf[0]), (xb, wb, self.kopf[1])]
        lauf += [(xb + wb + i * ww, ww, self.kopf[2 + i]) for i in range(nw)]
        for lx, lw, txt in lauf:
            p.drawText(QRectF(lx, y, lw, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), txt.upper())
        y += 24
        zh, gap = self.zeile_hoehe(), 8.0
        self._ziele = []
        for z in self.zeilen:
            zr = QRectF(x0, y, innen, zh)
            hv = self._hover == z["key"]
            zeile_malen(p, zr, 11, hv)
            self._ziele.append((zr, z["key"]))
            farbe = qf(z.get("farbe") or "22D3EE")
            d = 32.0
            k = QRectF(zr.left() + 12, zr.center().y() - d / 2, d, d)
            if MODERN and glyphe(z.get("symbol", "")):     # 1.1.34: wie die Abzeichen der Kacheln
                p.setPen(QPen(paar_verlauf(k, 95, 45), 1))
                p.setBrush(paar_verlauf(k, 34, 10))
                p.drawEllipse(k.adjusted(0.5, 0.5, -0.5, -0.5))
                symbol_malen(p, k, z["symbol"], 15, paar_verlauf(k.adjusted(8, 8, -8, -8)))
            else:
                g = QLinearGradient(k.topLeft(), k.bottomRight())
                g.setColorAt(0, qf(farbe, 80))
                g.setColorAt(1, qf(farbe, 26))
                p.setPen(QPen(qf(farbe, 120), 1))
                p.setBrush(QBrush(g))
                p.drawEllipse(k)
                p.setFont(schrift(11))
                p.setPen(QColor("#FFFFFF"))
                p.drawText(k, int(Qt.AlignmentFlag.AlignCenter), z.get("symbol", ""))
            nx, nb = x0 + 58, xb - x0 - 66
            fn, fu = schrift(10.5, 700), schrift(8.5)
            p.setFont(fn)
            p.setPen(QColor("#F2F5F8") if hv else QColor("#E3E8EE"))
            p.drawText(QRectF(nx, zr.top() + zh * 0.16, nb, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       QFontMetricsF(fn).elidedText(z["name"], Qt.TextElideMode.ElideRight, nb))
            p.setFont(fu)
            p.setPen(QColor("#7D8794"))
            p.drawText(QRectF(nx, zr.top() + zh * 0.16 + 20, nb, 16),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       QFontMetricsF(fu).elidedText(z.get("unter", ""), Qt.TextElideMode.ElideRight, nb))
            # Bereich als kleine Pille mit Punkt
            fb = schrift(8, 700)
            fm = QFontMetricsF(fb)
            bt = z.get("bereich", "")
            bw = min(wb - 8, fm.horizontalAdvance(bt) + 26)
            br = QRectF(xb, zr.center().y() - 11, bw, 22)
            p.setPen(QPen(qf(farbe, 70), 1))
            p.setBrush(qf(farbe, 22))
            p.drawRoundedRect(br, 11, 11)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(farbe)
            p.drawEllipse(QRectF(br.left() + 9, br.center().y() - 3, 6, 6))
            p.setFont(fb)
            p.setPen(qf(heller(farbe, 0.45), 240))
            p.drawText(QRectF(br.left() + 19, br.top(), br.width() - 23, br.height()),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       fm.elidedText(bt, Qt.TextElideMode.ElideRight, br.width() - 23))
            for i, (txt, fw) in enumerate(z.get("werte", [])[:nw]):
                p.setFont(schrift(12, 700))
                p.setPen(qf(fw or "E3E8EE"))
                p.drawText(QRectF(xb + wb + i * ww, zr.top(), ww, zh),
                           int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), str(txt))
            pfeil_rechts(p, QPointF(zr.right() - 20, zr.center().y()), 6, QColor(255, 255, 255, 210 if hv else 90))
            y += zh + gap
        p.end()

    def natuerliche_hoehe(self) -> int:
        return int(self.PAD + 50 + 24 + len(self.zeilen) * (self.zeile_hoehe() + 8) + self.PAD - 8 + 2)


class TastenTafel(_Tafel):
    """Alle Hotkeys in einer Tafel: oben quer ein Schalter (wie in der Töne-Karte), darunter gleich breite Spalten
    je Gruppe – Kopf mit Farbpunkt, Zeilen mit Tastenkappe + Funktion. gruppen = [(key, titel, farbe, [(taste, text)])]."""
    umgeschaltet = Signal(bool)

    def __init__(self, eltern, x, y, w, h, titel, unter, symbol, gruppen, schalter=("", ""), schalter_gruppe="",
                 kompakt=False):
        super().__init__(eltern, x, y, w, h, titel, unter, symbol, kompakt)
        self.gruppen = list(gruppen)
        self.schalter_titel, self.schalter_unter = schalter
        self.schalter_gruppe = schalter_gruppe
        self.wert = True

    def setzen(self, wert: bool) -> None:
        if bool(wert) != self.wert:
            self.wert = bool(wert)
            self.update()

    def klick(self, ziel) -> None:
        if ziel == "schalter":
            self.wert = not self.wert
            self.update()
            self.umgeschaltet.emit(self.wert)

    def zeile_hoehe(self) -> float:
        return 38.0 if self.kompakt else 44.0

    def natuerliche_hoehe(self) -> int:
        n = max((len(g[3]) for g in self.gruppen), default=0)
        zh = self.zeile_hoehe()
        return int(self.PAD + 50 + (66 if self.schalter_titel else 0) + 18 + 36 + n * (zh + 6) + self.PAD - 6 + 2)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        y = self._kopf(p)
        x0 = self.PAD + 1.0
        innen = self.width() - 2 * x0
        self._ziele = []
        if self.schalter_titel:                           # Schalter-Karte quer über die ganze Breite
            sr = QRectF(x0, y, innen, 52)
            hv = self._hover == "schalter"
            p.setPen(QPen(QColor(255, 255, 255, 40 if hv else 22), 1))
            p.setBrush(QColor(255, 255, 255, 16 if hv else 8))
            p.drawRoundedRect(sr, 11, 11)
            sw, sh = 40.0, 22.0
            kr = QRectF(sr.right() - 14 - sw, sr.center().y() - sh / 2, sw, sh)
            if self.wert:
                g = QLinearGradient(kr.topLeft(), kr.topRight())
                g.setColorAt(0, TUERKIS)
                g.setColorAt(1, BLAU)
                p.setBrush(QBrush(g))
                p.setPen(Qt.PenStyle.NoPen)
            else:
                p.setBrush(QColor(255, 255, 255, 26))
                p.setPen(QPen(QColor(255, 255, 255, 40), 1))
            p.drawRoundedRect(kr, sh / 2, sh / 2)
            kd = sh - 6
            kx = kr.right() - 3 - kd if self.wert else kr.left() + 3
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#FFFFFF") if self.wert else QColor("#B7BEC8"))
            p.drawEllipse(QRectF(kx, kr.top() + 3, kd, kd))
            tl, tb = sr.left() + 14, kr.left() - sr.left() - 24
            p.setFont(schrift(10, 700))
            p.setPen(QColor("#EEF2F6") if self.wert else QColor("#AAB2BD"))
            p.drawText(QRectF(tl, sr.top() + 8, tb, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       self.schalter_titel)
            f = schrift(8.5)
            p.setFont(f)
            p.setPen(QColor("#7D8794"))
            p.drawText(QRectF(tl, sr.top() + 27, tb, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       QFontMetricsF(f).elidedText(self.schalter_unter, Qt.TextElideMode.ElideRight, tb))
            self._ziele.append((sr, "schalter"))
            y += 64
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.drawLine(QPointF(x0, y + 6), QPointF(x0 + innen, y + 6))
            y += 18
        n = max(1, len(self.gruppen))
        gap = 14.0
        sw = (innen - (n - 1) * gap) / n
        zh = self.zeile_hoehe()
        for i, (key, titel, farbe, liste) in enumerate(self.gruppen):
            cx = x0 + i * (sw + gap)
            c = qf(farbe)
            p.save()
            if key == self.schalter_gruppe and not self.wert:
                p.setOpacity(0.38)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(QRectF(cx + 2, y + 5, 8, 8))
            p.setFont(schrift(8.5, 800))
            p.setPen(qf(c, 235))
            p.drawText(QRectF(cx + 16, y, sw - 16, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), titel)
            yy = y + 36
            kw = min(96.0, max(62.0, sw * 0.30))
            for taste, text in liste:
                zr = QRectF(cx, yy, sw, zh)
                zeile_malen(p, zr, 9)
                kappe_malen(p, QRectF(zr.left() + 7, zr.top() + 6, kw, zh - 14), taste, 9.5)
                ft = schrift(9.5, 600)
                tx = zr.left() + 7 + kw + 12
                tb = zr.right() - 10 - tx
                if QFontMetricsF(ft).horizontalAdvance(text) > tb:
                    ft = schrift(8, 600)                  # passt nicht: kleiner und bis zu zwei Zeilen
                p.setFont(ft)
                p.setPen(QColor("#D5DBE2"))
                p.drawText(QRectF(tx, zr.top() + 1, tb, zh - 2),
                           int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextWordWrap),
                           text)
                yy += zh + 6
            p.restore()
        p.end()


class Titelleiste(QWidget):
    """1.1.1: eigene Titelleiste statt der von Windows – — ▢ ✕ rechts (Logo und Name: HubBanner).
    Ziehen verschiebt das Fenster (mit Andocken von Windows), Doppelklick = maximieren / zurück."""
    KNOEPFE = ("min", "max", "zu")

    def __init__(self, fenster, hoehe: int):
        super().__init__(fenster)
        self.setGeometry(0, 0, fenster.width(), hoehe)
        self.setMouseTracking(True)
        self._hover = self._druck = None

    def _rechtecke(self):
        bw = 46
        for i, k in enumerate(reversed(self.KNOEPFE)):
            yield k, QRectF(self.width() - (i + 1) * bw, 0, bw, self.height())

    def _treffer(self, pos):
        for k, r in self._rechtecke():
            if r.contains(pos):
                return k
        return None

    def mouseMoveEvent(self, e) -> None:
        h = self._treffer(e.position())
        if h != self._hover:
            self._hover = h
            self.update()

    def leaveEvent(self, e) -> None:
        self._hover = None
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self._druck = self._treffer(e.position())
        if self._druck is None:
            w = self.window().windowHandle()
            if w is not None:
                w.startSystemMove()
        self.update()

    def mouseReleaseEvent(self, e) -> None:
        k, self._druck = self._druck, None
        self.update()
        if k is None or k != self._treffer(e.position()):
            return
        f = self.window()
        if k == "min":
            f.showMinimized()
        elif k == "max":
            self.max_umschalten()
        else:
            f.close()

    def mouseDoubleClickEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self._treffer(e.position()) is None:
            self.max_umschalten()

    def max_umschalten(self) -> None:
        f = self.window()
        hub = getattr(f, "hub", None)
        if f.isMaximized():
            f.showNormal()
            vm = getattr(hub, "_vor_max", None)
            if vm:
                f.resize(vm[1], vm[2])
                f.move(vm[0])
        else:
            if hub is not None:
                hub._vor_max = (f.pos(), f.width(), f.height())
            f.showMaximized()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        maxi = self.window().isMaximized()
        for k, r in self._rechtecke():
            hv, dr = self._hover == k, self._druck == k
            if hv or dr:
                p.setPen(Qt.PenStyle.NoPen)
                if k == "zu":
                    p.setBrush(QColor(196, 43, 28, 255 if dr else 225))
                else:
                    p.setBrush(QColor(255, 255, 255, 26 if dr else 16))
                p.drawRect(r)
            c = r.center()
            p.setPen(QPen(QColor("#FFFFFF") if (hv and k == "zu") else QColor(220, 226, 234, 220), 1.1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if k == "min":
                p.drawLine(QPointF(c.x() - 5, c.y()), QPointF(c.x() + 5, c.y()))
            elif k == "max":
                if maxi:
                    p.drawRoundedRect(QRectF(c.x() - 5, c.y() - 3, 8, 8), 1.5, 1.5)
                    p.drawPolyline([QPointF(c.x() - 3, c.y() - 5), QPointF(c.x() + 5, c.y() - 5),
                                    QPointF(c.x() + 5, c.y() + 3)])
                else:
                    p.drawRoundedRect(QRectF(c.x() - 5, c.y() - 5, 10, 10), 1.5, 1.5)
            else:
                p.drawLine(QPointF(c.x() - 5, c.y() - 5), QPointF(c.x() + 5, c.y() + 5))
                p.drawLine(QPointF(c.x() + 5, c.y() - 5), QPointF(c.x() - 5, c.y() + 5))
        p.end()


class HubBanner(QWidget):
    """1.1.82 (Wunsch 23.12.: „Banner einbauen“): Logo + „GTA HUB“ als Kachel oben links, wie das Kopfbild auf GitHub.
    Steht an der Stelle der alten kleinen Marke in der Titelleiste – Ziehen und Doppelklick wirken deshalb genauso."""
    # Glas oben links / Mitte / unten rechts · Schein links / rechts · Rand links / rechts
    FARBEN = {"blau": ("0F1B31", "05080F", "0A1730", "22D3EE", "3B82F6", "22D3EE", "3B82F6")}
    NACHT = ("0E1F1B", "060B0B", "08161B", "34D399", "22D3EE", "6EE7A0", "22C3DD")

    def __init__(self, fenster, x: int, y: int, w: int, h: int):
        super().__init__(fenster)
        self.setGeometry(x, y, w, h)
        self._logo = None

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            w = self.window().windowHandle()
            if w is not None:
                w.startSystemMove()

    def mouseDoubleClickEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.window().titelleiste.max_umschalten()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        g1, g2, g3, s1, s2, r1, r2 = (QColor("#" + c) for c in self.FARBEN.get(THEMA, self.NACHT))
        weg = QPainterPath()
        weg.addRoundedRect(QRectF(1, 1, w - 2, h - 2), 13, 13)
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, g1)
        g.setColorAt(0.55, g2)
        g.setColorAt(1, g3)
        p.fillPath(weg, g)
        for mitte, radius, farbe in ((QPointF(28, h / 2), 60, s1), (QPointF(w, h), 80, s2)):
            schein = QRadialGradient(mitte, radius)
            for stelle, deck in ((0, 70), (1, 0)):
                c = QColor(farbe)
                c.setAlpha(deck)
                schein.setColorAt(stelle, c)
            p.fillPath(weg, schein)
        rand = QLinearGradient(0, 0, w, 0)
        rand.setColorAt(0, r1)
        rand.setColorAt(1, r2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QBrush(rand), 1.4))
        p.drawPath(weg)
        d = h - 10
        if self._logo is None:
            from PySide6.QtGui import QPixmap
            self._logo = QPixmap.fromImage(logo_bild(d * 2, schein=True))   # genau halbiert = glatte Kanten
            self._logo.setDevicePixelRatio(2.0)
        p.drawPixmap(QPointF(7, 5), self._logo)
        f = schrift(13.5, 800)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.4)
        fm = QFontMetricsF(f)
        w1, w2 = fm.horizontalAdvance("GTA "), fm.horizontalAdvance("HUB")
        x, y = 5 + d + (w - 7 - d - w1 - w2) / 2, h / 2 + (fm.ascent() - fm.descent()) / 2
        p.setFont(f)
        p.setPen(QColor("#F1F5F4"))
        p.drawText(QPointF(x, y), "GTA ")
        hg = QLinearGradient(x + w1, 0, x + w1 + w2, 0)
        hg.setColorAt(0, QColor("#6EE7A0"))
        hg.setColorAt(1, QColor("#22D3EE"))
        p.setPen(QPen(QBrush(hg), 1))
        p.drawText(QPointF(x + w1, y), "HUB")
        p.end()


class Griff(QWidget):
    """Unsichtbarer Rand zum Größe-Ziehen (das Fenster hat keinen Windows-Rahmen mehr)."""
    CURSOR = {"l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor, "o": Qt.CursorShape.SizeVerCursor,
              "u": Qt.CursorShape.SizeVerCursor, "lo": Qt.CursorShape.SizeFDiagCursor,
              "ru": Qt.CursorShape.SizeFDiagCursor, "ro": Qt.CursorShape.SizeBDiagCursor,
              "lu": Qt.CursorShape.SizeBDiagCursor}

    def __init__(self, fenster, art: str):
        super().__init__(fenster)
        self.art = art
        self.setCursor(self.CURSOR[art])

    def kanten(self):
        e = Qt.Edge(0)
        for z, k in (("l", Qt.Edge.LeftEdge), ("r", Qt.Edge.RightEdge), ("o", Qt.Edge.TopEdge), ("u", Qt.Edge.BottomEdge)):
            if z in self.art:
                e |= k
        return e

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            w = self.window().windowHandle()
            if w is not None:
                w.startSystemResize(self.kanten())

    @staticmethod
    def legen(griffe, w: int, h: int, sicht: bool) -> None:
        d, ecke = 5, 10
        orte = {"l": (0, ecke, d, h - 2 * ecke), "r": (w - d, ecke, d, h - 2 * ecke),
                "o": (ecke, 0, w - 2 * ecke, 3), "u": (ecke, h - d, w - 2 * ecke, d),
                "lo": (0, 0, ecke, ecke), "ro": (w - ecke, 0, ecke, 6), "lu": (0, h - ecke, ecke, ecke),
                "ru": (w - ecke, h - ecke, ecke, ecke)}
        for g in griffe:
            g.setGeometry(*orte[g.art])
            g.setVisible(sicht)
            g.raise_()


# --- 1.1.6: Logo, Cloud-Kachel, Profil-Karte ----------------------------------------------------------------------------
# 1.1.42 (Wunsch 21.12.: Taskleiste „immer noch zu klobig“): klein = 1-Pixel-Rahmen, schlankes V, etwas Luft –
# trotzdem so groß wie andere Taskleisten-Symbole (Wunsch 1.1.x)
KLEIN_RAND, KLEIN_RB, KLEIN_S = 0.06, 40, 0.085


def _pol(o, r: float, a: float):
    return QPointF(o.x() + r * math.cos(a), o.y() + r * math.sin(a))


WIRBEL = {}                                           # zum Ausprobieren: Werte überschreiben


def _wirbel(p, c, w: float, n: int) -> None:
    """Das Zeichen im Logo (Mitte c, Kachelbreite w, Bildgröße n): drei Locken um je einen Kern, mit Widerhaken."""
    klein, winzig = n < 72, n < 32
    # 1.1.46 (Wunsch 21.12.: „zu filigran, simpler“): kräftige Locken, kein Dreieck, kein Schein – nur je ein
    # kleiner Haken als Akzent und ein heller Kern in dunkler Fassung
    d, r1, bogen, enger = 0.2, 0.15, 260, 0.35
    dick = 0.095 if winzig else 0.085
    tri, tri_dick, kern = 0.125, 0.022, (0.04 if klein else 0.03)
    haken, haken_t, haken_b, haken_zurueck = 0.1, 0.42, 0.2, 0.18
    dreieck_an, deko = False, False
    v = WIRBEL
    d, r1, bogen, enger = v.get("d", d), v.get("r1", r1), v.get("bogen", bogen), v.get("enger", enger)
    dick, kern = v.get("dick", dick), v.get("kern", kern)
    haken = 0.0 if winzig else v.get("haken", haken)
    haken_t, haken_b, haken_zurueck = v.get("haken_t", haken_t), v.get("haken_b", haken_b), v.get("haken_zurueck", haken_zurueck)
    dreieck_an, deko = v.get("dreieck", dreieck_an), v.get("deko", deko)

    def kante(t):                                     # Radius der Locke und Klingenbreite bei t (0..1)
        rho = w * r1 * (1 - enger * t ** 1.4)
        tau = w * dick * (math.sin(math.pi * min(1.0, t ** 0.55)) ** 0.8) + w * 0.006 * (1 - t)
        return rho, tau

    arme = QPainterPath()
    arme.setFillRule(Qt.FillRule.WindingFill)
    kerne = []
    for i in range(3):
        th = math.radians(-90 + 120 * i)
        o = _pol(c, w * d, th)
        kerne.append(o)
        e = _pol(c, w * tri, th - math.radians(60))     # aus dieser Dreiecksecke wächst die Locke
        phi0 = math.atan2(e.y() - o.y(), e.x() - o.x())
        aus, inn = [], []
        for j in range(81):
            t = j / 80
            phi = phi0 + math.radians(bogen) * t
            rho, tau = kante(t)
            aus.append(_pol(o, rho + tau * 0.65, phi))
            inn.append(_pol(o, rho - tau * 0.35, phi))
        pf = QPainterPath(aus[0])
        for q in aus[1:]:
            pf.lineTo(q)
        for q in reversed(inn):
            pf.lineTo(q)
        pf.closeSubpath()
        arme.addPath(pf)
        if haken:                                     # Widerhaken: massiv, breite Basis, Spitze nach hinten
            pa = phi0 + math.radians(bogen) * haken_t
            pb = phi0 + math.radians(bogen) * (haken_t + haken_b)
            ra, _ta = kante(haken_t)
            rb, _tb = kante(haken_t + haken_b)
            ps = pa - (pb - pa) * haken_zurueck
            spitze = _pol(o, ra + w * haken, ps)
            hk = QPainterPath(_pol(o, ra, pa))                 # Basis auf der Mittellinie -> verwächst mit der Klinge
            hk.quadTo(_pol(o, ra + w * haken * 0.55, pa - (pa - ps) * 0.15), spitze)        # Vorderkante, leicht gewölbt
            hk.quadTo(_pol(o, (ra + rb) / 2 + w * haken * 0.28, (pa + pb) / 2 - (pb - pa) * 0.05),
                      _pol(o, rb, pb))                                                      # Rücken hohl geschwungen
            hk.closeSubpath()
            arme.addPath(hk)
    arme = arme.simplified()
    ecken = [_pol(c, w * tri, math.radians(-150 + 120 * i)) for i in range(3)]
    dreieck = QPainterPath(ecken[0])
    for i in range(3):
        a, b = ecken[i], ecken[(i + 1) % 3]
        m = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
        dreieck.quadTo(QPointF(m.x() + (c.x() - m.x()) * 0.25, m.y() + (c.y() - m.y()) * 0.25), b)
    g = QLinearGradient(QPointF(c.x() - w * 0.3, c.y() - w * 0.3), QPointF(c.x() + w * 0.3, c.y() + w * 0.3))
    g.setColorAt(0, QColor("#E8FFF3"))
    g.setColorAt(0.45, QColor("#6EE7A0"))
    g.setColorAt(1, QColor("#1FB5A3"))
    if dreieck_an:
        st = QPen(QBrush(g), w * tri_dick)
        st.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        p.setPen(st)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(dreieck)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(arme)
    if deko:                                          # feine Lichtkante auf den Klingen
        p.setPen(QPen(QColor(255, 255, 255, 60), max(1.0, w / 260)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(arme)
    for o in kerne:
        rk = w * kern
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 14, 12, 235))           # dunkle Fassung
        p.drawEllipse(o, rk * (1.6 if klein else 2.1), rk * (1.6 if klein else 2.1))
        if deko:
            glow = QRadialGradient(o, rk * 3.2)
            glow.setColorAt(0, QColor(110, 231, 160, 120))
            glow.setColorAt(1, QColor(34, 211, 238, 0))
            p.setBrush(QBrush(glow))
            p.drawEllipse(o, rk * 3.2, rk * 3.2)
        kg = QRadialGradient(QPointF(o.x() - rk * 0.3, o.y() - rk * 0.3), rk * 1.2)
        kg.setColorAt(0, QColor("#FFFFFF"))
        kg.setColorAt(0.45, QColor("#B9FFDD"))
        kg.setColorAt(1, QColor("#2BD4B0"))
        p.setBrush(QBrush(kg))
        p.drawEllipse(o, rk, rk)


PENROSE = {}                                          # zum Ausprobieren: Werte überschreiben


def _penrose(p, c, w: float, n: int) -> None:
    """1.1.50 (Wunsch 21.12.: „eher dreieckig – das Paradoxon-Dreieck, in Hub-Farben“): unmögliches Dreieck aus drei
    gleichen Balken. Jeder Balken läuft außen an einer Seite entlang und knickt an der Ecke nach innen auf die
    nächste Seite – so scheint jeder über und unter dem nächsten zu liegen. Drei Töne (Mint, Grün, Türkis) geben
    die Flächen, feine dunkle Fugen trennen sie."""
    v = PENROSE
    winzig = n < 40
    r = w * v.get("r", 0.42 if not winzig else 0.46)            # Umkreis des Dreiecks
    t = r * v.get("t", 0.175 if not winzig else 0.2)           # Balkenbreite (Abstand der Linien; Innenkreis = r/2)
    # Ecken (Spitze oben), Seiten s = Ecke s -> Ecke s+1, Normale nach innen
    ecken = [QPointF(c.x() + r * math.cos(math.radians(-90 + 120 * i)),
                     c.y() + r * math.sin(math.radians(-90 + 120 * i))) for i in range(3)]
    seiten = []
    for s in range(3):
        a_, b_ = ecken[s], ecken[(s + 1) % 3]
        dx, dy = b_.x() - a_.x(), b_.y() - a_.y()
        l = math.hypot(dx, dy)
        nx, ny = -dy / l, dx / l
        if (c.x() - a_.x()) * nx + (c.y() - a_.y()) * ny < 0:
            nx, ny = -nx, -ny
        seiten.append((nx, ny, nx * a_.x() + ny * a_.y()))      # Tiefe = nx*x + ny*y - k

    def schnitt(i, di, j, dj):
        (a1, b1, k1), (a2, b2, k2) = seiten[i % 3], seiten[j % 3]
        c1, c2 = k1 + di, k2 + dj
        det = a1 * b2 - a2 * b1
        return QPointF((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det)

    toene = v.get("toene", ("#6EE7A0", "#22D3EE", "#16A37A"))
    fuge = max(0.8, n / 150) if not winzig else max(0.6, n / 60)
    from PySide6.QtGui import QPolygonF
    for s in range(3):
        poly = QPolygonF([schnitt(s, 0, s - 1, t), schnitt(s, 0, s + 1, 0), schnitt(s + 1, 0, s, t),
                          schnitt(s, t, s + 1, t), schnitt(s + 1, t, s + 2, 2 * t), schnitt(s + 2, 2 * t, s + 1, 2 * t),
                          schnitt(s + 1, 2 * t, s, t), schnitt(s, t, s - 1, t)])
        hell = QColor(toene[s % 3])
        g = QLinearGradient(poly.boundingRect().topLeft(), poly.boundingRect().bottomRight())
        g.setColorAt(0, hell.lighter(112))
        g.setColorAt(1, hell.darker(118))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor("#08110E"), fuge, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.MiterJoin))
        p.drawPolygon(poly)


def logo_bild(n: int, schein: bool = True):
    """Das Hub-Logo (grünes Dreier-Zeichen auf dunklem Glas mit Verlaufsrahmen) als quadratisches Bild n×n – für Titelleiste,
    Fenster-/Tray-Symbol, Setup und die .ico-Datei.
    1.1.41 (Wunsch 21.12.: „zu klobig, filigraner“): ganz als Vektor gezeichnet – feiner Haarlinien-Rahmen Mint ->
    Türkis, etwas weniger rund, schlankes V aus zwei Facetten (Mint / Türkis), nur ein Hauch Schein. Winzige Größen
    (Taskleiste, Tray) bekommen etwas kräftigere Linien, damit sie lesbar bleiben."""
    from PySide6.QtGui import QImage
    img = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    klein = n < 72
    rand = n * (0.075 if schein and not klein else KLEIN_RAND)
    k = QRectF(rand, rand, n - 2 * rand, n - 2 * rand)
    w = k.width()
    rund = w * 0.24
    if schein and not klein:                          # nur ein Hauch Schein
        for i, a in ((rand * 0.9, 7), (rand * 0.55, 12), (rand * 0.25, 18)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(110, 231, 160, a))
            p.drawRoundedRect(k.adjusted(-i, -i, i, i), rund + i, rund + i)
    g = QLinearGradient(k.topLeft(), k.bottomRight())
    g.setColorAt(0, QColor("#17342A" if klein else "#132A22"))
    g.setColorAt(1, QColor("#060B0A"))
    rg = QLinearGradient(k.topLeft(), k.bottomRight())
    rg.setColorAt(0, QColor(110, 231, 160, 255 if klein else 235))
    rg.setColorAt(1, QColor(34, 211, 238, 255 if klein else 215))
    rb = max(1.0, n / KLEIN_RB) if klein else max(1.0, n / 90)
    p.setBrush(QBrush(g))
    p.setPen(QPen(QBrush(rg), rb))
    p.drawRoundedRect(k.adjusted(rb / 2, rb / 2, -rb / 2, -rb / 2), rund, rund)
    if not klein:                                     # feiner Lichtsaum oben innen – Glas statt Fläche
        sg = QLinearGradient(0, k.top(), 0, k.top() + w * 0.5)
        sg.setColorAt(0, QColor(255, 255, 255, 22))
        sg.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(QPen(QBrush(sg), max(1.0, n / 160)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        e = rb * 1.6
        p.drawRoundedRect(k.adjusted(e, e, -e, -e), rund - e, rund - e)
    # 1.1.45 (Wunsch 21.12.: „V ist lame – Kai'Sa-Dreieck, Pyke-Haken als Akzent, edel“): eigenes Zeichen – drei
    # klingenartige Locken wachsen aus den Ecken eines feinen Dreiecks, je ein leuchtender Kern in einer dunklen
    # Fassung, außen ein scharfer Widerhaken. Winzig (Taskleiste/Tray): kräftiger, ohne Haken und Schein.
    _penrose(p, QPointF(k.center().x(), k.center().y() + w * 0.05), w, n)
    p.end()
    return img


class CloudKachel(QWidget):
    """Kleine Kachel unten in der Seitenleiste: Wolke + Zustand der Cloud-Sicherung (Haken, Pfeile, !)."""
    geklickt = Signal()
    FARBEN = {"ok": "4ADE80", "offen": "FBBF24", "sichert": "22D3EE", "fehler": "F87171", "": "6B7280"}

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.zustand, self._hover = "", False
        from PySide6.QtCore import QTimer
        self._uhr = QTimer(self)
        self._uhr.setInterval(33)
        self._uhr.timeout.connect(self.update)

    def setzen(self, zustand: str) -> None:
        zustand = zustand or ""
        if zustand != self.zustand:
            self.zustand = zustand
            self.update()
        if (zustand == "sichert") != self._uhr.isActive():
            self._uhr.start() if zustand == "sichert" else self._uhr.stop()

    def enterEvent(self, e) -> None:
        self._hover = True
        self.update()

    def leaveEvent(self, e) -> None:
        self._hover = False
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()

    def paintEvent(self, e) -> None:
        import time
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        f = qf(self.FARBEN.get(self.zustand, "6B7280"))
        an = bool(self.zustand)
        p.setPen(QPen(qf(f, 110 if an else 40), 1))
        p.setBrush(qf(f, 30 if self._hover else 18) if an else QColor(255, 255, 255, 16 if self._hover else 8))
        p.drawRoundedRect(r, 8, 8)
        s = min(r.width(), r.height()) / 30
        c = QPointF(r.center().x() - 2.2 * s, r.center().y() - 1.6 * s)
        wolke = QPainterPath()                               # Wolke aus drei Kreisen + Boden, hell
        wolke.setFillRule(Qt.FillRule.WindingFill)
        wolke.addEllipse(QPointF(c.x() - 5.5 * s, c.y() + 2 * s), 4.6 * s, 4.6 * s)
        wolke.addEllipse(QPointF(c.x() + 0.5 * s, c.y() - 1.8 * s), 6.4 * s, 6.4 * s)
        wolke.addEllipse(QPointF(c.x() + 6.2 * s, c.y() + 2.4 * s), 4.2 * s, 4.2 * s)
        wolke.addRoundedRect(QRectF(c.x() - 10 * s, c.y() + 2 * s, 20.4 * s, 4.6 * s), 2.3 * s, 2.3 * s)
        wolke = wolke.simplified()
        wg = QLinearGradient(c.x(), c.y() - 8 * s, c.x(), c.y() + 7 * s)
        wg.setColorAt(0, QColor(236, 242, 248, 240 if an else 150))
        wg.setColorAt(1, QColor(170, 182, 196, 230 if an else 120))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(wg))
        p.drawPath(wolke)
        # Zustand als kleines farbiges Abzeichen unten rechts
        bd = 10.5 * s
        bm = QPointF(r.right() - 4 * s - bd / 2, r.bottom() - 4 * s - bd / 2)
        p.setBrush(QColor(12, 15, 19))
        p.drawEllipse(bm, bd / 2 + 1.6 * s, bd / 2 + 1.6 * s)
        p.setBrush(f if an else QColor(90, 98, 110))
        p.drawEllipse(bm, bd / 2, bd / 2)
        st = QPen(QColor(12, 15, 19, 240), 1.6 * s)
        st.setCapStyle(Qt.PenCapStyle.RoundCap)
        st.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(st)
        p.setBrush(Qt.BrushStyle.NoBrush)
        m, k = bm, bd / 2
        if self.zustand == "ok":
            pf = QPainterPath(QPointF(m.x() - k * 0.48, m.y() + k * 0.02))
            pf.lineTo(m.x() - k * 0.1, m.y() + k * 0.4)
            pf.lineTo(m.x() + k * 0.5, m.y() - k * 0.38)
            p.drawPath(pf)
        elif self.zustand in ("sichert", "offen"):
            w = (time.monotonic() * 300) % 360 if self.zustand == "sichert" else 40
            p.drawArc(QRectF(m.x() - k * 0.5, m.y() - k * 0.5, k, k), int(w * 16), 270 * 16)
        elif self.zustand == "fehler":
            p.drawLine(QPointF(m.x(), m.y() - k * 0.48), QPointF(m.x(), m.y() + k * 0.08))
            p.drawPoint(QPointF(m.x(), m.y() + k * 0.45))
        else:
            p.drawLine(QPointF(m.x() - k * 0.42, m.y()), QPointF(m.x() + k * 0.42, m.y()))
        p.end()


# 1.1.83 (Wunsch 23.12.): Konto-Kacheln im blauen Thema blau, sonst unverändert Nachtgrün (vorher immer grün)
if THEMA == "blau":
    KONTO = dict(thema="konto_blau", glas1="1C2840", glas2="0D1018", ring1="22D3EE", ring2="3B82F6", innen1="1B3A66",
                 innen2="0B1A33", schrift="EAF4FF", label="7CC4F5", knopf=F.BTN_BLAU)
else:
    KONTO = dict(thema="gruen", glas1="1C2826", glas2="10141A", ring1="6EE7A0", ring2="22D3EE", innen1="1D4A37",
                 innen2="0E2620", schrift="E9FFF3", label="7FD8B0", knopf=F.BTN_START)


class ProfilKarte(Karte):
    """1.1.6: Konto oben in der Seitenleiste als Hingucker – Avatar mit Verlaufsring und Anfangsbuchstaben,
    Status-Punkt, kleines Abzeichen, Name groß, darunter eine Zeile. Klick = Seite Konten."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern, x, y, w, h, klickbar=True, rund=13)
        self.label, self.name, self.zeile = "", "", ""
        self.zeile_farbe, self.punkt, self.haupt = "71717A", None, False

    def profil(self, label: str, name: str, zeile: str, zeile_farbe: str, punkt, haupt: bool) -> None:
        neu = (label, name, zeile, zeile_farbe, punkt, haupt)
        if neu != (self.label, self.name, self.zeile, self.zeile_farbe, self.punkt, self.haupt):
            self.label, self.name, self.zeile, self.zeile_farbe, self.punkt, self.haupt = neu
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, qf(KONTO["glas1"], 250))
        g.setColorAt(1, qf(KONTO["glas2"], 250))
        rg = QLinearGradient(r.topLeft(), r.bottomRight())
        rg.setColorAt(0, qf(KONTO["ring1"], 170 if (self._hover or self.aktiv) else 120))
        rg.setColorAt(1, qf(KONTO["ring2"], 110 if (self._hover or self.aktiv) else 60))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QBrush(rg), 1.2))
        p.drawRoundedRect(r, self.rund, self.rund)
        # Avatar
        d = 34.0
        a = QRectF(r.left() + 10, r.center().y() - d / 2, d, d)
        ring = QLinearGradient(a.topLeft(), a.bottomRight())
        ring.setColorAt(0, qf(KONTO["ring1"]))
        ring.setColorAt(1, qf(KONTO["ring2"]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(ring))
        p.drawEllipse(a)
        innen = a.adjusted(2.2, 2.2, -2.2, -2.2)
        ig = QLinearGradient(innen.topLeft(), innen.bottomRight())
        ig.setColorAt(0, qf(KONTO["innen1"]))
        ig.setColorAt(1, qf(KONTO["innen2"]))
        p.setBrush(QBrush(ig))
        p.drawEllipse(innen)
        buchst = next((ch for ch in self.name if ch.isalnum()), "?").upper()
        p.setFont(schrift(13, 800))
        p.setPen(qf(KONTO["schrift"]))
        p.drawText(innen, int(Qt.AlignmentFlag.AlignCenter), buchst)
        if self.punkt:                                      # Status-Punkt unten rechts am Avatar
            pk = QRectF(a.right() - 11, a.bottom() - 11, 11, 11)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(14, 18, 24))
            p.drawEllipse(pk.adjusted(-1.5, -1.5, 1.5, 1.5))
            p.setBrush(qf(self.punkt))
            p.drawEllipse(pk)
        # Texte
        x = a.right() + 9
        rb = r.right() - x - 17
        lab = self.label.upper()
        f0 = schrift(6.8, 800)
        f0.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        p.setFont(f0)
        p.setPen(qf(KONTO["label"]))
        lw = QFontMetricsF(f0).horizontalAdvance(lab)
        p.drawText(QRectF(x, r.top() + 8, rb, 12), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), lab)
        if self.haupt:                                      # Hauptkonto: kleiner goldener Stern hinter dem Label
            sx, sy, sr = x + lw + 9, r.top() + 14, 4.6
            import math
            stern = QPainterPath()
            for i in range(10):
                rr = sr if i % 2 == 0 else sr * 0.45
                w = math.radians(-90 + i * 36)
                pt = QPointF(sx + rr * math.cos(w), sy + rr * math.sin(w))
                stern.moveTo(pt) if i == 0 else stern.lineTo(pt)
            stern.closeSubpath()
            sg = QLinearGradient(sx, sy - sr, sx, sy + sr)
            sg.setColorAt(0, QColor("#FDE68A"))
            sg.setColorAt(1, QColor("#F59E0B"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(sg))
            p.drawPath(stern)
        f1 = schrift(10.5, 800)
        p.setFont(f1)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(x, r.top() + 19, rb, 20), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(f1).elidedText(self.name, Qt.TextElideMode.ElideRight, rb))
        f2 = schrift(7.8)
        p.setFont(f2)
        p.setPen(qf(self.zeile_farbe))
        p.drawText(QRectF(x, r.top() + 38, rb, 14), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetricsF(f2).elidedText(self.zeile, Qt.TextElideMode.ElideRight, rb))
        pfeil_rechts(p, QPointF(r.right() - 11, r.center().y()), 5,
                     QColor(255, 255, 255, 200 if (self._hover or self.aktiv) else 100))
        p.end()


def avatar_malen(p: QPainter, a: QRectF, name: str, punkt=None, schrift_gr: float = 13) -> None:
    """Avatar wie in der Profil-Karte: Verlaufsring Grün → Türkis, dunkelgrüner Kern, Anfangsbuchstabe, Status-Punkt."""
    ring = QLinearGradient(a.topLeft(), a.bottomRight())
    ring.setColorAt(0, qf(KONTO["ring1"]))
    ring.setColorAt(1, qf(KONTO["ring2"]))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(ring))
    p.drawEllipse(a)
    rr = max(2.2, a.width() * 0.065)
    innen = a.adjusted(rr, rr, -rr, -rr)
    ig = QLinearGradient(innen.topLeft(), innen.bottomRight())
    ig.setColorAt(0, qf(KONTO["innen1"]))
    ig.setColorAt(1, qf(KONTO["innen2"]))
    p.setBrush(QBrush(ig))
    p.drawEllipse(innen)
    p.setFont(schrift(schrift_gr, 800))
    p.setPen(qf(KONTO["schrift"]))
    p.drawText(innen, int(Qt.AlignmentFlag.AlignCenter), next((ch for ch in name if ch.isalnum()), "?").upper())
    if punkt:
        d = a.width() * 0.3
        pk = QRectF(a.right() - d, a.bottom() - d, d, d)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(14, 18, 24))
        p.drawEllipse(pk.adjusted(-1.8, -1.8, 1.8, 1.8))
        p.setBrush(qf(punkt))
        p.drawEllipse(pk)


class KontoKarte(Karte):
    """1.1.8: Konto auf der Seite Konten – in den Farben der Profil-Karte (KONTO), mit großem Avatar oben links."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern, x, y, w, h, rund=16)
        self.thema = KONTO["thema"]
        self.name, self.punkt = "", None

    def avatar(self, name: str, punkt) -> None:
        if (name, punkt) != (self.name, self.punkt):
            self.name, self.punkt = name, punkt
            self.update()

    def malen_inhalt(self, p: QPainter) -> None:
        if self.name:
            avatar_malen(p, QRectF(20, 18, 46, 46), self.name, self.punkt, 16)
