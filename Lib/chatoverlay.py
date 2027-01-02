"""Crew-Kanal über GTA (Wunsch 13.12.): Overlay + Eingabe (T) im GTA-Stil.

- Kein dunkler Kasten: Text mit Kontur und Schatten (wie GTA-HUD-Texte), Namen mit Farbverlauf in GTA-HUD-Farben,
  eine feine Verlaufs-Schiene je Nachricht. Schrift Bahnschrift (Windows, schmal – passt zu GTAs HUD-Schrift).
- Neue Nachrichten blenden weich ein (Bildrate des Monitors) und nach einer Weile wieder aus. Mit T (Eingabe offen) ist alles sichtbar.
- Einladungen sind klein: nur die neueste, als schmale Zeile (man ist meistens eh schon in der Crew-Lobby).
- T: ↑/↓ wählt eine Nachricht -> Enter schickt eine Discord-Antwort darauf; @ + Tab ergänzt Namen aus dem Chat.
  Über die neueste hinaus blättert ↑ in ältere (oben angekommen lädt Discord nach), unten steht dann „• • • N neuere ↓“.
  Maus nur bei offener Eingabe: Klick = antworten, Rechtsklick = @Name, Rad / Bild↑↓ = blättern (das Rad fängt der
  Maus-Hook ab – GTA hält den Zeiger in der Bildmitte, sonst bekäme GTA das Rad).
- Schreibt jemand mehrmals hintereinander, hängen die Nachrichten an einer Schiene unter einem Namen (wie in Discord)
  und blenden gemeinsam aus. Namen in Discords Rollenfarbe (Browser), sonst eine feste GTA-Farbe je Name.
Das Overlay klickt sonst durch; die Eingabe nimmt den Fokus nur zum Tippen und gibt ihn an GTA zurück.
"""
from ctypes import wintypes
import math
import re
import time
import threading
import unicodedata
import zlib

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor, QFont, QFontDatabase, QFontMetricsF, QImage, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QTextLayout)
from PySide6.QtWidgets import QApplication, QLineEdit, QWidget

from Module import channel
from . import chaticons, emojis, gifs, ranks, smileys, winapi, clock
from .language import ue

# GTA-HUD-Farben (blau, grün, gelb, orange, lila, pink, türkis, rot) – je Name fest eine davon
GTA_FARBEN = ("5DB6E5", "72CC72", "F0C850", "EA8E50", "9D86F0", "E0559F", "4DD0C4", "F06A6A")
TUERKIS, BLAU, GELB, ORANGE, GRUEN, GRAU = "22D3EE", "3B82F6", "FBBF24", "F97316", "72CC72", "A3ADBA"
OK1, OK2 = "6EE7A0", "15B886"                   # Erfolg: grün
NEIN1, NEIN2 = "F87171", "B91C1C"               # nicht geklappt: rot
# 1.1.29: Karten über GTA (Beitreten, Commend, Hinweise) in den Farben des Hub-Themas.
# Nachtgrün: Petrol, Erfolg/Fehlschlag an Abzeichen und Titel. Blau: genau wie früher (Türkis -> Blau).
# 1.1.31 (Wunsch 21.12.): in beiden Themen das Blau von früher – das Petrol über GTA gefiel nicht
# 1.1.36 (Wunsch 21.12.): Nachtgrün wieder mit eigenen Karten – jetzt im Konto-Look des Hubs (Mint -> Türkis auf
# graphitgrünem Glas), Schritt für Schritt aufgebaut wie die blauen. Blau bleibt genau wie früher.
from .ui import AKZENT_WAHL as _THEMA

NAME_MAX = channel.webchannel.NAME_MAX
KARTE_NACHT = _THEMA == "nacht"
if KARTE_NACHT:
    PETROL, PETROL2 = "6EE7A0", "22D3EE"
    KARTE_GLAS = ((28, 40, 37, 234), (11, 16, 19, 238))
    KARTE_TEXT = "D3E6E0"
else:
    PETROL, PETROL2 = TUERKIS, BLAU
    KARTE_GLAS = ((30, 36, 46, 232), (12, 15, 21, 236))
    KARTE_TEXT = "D5DBE3"
KARTE_GRAU = ("8A94A3", "5B6472")                # nicht geklappt: ruhiger grauer Rahmen (beide Themen)
WEISS = "F5F7FA"
GESUCH = "F5B642"                                # Wunsch 20.12.: Helfer-Gesuche (LF3 coke …) bernsteinfarben
ERWAEHNUNG = "7FB2FF"                            # @Erwähnungen hellblau (Wunsch 13.12.) – Rand der Pille
ERWAEHNUNG_TEXT = "FFFFFF"                       # weiße Schrift mit Kontur – auf hellem und dunklem Grund lesbar
ERWAEHNUNG_STIL = "glas"                         # Wunsch 20.12.: wie die Commend-Karte – "glas", "glas_at" oder "voll"


GESUCH_RAHMEN = ("FFD06A", "F5B642")   # Rahmen der Karte „Sucht Hilfe“
FARBLOS = "D3DAE3"                               # Name ohne Rollenfarbe (in Discord grau-weiß)
HELL_MIN = 170                                   # so hell muss ein Name mindestens sein (mit schwarzer Kontur über GTA)


def _pink(farbe: str) -> float:
    """0 … 1: wie sehr es Lila/Pink ist (Farbton 285–345°, weich auslaufend). Mit viel Weiß wird daraus blasses Rosa –
    im Overlay war es deshalb viel heller als in Discord (1.1.87, 23.12.)."""
    c = QColor("#" + farbe)
    h = c.hsvHue()
    if h < 0:
        return 0.0
    return max(0.0, min(1.0, (h - 260) / 25, (360 - h) / 15))


def lesbar(farbe: str) -> str:
    """Discord-Rollenfarben heller machen (dort oft sehr dunkel) – es zählt nur der Farbton: erst volle Leuchtkraft
    bei gleicher Sättigung, dann mit Weiß mischen, bis sie über GTA gut lesbar ist. Lila/Pink bleibt kräftig."""
    c = QColor("#" + farbe)
    v = max(c.red(), c.green(), c.blue())
    if v <= 0:
        return "A3ADBA"
    r, g, b = (min(255.0, k * 255 / v) for k in (c.red(), c.green(), c.blue()))
    y = 0.299 * r + 0.587 * g + 0.114 * b
    w = _pink(farbe)
    ziel = HELL_MIN - 55 * w
    if y < ziel:
        t = (ziel - y) / (255 - y)
        r, g, b = (k + (255 - k) * t for k in (r, g, b))
    r, g, b = (k * (1 - 0.08 * w) for k in (r, g, b))
    return "".join(f"{round(k):02X}" for k in (r, g, b))


def autor_farbe(name: str) -> str:
    """Discord-Rollenfarbe (wenn bekannt, aufgehellt) – sonst fest eine GTA-HUD-Farbe je Name."""
    r = channel.farb_rang(name)
    if r:                                               # 1.1.88: Farbe = Rang in der Crew -> so genau wie in Discord
        return r.farbe
    f = channel.farbe(name)
    if f:
        return lesbar(f)
    if channel.farblos(name):                             # keine Zufallsfarbe: die sähe aus wie ein Rang
        return FARBLOS
    return GTA_FARBEN[zlib.crc32((name or "?").strip().lower().encode("utf-8")) % len(GTA_FARBEN)]


def namensverlauf(name: str) -> tuple:
    """Farbverlauf des Namens wie in Discord, gut lesbar über GTA – () = einfarbig."""
    return tuple(lesbar(f) for f in channel.farbverlauf(name))


def rang_sprueche() -> tuple:
    """Was während des Nachlesens der Ränge im Chat steht, reihum."""
    return (ue("Schaut nach, wer hier der Boss ist …"), ue("Poliert die Rangabzeichen …"),
            ue("Fragt beim FIB nach …"), ue("Zählt die Sterne …"), ue("Holt frische Infos für dich …"),
            ue("Blättert in der Fahndungsliste …"), ue("Sortiert die Crew nach Rang …"), ue("Gleich wissen wir mehr …"))


def _name_sig(name: str) -> tuple:
    """Farbe, Verlauf und Rang – ändert sich eins davon, wird die Nachricht neu gezeichnet."""
    r = channel.rang(name)
    return autor_farbe(name), channel.farbverlauf(name), r.name if r else ""


def folgt(a: dict, b: dict) -> bool:
    """b hängt an a: gleicher Name direkt hintereinander, b ist keine Antwort, keine Einladungszeile dabei."""
    an = (a.get("autor") or "").strip()
    return bool(an) and an == (b.get("autor") or "").strip() and not b.get("antwort") and not channel.antwort_an_mich(a) \
        and not nur_einladung(a) and not nur_einladung(b)


def hell(farbe: str, anteil: float = 0.5) -> QColor:
    c = QColor("#" + farbe)
    return QColor(round(c.red() + (255 - c.red()) * anteil), round(c.green() + (255 - c.green()) * anteil),
                  round(c.blue() + (255 - c.blue()) * anteil))


def farbe_a(farbe: str, a: int) -> QColor:
    c = QColor("#" + farbe)
    c.setAlpha(max(0, min(255, a)))
    return c


_FAMILIEN = None


def gta_schrift(px: float, art: str = "text") -> QFont:
    """Bahnschrift schmal (wie GTAs HUD-Schrift), sonst Segoe UI."""
    global _FAMILIEN
    if _FAMILIEN is None:
        _FAMILIEN = set(QFontDatabase.families())
    fam = {"text": "Bahnschrift SemiCondensed", "fett": "Bahnschrift SemiBold SemiCondensed",
           "kopf": "Bahnschrift SemiBold Condensed"}[art]
    f = QFont(fam if fam in _FAMILIEN else "Segoe UI")
    if fam not in _FAMILIEN and art != "text":
        f.setWeight(QFont.Weight.DemiBold)
    f.setPixelSize(max(9, round(px)))
    f.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    return f


def _ist_emoji(ch: str) -> bool:
    o = ord(ch)
    return o >= 0x1F000 or 0x2600 <= o <= 0x27BF or unicodedata.category(ch) == "So" or o in (0xFE0F, 0x200D)


def _teile(wort: str) -> list:
    """Wort -> [(Text, ist_emoji)] (Emojis farbig zeichnen, Rest mit Kontur)."""
    erg = []
    for ch in wort:
        e = _ist_emoji(ch)
        if erg and erg[-1][1] == e:
            erg[-1] = (erg[-1][0] + ch, e)
        else:
            erg.append((ch, e))
    return erg


def ist_einladung(z: str) -> bool:
    return z.startswith("🎮")


def nur_einladung(n: dict) -> bool:
    t = n.get("text") or []
    return bool(t) and all(ist_einladung(z) for z in t) and not n.get("antwort")


def _nr(n: dict) -> int:
    i = n.get("id") or ""
    return int(i) if i.isdigit() else 0


def _inhalt_sig(n: dict) -> tuple:
    return (n.get("autor", ""), n.get("zeit", ""), tuple(n.get("text") or []), n.get("antwort", ""),
            bool(n.get("bilder")), n.get("art", ""), bool(n.get("karte")))


def _inhalt(n: dict) -> tuple:
    return (n.get("autor", ""), tuple(n.get("text") or ()), n.get("antwort", ""))


def schluessel(n: dict) -> str:
    return n.get("id") or f'{n.get("autor", "")}|{n.get("zeit", "")}|{"|".join(n.get("text") or [])}'


def _glyphen(text: str, font: QFont, x: float, y: float) -> tuple:
    """-> (Glyphen-Läufe, Umriss, Oberlänge): Kontur und Füllung aus DENSELBEN Glyphen-Positionen (mit Hinting) –
    sonst verrutscht die schwarze Kontur bei langen Zeilen gegen die Buchstaben."""
    lay = QTextLayout(text, font)
    lay.beginLayout()
    zeile = lay.createLine()
    zeile.setLineWidth(1e6)
    lay.endLayout()
    asc = zeile.ascent()
    laeufe = lay.glyphRuns()
    pfad = QPainterPath()
    for lauf in laeufe:
        raw = lauf.rawFont()
        for g, pt in zip(lauf.glyphIndexes(), lauf.positions()):
            pfad.addPath(raw.pathForGlyph(g).translated(x + pt.x(), y - asc + pt.y()))
    return laeufe, pfad, asc


class _T:
    """Ein Stück Text an fester Stelle (Pfad für Kontur + Füllung, Emojis als normaler Text)."""
    __slots__ = ("x", "y", "text", "font", "farbe", "verlauf", "emoji", "pfad", "breite", "dx", "laeufe", "asc")

    def __init__(self, x, y, text, font, farbe, verlauf=None, emoji=False):
        if emoji:                                       # farbige Emoji-Schrift – sonst stimmt die Breite nicht
            f2 = QFont("Segoe UI Emoji")
            f2.setPixelSize(font.pixelSize())
            font = f2
        x, y = round(x), round(y)                      # ganze Pixel = scharfe Kanten
        self.x, self.y, self.text, self.font, self.farbe, self.verlauf, self.emoji = x, y, text, font, farbe, verlauf, emoji
        fm = QFontMetricsF(font)
        self.breite, self.dx = fm.horizontalAdvance(text), 0.0
        if emoji:                                       # Emoji-Schrift hat breite Ränder – eng setzen
            eng = fm.tightBoundingRect(text)
            if eng.width() > 0:
                luft = font.pixelSize() * 0.06
                self.breite, self.dx = eng.width() + 2 * luft, luft - eng.left()
        self.laeufe, self.pfad, self.asc = ([], None, 0.0) if emoji else _glyphen(text, font, x, y)


class _Smiley:
    """1.1.84: gesammeltes Server-Smiley im Eingabefeld – steht dort als :name:, gezeichnet wird das Bild."""
    __slots__ = ("text", "breite", "img", "kante", "emoji")

    def __init__(self, text, img, kante, luft):
        self.text, self.img, self.kante, self.breite, self.emoji = text, img, kante, kante + luft, True


def text_malen(p: QPainter, t: _T, s: float, kontur: float = 1.0) -> None:
    if t.emoji:
        p.setFont(t.font)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QPointF(t.x + t.dx, t.y), t.text)
        return
    p.fillPath(t.pfad.translated(0, max(1, round(1.2 * s))), QColor(0, 0, 0, 105))   # Schatten
    stift = QPen(QColor(0, 0, 0, 235), max(1.6, 2.1 * s * kontur))
    stift.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.strokePath(t.pfad, stift)                                                 # Kontur
    if isinstance(t.verlauf, tuple):                    # 1.2.2: Namensverlauf wie in Discord
        g = QLinearGradient(t.x, 0, t.x + max(1.0, t.breite), 0)
        for i, f in enumerate(t.verlauf):
            g.setColorAt((i + 0.5) / len(t.verlauf), QColor("#" + f))
        pinsel = QBrush(g)
    elif t.verlauf:
        g = QLinearGradient(t.x, 0, t.x + max(1.0, t.breite), 0)
        g.setColorAt(0, QColor("#" + t.farbe))
        g.setColorAt(1, hell(t.verlauf, 0.55 - 0.35 * _pink(t.verlauf)) if len(t.verlauf) == 6 else QColor("#" + t.verlauf))
        pinsel = QBrush(g)
    else:
        pinsel = QBrush(QColor("#" + t.farbe))
    p.setPen(QPen(pinsel, 1))                       # Füllung als echte Glyphen: Hinting -> scharf
    for lauf in t.laeufe:
        p.drawGlyphRun(QPointF(t.x, t.y - t.asc), lauf)


def schrift(p: QPainter, x: float, y: float, text: str, font: QFont, farbe: str) -> None:
    """Schlichter, scharfer Text (z. B. dunkel auf einer Pille)."""
    p.setPen(QColor("#" + farbe))
    p.setFont(font)
    p.drawText(QPointF(round(x), round(y)), text)


def pille_malen(p: QPainter, r: QRectF, f1: str, f2: str, alpha: int = 235, rand: str = "") -> None:
    g = QLinearGradient(r.left(), 0, r.right(), 0)
    g.setColorAt(0, farbe_a(f1, alpha))
    g.setColorAt(1, farbe_a(f2, alpha))
    p.setPen(QPen(farbe_a(rand, 200), 1.2) if rand else Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(r, r.height() / 2, r.height() / 2)


KARTE_DICH = (TUERKIS, "9D86F0", "E0559F")        # 1.1.77: Verlauf der Karte „Antwort an dich“ = Rahmen des Eingabefelds


def dich_schimmer_malen(p: QPainter, r: QRectF, s: float) -> None:
    """1.3.9 (Wunsch 26.12.): Antwort an dich – kein Rahmen, kein Kasten: ein Schimmer, der von der Schiene links nach
    rechts, oben und unten weich ausläuft."""
    hoch = r.height()
    weich = min(0.42, 9 * s / max(1.0, hoch))                    # so viel der Höhe läuft oben und unten aus
    n = max(1, round(hoch))
    for i in range(n):                                           # zeilenweise: weiche Kante ohne Zwischenbild
        v = (i + 0.5) / n
        k = min(1.0, v / weich, (1 - v) / weich)
        k = k * k * (3 - 2 * k)
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        for ort, farbe, a in zip((0, 0.35, 0.75, 1), KARTE_DICH[:2] + (KARTE_DICH[1], KARTE_DICH[2]), (62, 40, 13, 0)):
            g.setColorAt(ort, farbe_a(farbe, round(a * k)))
        p.fillRect(QRectF(r.left(), r.top() + i * hoch / n, r.width(), hoch / n), QBrush(g))


def gesuch_karte_malen(p: QPainter, r: QRectF, s: float) -> None:
    """Karte um „Sucht Hilfe“: goldener Rahmen, innen helles Milchglas (1.3.11, Wunsch 26.12.). Kein durchsichtiges Gelb:
    Das wird über dem Spiel braun und sieht schmutzig aus – und ganz ohne Hintergrund wirkte es leer."""
    rr = r.adjusted(1.5 * s, 1.5 * s, -1.5 * s, -1.5 * s)
    glas = QLinearGradient(0, rr.top(), 0, rr.bottom())
    glas.setColorAt(0, farbe_a("FFF4DC", 50))
    glas.setColorAt(1, farbe_a("FFF4DC", 28))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(glas))
    p.drawRoundedRect(rr, 10 * s, 10 * s)
    g = QLinearGradient(rr.left(), 0, rr.right(), 0)
    g.setColorAt(0, farbe_a(GESUCH_RAHMEN[0], 255))
    g.setColorAt(1, farbe_a(GESUCH_RAHMEN[1], 190))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QBrush(g), max(1.2, 1.4 * s)))
    p.drawRoundedRect(rr, 10 * s, 10 * s)


def erw_pille_malen(p: QPainter, r: QRectF, tt, s: float) -> None:
    """@Erwähnung (Wunsch 20.12.: „wie die Commend-Karte“ – die mag er): deckendes dunkles Glas, oben ein Hauch heller,
    Rahmen mit Farbverlauf Blau -> Türkis, leiser Farbschein von links; Schrift klar ohne Kontur.
    Stil "glas_at": das „@“ im Verlauf, der Name weiß. "voll": satter, deckender Verlauf mit weißer Schrift."""
    rund = r.height() / 2
    rr = r.adjusted(0.6, 0.6, -0.6, -0.6)
    f1, f2 = "5B9BFF", TUERKIS
    if ERWAEHNUNG_STIL == "voll":
        g = QLinearGradient(rr.left(), 0, rr.right(), 0)
        g.setColorAt(0, QColor("#3E7BFA"))
        g.setColorAt(1, QColor("#1FB5D6"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(rr, rund, rund)
        glanz = QLinearGradient(0, rr.top(), 0, rr.bottom())        # oben ein Hauch Glanz
        glanz.setColorAt(0, QColor(255, 255, 255, 60))
        glanz.setColorAt(0.5, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(glanz))
        p.drawRoundedRect(rr, rund, rund)
        schrift(p, tt.x, tt.y, tt.text, tt.font, "FFFFFF")
        return
    g = QLinearGradient(0, rr.top(), 0, rr.bottom())
    g.setColorAt(0, QColor(34, 41, 54, 240))
    g.setColorAt(1, QColor(13, 16, 23, 245))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(rr, rund, rund)
    schein = QLinearGradient(rr.left(), 0, rr.right(), 0)
    schein.setColorAt(0, farbe_a(f1, 70))
    schein.setColorAt(1, farbe_a(f2, 10))
    p.setBrush(QBrush(schein))
    p.drawRoundedRect(rr, rund, rund)
    rg = QLinearGradient(rr.left(), 0, rr.right(), 0)
    rg.setColorAt(0, farbe_a(f1, 245))
    rg.setColorAt(1, farbe_a(f2, 215))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QBrush(rg), max(1.2, 1.5 * s)))
    p.drawRoundedRect(rr, rund, rund)
    if ERWAEHNUNG_STIL == "glas_at" and tt.text.startswith("@"):
        fm = QFontMetricsF(tt.font)
        schrift(p, tt.x, tt.y, "@", tt.font, "7FC4FF")
        schrift(p, tt.x + fm.horizontalAdvance("@"), tt.y, tt.text[1:], tt.font, "FFFFFF")
    else:
        schrift(p, tt.x, tt.y, tt.text, tt.font, "EAF3FF")


def umbrechen(woerter: list, fm: QFontMetricsF, breite: float, mass=None) -> list:
    """[(Wort, Farbe)] -> Zeilen [[(Wort, Farbe)], …] (Leerzeichen gehören an die Wörter; zu lange Wörter teilen).
    mass(wort, farbe) -> Breite oder None: Wörter, die anders gezeichnet werden (Wunsch 20.12.: @Erwähnungs-Pillen
    sind breiter als der Text – sonst ragte der Rest der Zeile über den Rand)."""
    def miss(wort, farbe):
        m = mass(wort, farbe) if mass is not None else None
        return fm.horizontalAdvance(wort) if m is None else m
    zeilen, zeile, w = [], [], 0.0
    for wort, farbe in woerter:
        b = miss(wort, farbe)
        if b > breite:                                  # Riesenwort (Link …): zeichenweise
            stueck = ""
            for ch in wort:
                if fm.horizontalAdvance(stueck + ch) > breite - w and (stueck or zeile):
                    if stueck:
                        zeile.append((stueck, farbe))
                    zeilen.append(zeile)
                    zeile, w, stueck = [], 0.0, ""
                stueck += ch
            wort, b = stueck, miss(stueck, farbe)
        if w + miss(wort.rstrip(), farbe) > breite and zeile:
            zeilen.append(zeile)
            zeile, w = [], 0.0
            wort = wort.lstrip()
            b = miss(wort, farbe)
        zeile.append((wort, farbe))
        w += b
    if zeile:
        zeilen.append(zeile)
    return zeilen


BILD = "BILD"                                    # „Farbe“ eines Server-Smileys: wird als Bild gezeichnet (Wunsch 20.12.)


def woerter(text: str) -> list:
    """Text -> [(Wort+Leerzeichen, Farbe)], @Erwähnungen blau. Server-Smileys (:name:) werden eigene Wörter:
    mit Foto als Bild (BILD), sonst ein passendes echtes Smiley."""
    erg = []
    teile = text.split(" ")
    mit_bild = emojis.an()
    for i, w in enumerate(teile):
        if not w and i:
            continue
        leer = " " if i < len(teile) - 1 else ""
        stuecke = [x for x in emojis.MUSTER.split(w)] if ":" in w else [w]
        if len(stuecke) > 1:
            namen = emojis.MUSTER.findall(w)
            folge = []
            for j, st in enumerate(stuecke):
                if st:
                    folge.append((st, WEISS))
                if j < len(namen):
                    nm = namen[j]
                    folge.append((nm, BILD) if mit_bild and emojis.zeigbar(nm) else (smileys.smiley(nm), WEISS))
            for j, (st, fb) in enumerate(folge):
                erg.append((st + (leer if j == len(folge) - 1 else ""), fb))
            continue
        farbe = ERWAEHNUNG if w.startswith("@") and len(w) > 1 else WEISS
        erg.append((w + leer, farbe))
    return erg


def zitat_teile(text: str, x: float, y: float, font, farbe: str, breite: float, nid: str = "") -> list:
    """1.3.13 (Wunsch 26.12.): Zitat in einer Zeile (y = Grundlinie) mit den echten Server-Smileys als Bild. Zu lang:
    „…“ am Ende. nid = die zitierte Nachricht. -> Teile ("t", _T) und ("bild", QRectF, Name)."""
    fm = QFontMetricsF(font)
    mit_bild, stuecke, pos = emojis.an(), [], 0
    for m in emojis.MUSTER.finditer(text):               # -> [(Text, ist ein Bild)]
        if mit_bild and emojis.zeigbar(m.group(0)):
            stuecke += [(text[pos:m.start()], False), (m.group(0), True)]
            pos = m.end()
    stuecke = [(z if b else emojis.ersetzen(z), b) for z, b in stuecke + [(text[pos:], False)] if z]
    if not any(b for _z, b in stuecke):
        return [("t", _T(x, y, fm.elidedText("".join(z for z, _b in stuecke), Qt.TextElideMode.ElideRight, breite), font, farbe))]
    k, ende, mehr = fm.height() * 1.24, x + breite, fm.horizontalAdvance("…")
    teile = []
    for i, (z, b) in enumerate(stuecke):
        w = k + 2 if b else fm.horizontalAdvance(z)
        letztes = i == len(stuecke) - 1
        if x + w > ende - (0 if letztes else mehr):      # passt nicht mehr (oder danach kein „…“): hier ist Schluss
            t = _T(x, y, "…" if b else fm.elidedText(z, Qt.TextElideMode.ElideRight, max(mehr + 1, ende - x)), font, farbe)
            teile.append(("t", t))
            break
        if b:
            teile.append(("bild", QRectF(x + 1, y - (fm.ascent() - fm.descent()) / 2 - k / 2, k, k), emojis.fuer(nid, z)))
        elif z.strip():
            teile.append(("t", _T(x, y, z, font, farbe)))
        x += w
    return teile


class _Zeiger:
    """1.1.76 (22.12.: „über dem Crew-Chat kommt manchmal die Windows-Ladeschlange“): Windows fragt bei jeder
    Mausbewegung nach dem Zeiger (WM_SETCURSOR). Qt antwortet darauf nicht, und seine Fenster haben keinen eigenen –
    ein Ladekreis von vorher blieb einfach stehen. Hier bekommt Windows immer den Zeiger, der gerade gilt."""
    _IDC = {Qt.CursorShape.PointingHandCursor: 32649, Qt.CursorShape.IBeamCursor: 32513,
            Qt.CursorShape.SizeAllCursor: 32646, Qt.CursorShape.SizeFDiagCursor: 32642}

    def nativeEvent(self, art, nachricht):
        try:
            m = wintypes.MSG.from_address(int(nachricht))
            if m.message == 0x20 and (m.lParam & 0xFFFF) == 1:           # WM_SETCURSOR, HTCLIENT
                w = self.childAt(self.mapFromGlobal(QCursor.pos())) or self
                winapi.zeiger_setzen(self._IDC.get(w.cursor().shape(), 32512))
                return True, 1
        except (ValueError, TypeError, RuntimeError):
            pass
        return super().nativeEvent(art, nachricht)


class _Block:
    """Eine Nachricht -> ihre gezeichneten Teile mit Lage, von oben nach unten gesetzt (y = Unterkante des bisher Gesetzten).
    folge = hängt an der Nachricht davor (gleicher Name: kein Kopf, Schiene geht oben weiter); weiter = die nächste hängt
    hier dran (Schiene geht unten weiter); kurz = Chat ist zu: lange Nachrichten und Bilder kleiner."""
    SCHNECKE = 26                                          # so viel Platz braucht die Ladeschnecke hinter dem letzten Wort

    def __init__(self, ov: "ChatOverlay", n: dict, links: float, breite: float, folge: bool, weiter: bool, kurz: bool,
                 eng: bool = False):
        self.eng = eng                                     # schon schmaler gesetzt, damit die Schnecke hinpasst
        self.ov, self.n, self.links, self.breite = ov, n, links, breite
        self.folge, self.weiter, self.kurz = folge, weiter, kurz
        self.s, self.f = ov._s, ov._f
        self.autor = channel.anzeige_name(n)               # 1.1.39: genau wie im Kanal (auch eigene)
        self.wer = n.get("farbe_autor") or (n.get("autor") or "").strip() or self.autor
        self.farbe = autor_farbe(self.wer)
        self.teile, self.y = [], 0.0
        self.zeilen_n = 0
        self.letzte = None                                 # (x hinter dem letzten Wort, Grundlinie) – für „(bearbeitet)“
        self.laedt = None                                  # Platz der Ladeschnecke hinter „Bild“

    def bauen(self) -> dict:
        n = self.n
        if nur_einladung(n):
            return self._einladung()
        s, abstand = self.s, (2 if self.folge else 9) * self.s
        self.dich = bool(n.get("antwort") and channel.antwort_an_mich(n))
        self.gesuch = channel.sucht_hilfe(n)
        # 1.3.8 (Wunsch 26.12.: Aussehen getauscht, Farben gleich): „Sucht Hilfe“ hat die Karte mit Rahmen, eine Antwort
        # an dich nur Schimmer und feinen Rahmen. Beides zugleich: die Antwort an dich geht vor.
        self.karte = bool(self.gesuch and not self.dich)
        gerahmt = self.karte or self.dich
        rand_links, self.y = self.links, abstand
        luecke = 4 * s if self.folge and gerahmt else 0.0  # Rahmen nicht an die Zeile darüber kleben
        if gerahmt:                                        # 1.3.11 (Wunsch 26.12.): eingerückt, davor ein Zeichen
            self.links, self.breite = self.links + self.ov.EINZUG * s, self.breite - self.ov.EINZUG * s
            self.y += luecke + self.ov.KARTE_LUFT * s
        if self.dich:
            self._antwort_an_dich()
        elif n.get("antwort"):
            self._zitat()
        if self.autor and not self.folge:
            self._kopf()
        self._inhalt()
        if str(n.get("id", "")).startswith("warte:") and self.letzte:
            if self.letzte[0] + self.SCHNECKE * s > self.links + self.breite and not self.eng:
                # 1.7.3: Zeile fast voll, die Ladeschnecke säße im Text -> etwas früher umbrechen
                return _Block(self.ov, n, rand_links, self.breite - self.SCHNECKE * s, self.folge, self.weiter, self.kurz, True).bauen()
            ft = QFontMetricsF(self.f["text"])
            self.laedt = (self.letzte[0] + 14 * s, self.letzte[1] - (ft.ascent() - ft.descent()) / 2)
        if n.get("bearbeitet"):
            self._bearbeitet()
        if gerahmt:
            self.y += self.ov.KARTE_LUFT * s
        return self._fertig(rand_links, luecke if self.folge else abstand + 1 * s)

    def _t(self, x: float, y: float, text: str, schrift_: str, farbe: str, **k) -> _T:
        t = _T(x, y, text, self.f[schrift_], farbe, **k)
        self.teile.append(("t", t))
        return t

    # --- Einladung: eine Zeile mit Chip
    def _einladung(self) -> dict:
        s, f, n, links = self.s, self.f, self.n, self.links
        voll = n["text"][-1]
        z = voll.lstrip("🎮").strip()
        status = z.split("–", 1)[1].strip() if "–" in z else z
        tx = channel._texte()
        # Wunsch 20.12.: „beigetreten“ violett statt blau – Blau gehört jetzt den @Erwähnungen
        farbe = GRUEN if voll.startswith(tx["beitreten"]) else ("B69CFF" if voll.startswith(tx["drin"]) else GRAU)
        fm, fk = QFontMetricsF(f["chip"]), QFontMetricsF(f["klein"])
        chip_t = ue("EINLADUNG")
        ch_b, ch_h = fm.horizontalAdvance(chip_t) + 14 * s, fm.height() + 4 * s
        y0 = 9 * s * 0.6
        rest = fk.elidedText((self.autor + " · " if self.autor else "") + status, Qt.TextElideMode.ElideRight, self.breite - ch_b - 8 * s)
        self.teile.append(("chip", QRectF(links, y0, ch_b, ch_h), farbe,
                           _T(links + 7 * s, y0 + (ch_h + fm.ascent() - fm.descent()) / 2, chip_t, f["chip"], "0B1220")))
        t = self._t(links + ch_b + 8 * s, y0 + (ch_h + fk.ascent() - fk.descent()) / 2, rest, "klein", GRAU)
        return {"key": schluessel(n), "n": n, "h": math.ceil(y0 + ch_h + 2 * s), "teile": self.teile, "farbe": farbe,
                "waehlbar": False, "y": 0, "einladung": True, "folge": False, "inhalt": t.x + t.breite + 4 * s}

    # --- über dem Text: worauf geantwortet wird, Name, Rang, Uhrzeit
    def _antwort_an_dich(self) -> None:
        """Titel im Verlauf, dahinter leise, was von dir zitiert wird."""
        s, f, links = self.s, self.f, self.links
        fk, fm_c = QFontMetricsF(f["klein"]), QFontMetricsF(f["kopf"])
        zeile_h = max(fk.height(), fm_c.height())
        mitte = self.y + zeile_h / 2
        kopf = self._t(links, mitte + (fm_c.ascent() - fm_c.descent()) / 2, ue("ANTWORT AN DICH"), "kopf", KARTE_DICH[0],
                       verlauf=KARTE_DICH[1])
        zitat = (self.n["antwort"].split(" ", 1) + [""])[1].strip()
        if zitat:
            xs = links + kopf.breite + 9 * s
            self.teile.append(("strich", QRectF(xs, mitte - fk.height() * 0.32, max(1.0, 1.2 * s), fk.height() * 0.64)))
            self.teile += zitat_teile(zitat, xs + 9 * s, mitte + (fk.ascent() - fk.descent()) / 2, f["klein"], "AFBACB",
                                      max(20 * s, self.breite * self.ov.ZITAT_BREITE - (xs - links) - 9 * s), self.n.get("antwort_id", ""))
        self.y += zeile_h + 4 * s

    def _zitat(self) -> None:
        fk = QFontMetricsF(self.f["klein"])
        # Wunsch 18.12.: Zitat nicht bis zum Rand – rechts bleibt Platz (dort sitzt beim Auswählen „↩ ANTWORTEN“)
        self.y += fk.ascent()
        self.teile += zitat_teile("↪ " + self.n["antwort"], self.links, self.y, self.f["klein"], "C3CBD6",
                                  self.breite * self.ov.ZITAT_BREITE, self.n.get("antwort_id", ""))
        self.y += fk.descent() + 2 * self.s

    def _kopf(self) -> None:
        s, f, n, wer = self.s, self.f, self.n, self.wer
        fn = QFontMetricsF(f["name"])
        self.y += fn.ascent()
        # Rang: Verlauf fast nur in der eigenen Farbe – sie sagt ja, welcher es ist
        name = self._t(self.links, self.y, fn.elidedText(self.autor, Qt.TextElideMode.ElideRight, self.breite * self.ov.ZITAT_BREITE), "name",
                       self.farbe, verlauf=namensverlauf(wer) or (
                           "FF" + hell(self.farbe, 0.15).name()[1:] if channel.farb_rang(wer) else self.farbe))
        x, mitte = self.links + name.breite + 8 * s, self.y - (fn.ascent() - fn.descent()) / 2
        rg = channel.rang(wer)
        if rg:
            x = self._rang(rg, x, mitte)
        if n.get("zeit"):
            x += self._t(x, self.y, n["zeit"], "zeit", "AEB6C2").breite + 8 * s
        if self.gesuch:
            self._gesuch_chip(x, mitte)
        self.y += fn.descent() + 1 * s

    def _rang(self, rg, x: float, mitte: float) -> float:
        """Abzeichen hinter dem Namen -> x dahinter. Wird es eng, haben Uhrzeit und „SUCHT HILFE“ Vorrang: erst nur noch das
        Level, dann gar kein Abzeichen."""
        s, sr = self.s, self.s * ranks.groesse(rg)
        fr, fl = gta_schrift(11.5 * sr, "kopf"), gta_schrift(11 * sr, "kopf")
        fm_r, fm_c = QFontMetricsF(fr), QFontMetricsF(self.f["chip"])
        hoch = fm_r.height() + 2 * sr
        rest = QFontMetricsF(self.f["zeit"]).horizontalAdvance(self.n.get("zeit") or "") + 16 * s \
            + (fm_c.horizontalAdvance(ue("SUCHT HILFE")) + 12 * s if self.gesuch else 0)
        lv, farbe = f"LV {rg.lv}", ranks.schrift_farbe(rg)
        name = ue("NEULING") if rg is ranks.NEULING else rg.name
        for stuecke in (((name, fr, farbe), (lv, fl, ranks.level_farbe(rg))), ((lv, fr, farbe),)):
            weiten = [QFontMetricsF(x_[1]).horizontalAdvance(x_[0]) for x_ in stuecke]
            breit = sum(weiten) + 5 * sr * (len(weiten) - 1) + 2 * ranks.seite(rg) * sr
            if x + breit + rest > self.links + self.breite:
                continue
            r = QRectF(x, mitte - hoch / 2, breit, hoch)
            tx, texte = r.left() + ranks.seite(rg) * sr, []
            for (t, schrift_, farbe_), w in zip(stuecke, weiten):
                texte.append(_T(tx, mitte + (fm_r.ascent() - fm_r.descent()) / 2, t, schrift_, farbe_))
                tx += w + 5 * sr
            self.teile.append(("rang", r, rg, texte))
            return r.right() + 8 * s
        return x

    def _gesuch_chip(self, x: float, mitte: float) -> None:
        """Wunsch 20.12.: Helfer-Gesuch dezent markieren – kleiner bernsteinfarbener Chip „SUCHT HILFE“"""
        s, fm = self.s, QFontMetricsF(self.f["chip"])
        t = ue("SUCHT HILFE")
        b, h = fm.horizontalAdvance(t) + 12 * s, fm.height() + 2 * s
        if x + b <= self.links + self.breite:
            r = QRectF(x, mitte - h / 2, b, h)
            self.teile.append(("chip", r, GESUCH, _T(r.left() + 6 * s, mitte + (fm.ascent() - fm.descent()) / 2, t, self.f["chip"], "1A1206")))

    # --- Text, Bilder, GIF
    def _inhalt(self) -> None:
        n, anhang = self.n, channel._texte()["anhang"]
        nid = str(n.get("id", ""))
        fotos = emojis.anhang_pfade(n.get("id", ""), bool(n.get("karte")), True) if n.get("bilder") and emojis.bilder_an() else []
        foto = fotos[0] if fotos else ""
        gif = gifs.masse(nid) if n.get("art") == "gif" and gifs.an() else None
        texte = list(n.get("text") or [])
        if foto or gif:                                    # Bild da bzw. 1.3.8 das GIF selbst: der Platzhalter entfällt
            texte = [z for z in texte if z != anhang]
        elif n.get("bilder") and emojis.bilder_an() and anhang not in texte:
            texte.append(anhang)                           # 1.1.105: Text schon da, Bild kommt noch
        platzhalter = channel.anhang_text(n)               # 1.2.0: „🖼 Bild“, „🎬 GIF“ … statt „📎 Anhang“
        ft = QFontMetricsF(self.f["text"])
        for z in (platzhalter if z == anhang else z for z in texte):
            if self._voll():
                break
            if ist_einladung(z):
                self._einladung_zeile(z)
                continue
            self._absatz(z, nid, ft)
            if z == platzhalter and self.letzte and not foto:
                self.laedt = (self.letzte[0] + 15 * self.s, self.letzte[1] - (ft.ascent() - ft.descent()) / 2)
        if gif:                                            # Wunsch 26.12.: so groß wie Smileys – allein geschickt wie die großen
            hoch = ft.height() * (1.45 if texte else 2.4)
            self.teile.append(("gif", QRectF(self.links, self.y + 2 * self.s, gif[0] / gif[1] * hoch, hoch), nid))
            self.y += hoch + 5 * self.s
            self.letzte = None
        self._fotos(fotos, ft)

    def _voll(self, dazu: int = 0) -> bool:
        """Chat ist zu und die Nachricht hat schon alle Zeilen, die ihr dort zustehen."""
        m = self.ov.MAX_ZEILEN
        return bool(self.kurz and m) and (self.zeilen_n + dazu > m if dazu else self.zeilen_n >= m)

    def _einladung_zeile(self, z: str) -> None:
        fk = QFontMetricsF(self.f["klein"])
        self.y += fk.ascent()
        self._t(self.links, self.y, fk.elidedText(z.lstrip("🎮").strip(), Qt.TextElideMode.ElideRight, self.breite), "klein", GRAU)
        self.y += fk.descent()
        self.zeilen_n += 1

    def _absatz(self, z: str, nid: str, ft: QFontMetricsF) -> None:
        """Eine Zeile aus Discord, umgebrochen."""
        s = self.s
        worte = [(emojis.fuer(nid, w) if f == BILD else w, f) for w, f in woerter(z)]
        # Nur Smileys (wie Discords „Jumbo“): groß – sonst etwas größer als die Schrift
        jumbo = bool(worte) and len(worte) <= 8 and all(f == BILD for _w, f in worte)
        ek = ft.height() * (2.4 if jumbo else 1.45)        # Wunsch 20.12.: größer, damit man sie gut erkennt
        fmc = QFontMetricsF(self.f["erw"])

        def pille(w, f):                                   # Breite von Smiley oder @Erwähnung samt Abstand (wie beim Setzen)
            leer = ft.horizontalAdvance(" ") if w.endswith(" ") else 0
            if f == BILD:
                return ek + 2 * s + leer
            return 1 * s + fmc.horizontalAdvance(w.strip()) + 16 * s + leer if self._ist_erwaehnung(w, f) else None
        zeilen = umbrechen(worte, ft, self.breite - 3 * s, pille)    # 3 px Rand: Kontur der Schrift
        if self._voll(len(zeilen)):
            zeilen = self._kuerzen(zeilen, ft, pille)
        for zeile in zeilen:
            self.zeilen_n += 1
            # Zeile mit Server-Smiley: oben/unten etwas Luft, damit das größere Bild nicht in Nachbarzeilen ragt
            luft = (ek - ft.height()) / 2 if not jumbo and any(f == BILD for _w, f in zeile) else 0.0
            self.y += luft + ft.ascent()
            self.letzte = (self._zeile(zeile, ft, fmc, ek, jumbo), self.y)
            self.y += ft.descent() + 1 * s + luft
            if jumbo:
                self.y += ek - ft.height() + 3 * s

    @staticmethod
    def _ist_erwaehnung(wort: str, farbe: str) -> bool:
        return bool(farbe == ERWAEHNUNG and wort.strip() and not any(e for _t, e in _teile(wort)))

    def _kuerzen(self, zeilen: list, ft: QFontMetricsF, pille) -> list:
        """Wunsch 18.12.: seltene lange Nachrichten nicht endlos – Rest mit „…“ (mit T steht alles da)"""
        zeilen = zeilen[:max(1, self.ov.MAX_ZEILEN - self.zeilen_n)]
        ende = list(zeilen[-1])
        farbe = ende[-1][1] if ende and ende[-1][1] not in (BILD, ERWAEHNUNG) else WEISS
        while ende and sum(pille(w, f) or ft.horizontalAdvance(w) for w, f in ende) + ft.horizontalAdvance(" …") > self.breite:
            ende.pop()
        return zeilen[:-1] + [ende + [("…", farbe)]]

    def _zeile(self, zeile: list, ft: QFontMetricsF, fmc: QFontMetricsF, ek: float, jumbo: bool) -> float:
        """Wörter, Smileys und @Erwähnungen nebeneinander -> x hinter dem letzten"""
        s, x, y = self.s, self.links, self.y
        mitte = y - (ft.ascent() - ft.descent()) / 2
        for wort, farbe in zeile:
            if farbe == BILD:                              # Server-Smiley als Bild, mittig auf der Zeile (Wunsch 20.12.)
                r = QRectF(x + 1 * s, y - ft.ascent() + 2 * s if jumbo else mitte - ek / 2, ek, ek)
                self.teile.append(("bild", r, wort.strip()))
                x = r.right() + 1 * s + (ft.horizontalAdvance(" ") if wort.endswith(" ") else 0)
            elif self._ist_erwaehnung(wort, farbe):        # Wunsch 20.12.: kompakte Pille in normaler Schreibweise
                b, h = fmc.horizontalAdvance(wort.strip()) + 16 * s, fmc.height() + 2 * s
                r = QRectF(x + 1 * s, mitte - h / 2, b, h)
                self.teile.append(("erw", r, _T(r.left() + 8 * s, mitte + (fmc.ascent() - fmc.descent()) / 2, wort.strip(),
                                                self.f["erw"], ERWAEHNUNG_TEXT)))
                x = r.right() + ft.horizontalAdvance(" ")
            else:
                for stueck, emo in _teile(wort):
                    t = _T(x, y, stueck, self.f["text"], farbe, emoji=emo)
                    if stueck.strip():
                        self.teile.append(("t", t))
                    x += t.breite
        return x

    def _fotos(self, pfade: list, ft: QFontMetricsF) -> None:
        """Wunsch 20.12.: Bild als Vorschau unter dem Text – zu: höchstens ~5 Zeilen hoch, mit T größer. Mehrere Bilder
        (Discords Raster) nebeneinander in gleicher Höhe, zusammen nie breiter als der Chat."""
        masse = [(p, m) for p in pfade for m in [self.ov._foto_masse(p)] if m]
        if not masse:
            return
        s, luecke = self.s, 4 * self.s
        hoch = min(ft.height() * (5.5 if self.kurz else 9.0), min(m[1] for _p, m in masse) * 1.6)
        platz = self.breite - 3 * s - luecke * (len(masse) - 1)
        hoch = min(hoch, platz / sum(m[0] / m[1] for _p, m in masse))
        self.y += 3 * s
        x = self.links
        for p, m in masse:
            b = m[0] / m[1] * hoch
            self.teile.append(("foto", QRectF(x, self.y, b, hoch), p))
            x += b + luecke
        self.y += hoch + 3 * s
        self.letzte = None

    def _bearbeitet(self) -> None:
        """Wunsch 20.12.: „(bearbeitet)“ abgesetzt – klein, kursiv, grau; hinter dem letzten Wort, sonst eigene Zeile"""
        s, f = self.s, QFont(self.f["klein"])
        f.setItalic(True)
        fm, t = QFontMetricsF(f), ue("(bearbeitet)")
        if self.letzte and self.letzte[0] + 6 * s + fm.horizontalAdvance(t) <= self.links + self.breite:
            self.teile.append(("t", _T(self.letzte[0] + 6 * s, self.letzte[1], t, f, "9AA3AF")))
            return
        self.y += fm.ascent()
        self.teile.append(("t", _T(self.links, self.y, t, f, "9AA3AF")))
        self.y += fm.descent() + 1 * s

    # --- Rahmen, Schiene, Zeichen davor
    def _fertig(self, rand_links: float, oben: float) -> dict:
        s, n, links, teile = self.s, self.n, self.links, self.teile
        h = math.ceil(self.y + 2 * s)
        inhalt = max([t[1].x + t[1].breite for t in teile if t[0] == "t"]
                     + [t[1].right() for t in teile if t[0] in ("bild", "erw", "foto", "gif", "chip", "rang")], default=links) + 4 * s
        # Karte bzw. Schimmer so breit wie ihr Inhalt, nie über den Chat hinaus
        rechts = min(self.ov.width() - 2 * s, max(inhalt + 8 * s, links + 0.45 * self.breite))
        if self.karte:
            teile.insert(0, ("karte", QRectF(links - 12 * s, oben - 1 * s, rechts - links + 12 * s, h - oben)))
        else:
            unten = float(h) if self.weiter else h - 1 * s
            teile.insert(0, ("schiene", QRectF(links - 11 * s, oben, 3 * s, max(4 * s, unten - oben)), self.farbe, self.folge, self.weiter))
        if self.dich:                                      # die Schiene links bleibt
            teile.insert(0, ("dich", QRectF(links - 8 * s, oben + 1 * s, rechts - links + 8 * s, max(6 * s, h - oben - 4 * s))))
        if self.karte or self.dich:
            inhalt, k = rechts, self.ov.ZEICHEN * s
            mitte = oben + ((h - 1 * s if self.karte else h - 3 * s) - oben) / 2
            teile.append(("zeichen", QRectF(rand_links - 11 * s, mitte - k / 2, k, k), "antwort" if self.dich else "hand"))
        return {"key": schluessel(n), "n": n, "h": h, "teile": teile, "farbe": self.farbe,
                "waehlbar": bool(self.autor and n.get("id")), "y": 0, "einladung": False, "folge": self.folge, "inhalt": inhalt,
                "laedt": self.laedt, "gifs": [t for t in teile if t[0] == "gif"]}


class ChatOverlay(_Zeiger, QWidget):
    """Crew-Kanal über GTA: rechts unter der Geld-Anzeige, klickt durch, nimmt nie den Fokus. Der Hub zeigt es nur,
    solange GTA (oder die T-Eingabe) vorne ist. Sichtbar über GTA in „Vollbild ohne Rand“ / Fenster."""
    LETZTE = 14
    SICHTBAR = 60000             # so lange bleibt eine neue Nachricht voll sichtbar (Wunsch 19.12.: 1 min) …
    AUSBLENDEN = 2500            # … dann blendet sie so weich aus …
    RUHE = 0.42                  # … bis auf diese Deckkraft: alte Nachrichten bleiben grau lesbar (Wunsch 18.12.) …
    ALT_GROESSE = 0.78           # … und werden so viel kleiner (neue fallen auf, alte nehmen weniger Platz)
    MAX_ZEILEN = 0               # ohne T kürzen nach so vielen Zeilen – 0 = nie (Wunsch 20.12.: Nachrichten immer ganz)
    OFFEN_AUF = 260              # ms: T auf -> alte Nachrichten wachsen so weich auf und werden bunt (19.12.: war 180)
    OFFEN_ZU = 220               # ms: T zu -> Nachrichten schrumpfen so weich zurück (19.12.: war 160)
    TEXT_BREITE = 1.0            # Nachrichten höchstens so breit (Anteil der Chat-Fläche) – lange brechen um
    # Blättern gleitet (1.1.74, Wunsch 22.12.: ↑ halten – der Chat flog leer vorbei): gleichmäßiges Tempo, am Ende sanft
    SCROLL_TEMPO = 0.7           # px je ms (× Skalierung) – so schnell läuft der Chat höchstens beim Halten von ↑/↓
    SCROLL_AUS = 70              # ms: so weich läuft er aus
    SCROLL_WEIT = 450            # ms: weite Sprünge (Bild↑, Mausrad) holt er etwa so schnell auf
    SCROLL_VORRAT = 90           # px (× Skalierung): Taste gehalten -> nächster Schritt erst, wenn nur noch so viel fehlt
    TASTE_TAKT = 75              # ms: gehaltene Taste wandert höchstens so oft, solange nichts gleitet
    KANTE_WEICH = 34             # px (× Skalierung): oben/unten blenden Nachrichten so weich aus statt abzureißen
    OBEN_OFFEN = 13              # % der GTA-Höhe: mit T ragt der Chat bis hier hinauf (sonst „oben“ = 26 %)
    KARTE_LUFT = 7               # Karte „Sucht Hilfe“ / Rahmen „Antwort an dich“: Luft oben/unten (× Maßstab)
    EINZUG = 18                          # „Sucht Hilfe“ und Antworten an dich: so weit eingerückt …
    ZEICHEN = 16                         # … und so groß ist das Zeichen davor
    ZITAT_BREITE = 0.92          # Antwort-Zitat / Name höchstens so breit (Anteil)
    PUNKT_PULS = 4000            # eingeklappt (F7): so lange pulsiert der Punkt nach einer neuen Nachricht
    EINBLENDEN = 380
    MELDUNG = 5000               # „Gesendet …“ oben so lange

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("GTA Hub Kanal")
        self.offen = False                       # Eingabe (T) offen: alles sichtbar, Maus geht
        self.eingabe = None                      # ChatEingabe (für Mausklicks)
        self.ende = None                         # Verlauf: Schlüssel der untersten gezeigten Nachricht (None = neueste)
        self._gefiltert = []                     # alle Nachrichten fürs Overlay (Einladungen: nur die neueste)
        self._bcache, self._bgeo = {}, None      # fertige Blöcke (mit Bild) je Nachricht
        self._neuere = 0                         # beim Blättern: so viele neuere stehen unten drunter
        self._gemerkt = None                     # 28.12.: hier stand der Chat beim Raustabben -> beim nächsten T wieder dort
        self._pfeil, self._pfeil_hover = QRectF(), False   # Knopf „nach unten“ (zuletzt gemalt)
        self._max_id = 0
        self._lade_bis = 0.0                     # ältere werden gerade nachgeladen (bis)
        self._info = ("", "", 0.0)               # kurzer Hinweis oben (Text, Farbe, bis)
        self._hover = ""
        self._rad = 0
        self._klick = False
        self._dunkel_seit = 0.0                  # Eingabe offen: dunkle Fläche hinter dem Chat blendet ein
        self._zu_seit = 0.0                      # Eingabe gerade zu: alte Nachrichten schrumpfen zurück
        self._unten = 0.0                        # Unterkante der untersten Nachricht (Aufbau von unten)
        self._scroll_alt = None                  # Lage vor dem Blättern (key -> y) – daraus wird ein weiches Gleiten
        self._scroll_von, self._scroll_seit = 0.0, 0.0
        self._streifen = None                    # alles, was _nachbar zum Bauen eines Blocks braucht
        self._schritt_um = 0.0                   # letzter Schritt einer gehaltenen Taste
        self.ausblenden = channel.alte_ausblenden()
        self.auswahl = ""                        # Schlüssel der Nachricht, auf die geantwortet wird
        self.gesendet_um = 0.0                   # Eingabe hat gesendet -> Meldung oben zeigen
        self.eingeklappt = channel.eingeklappt()   # F7: nur ein dezenter Punkt, der neue Nachrichten anzeigt
        self._geklappt_um = clock.jetzt()
        self._n = []
        self._erst = {}                          # Schlüssel -> zuerst gesehen (ms)
        self._kanal = None
        self._bloecke = []
        self._geo = None
        self._s = 1.0
        self._sig = None
        self._meldung = ("", "", 0.0)
        self._schub = []                         # 1.2.3: Neues rutscht über der wartenden ein (siehe _einschieben)
        self._unter = {}                         # eigene Nachricht -> die Nachricht, unter der sie schon stand
        self._warte = []                         # Wunsch 21.12.: gerade abgeschickt, noch nicht im Kanal (blass + Schnecke)
        self._warte_nr = 0
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._bildtakt = 16                      # ms je Bild beim Animieren, so schnell wie der Monitor (ein Bild kostet unter 1 ms)
        self._uhr.timeout.connect(self._tick)

    # --- Lage ---------------------------------------------------------------------------------------------------
    groesse = None                               # Vorschau: eigene Werte statt der gespeicherten

    def fliegen(self, text: str, kasten=None) -> None:
        """Nachricht, die der Hub selbst schickt (Einladung erfragen): 1.1.80 gleitet sie vom Kasten oben über GTA
        (kasten) auf ihren Platz im Chat. Kein Kasten oder Chat nicht zu sehen -> wie jede andere Nachricht unten
        einreihen (blass, mit Ladeschnecke)."""
        if kasten is None or not kasten.isVisible() or not self.isVisible() or self.eingeklappt or self.offen:
            self.ausstehend(text)
            return
        if not hasattr(self, "_flug"):
            self._flug = ChatFlug(self)
        # 1.1.66: der Chat macht zuerst weich Platz, dann landet die Nachricht genau auf ihrer Zeile
        jetzt = clock.jetzt()
        self._landung = {"key": f"warte:{self._warte_nr + 1}", "von": jetzt + ChatFlug.PLATZ_AB, "an": jetzt + ChatFlug.ANKUNFT}
        self.ausstehend(text)
        if not self._flug.starten(kasten):
            self._landung = None                         # ohne Flug: normal einblenden
            self._erst[f"warte:{self._warte_nr}"] = jetzt

    _landung = None                              # fliegende Nachricht: {"key", "von" (Platz machen), "an" (Ankunft)}

    def landeplatz(self):
        """Fliegende Nachricht -> (Bild, Zielecke auf dem Bildschirm, Deckkraft am Ziel, Breite des Inhalts) oder None.
        Dieselbe Rechnung wie in paintEvent – dort zeichnet der Chat sie nach der Landung."""
        l, unten = self._landung, self._unten
        if not l or self.eingeklappt:
            return None
        for b in reversed(self._bloecke):
            if b["key"] == l["key"]:
                bild = b.get("bild") or self._block_bild(b)
                ecke = self.mapToGlobal(QPoint(0, round(unten - b["h"]) - b["rand"]))
                return bild, ecke, 0.5 if str(b["key"]).startswith("warte:") else 1.0, b.get("inhalt", self.width())
            f = self._zustand(b, clock.jetzt())[2]
            unten -= b["h"] * (self.ALT_GROESSE + (1 - self.ALT_GROESSE) * f)
        return None

    def _landung_platz(self, key: str, jetzt: float) -> float:
        """Anteil der Höhe, den die landende Nachricht schon einnimmt (0 … 1) – der Chat darüber rutscht weich hoch."""
        l = self._landung
        if not l or key != l["key"]:
            return 1.0
        a = max(0.0, min(1.0, (jetzt - l["von"]) / ChatFlug.PLATZ))
        return a * a * a * (a * (6 * a - 15) + 10)

    def flaeche(self, r, offen=None) -> tuple:
        """GTA-Innenbereich (x, y, b, h) -> Lage des Overlays: rechts, unter der Geld-Anzeige. Breite, Höhe und
        Abstand oben stellt man auf der Seite Crew ein („Chat-Größe“, % des GTA-Bilds). offen: Fläche mit T
        (None = wie gerade)."""
        offen = self.offen if offen is None else offen
        x, y, b, h = r
        g = self.groesse or channel.overlay_groesse()
        w = max(240, int(b * g["breite"] / 100))
        hh = max(160, int(h * g["hoehe"] / 100))
        oben = int(h * g["oben"] / 100)
        if offen and g["oben"] > self.OBEN_OFFEN:   # Wunsch 20.12.: mit T nach oben größer – unten bleibt
            mehr = oben - int(h * self.OBEN_OFFEN / 100)
            oben, hh = oben - mehr, hh + mehr
        return x + b - w - max(6, int(b * 0.004)), y + oben, w, hh

    def platzieren(self, r) -> None:
        self._gta_r = r                          # für den F7-Hinweis: halbe Höhe des GTA-Bilds
        # 1.1.52 (Wunsch 21.12.: beim Schließen von T flackert es / unten kurz abgeschnitten): das Fenster hat IMMER
        # die große Fläche (wie mit T). Vorher wurde es bei T auf/zu umgesetzt – Windows zeigte dann kurz das alte
        # Bild an der neuen Stelle (auf langsamen PCs bis ~1 s). Jetzt gleitet nur die obere Kante im Bild.
        geo = self.flaeche(r, offen=True)
        self._oben_zu = max(0, self.flaeche(r, offen=False)[1] - geo[1])
        g = self.groesse or channel.overlay_groesse()
        s = max(0.6, r[3] / 1080 * g["schrift"] / 100)
        if geo == self._geo and s == self._s:
            return
        self._geo, self._s = geo, s
        self.setGeometry(*geo)
        self._bauen()

    def showEvent(self, e) -> None:
        hz = self.screen().refreshRate() if self.screen() else 60
        self._bildtakt = max(4, min(16, int(1000 / max(60, hz))))
        self._uhr.start(250)
        super().showEvent(e)
        if self._klick:
            self._klickbar(True)

    def hideEvent(self, e) -> None:
        self._uhr.stop()
        winapi.vorrang(False)
        super().hideEvent(e)

    # --- Inhalt -------------------------------------------------------------------------------------------------
    def inhalt(self, stand=None) -> None:
        d = channel.daten
        n = channel.verlauf()
        jetzt = clock.jetzt()
        if d["kanal"] != self._kanal:            # neuer Kanal / Start: Vorhandenes gilt als gelesen (kein Aufblitzen)
            self._kanal = d["kanal"]
            self._erst = {schluessel(x): jetzt - self.SICHTBAR - self.AUSBLENDEN for x in n}
            self._max_id = max((_nr(x) for x in n), default=0)
            self.ende = None
        alt = jetzt - self.SICHTBAR - self.AUSBLENDEN
        # Discord ersetzt eine gerade gesendete Nachricht (vorläufige Kennung) durch die echte: Zeit übernehmen,
        # sonst blendet sie neu ein bzw. gilt als „ältere“ und verschwindet sofort
        neu_k = {schluessel(x) for x in n}
        weg = {_inhalt(x): self._erst[schluessel(x)] for x in self._n
               if schluessel(x) not in neu_k and schluessel(x) in self._erst}
        eigene = [w["id"] for w in self._warte]          # 1.2.3: standen bis eben ganz unten
        hoehe = sum(b["h"] for b in self._bloecke if b["key"] in eigene)
        warte_neu = self._warte_pruefen(n, jetzt)
        frisch = set()
        ton = ""
        for x in n:
            k = schluessel(x)
            if k not in self._erst:
                nr = _nr(x)
                if _inhalt(x) in weg:
                    self._erst[k] = weg.pop(_inhalt(x))
                else:
                    self._erst[k] = alt if nr and nr < self._max_id else jetzt   # nachgeladene ältere blitzen nicht auf
                    if self._erst[k] == jetzt:
                        frisch.add(k)
                    if self._erst[k] == jetzt and not channel.von_mir(x) and not (
                            self.gesendet_um and jetzt - self.gesendet_um < 8000 and not channel.ich):
                        if channel.an_mich(x) or ton == "erwaehnt":
                            ton = "erwaehnt"
                        elif channel.sucht_hilfe(x) or ton == "gesuch":
                            ton = "gesuch"               # Wunsch 20.12.: jemand sucht Helfer (LF3 coke …)
                        else:
                            ton = "neu"
                self._max_id = max(self._max_id, nr)
        self._ton(ton, jetzt)
        if n == self._n and getattr(self, "_estand", -1) != emojis.stand:
            self._bauen()                                # Wunsch 20.12.: neues Smiley-Foto -> gleich als Bild zeigen
        if n == self._n and (warte_neu or self._aussehen != channel.aussehen_stand):
            self._bauen()                                # 1.1.92: Farbe/Rang erst nachträglich bekannt -> gleich zeigen
        self._aussehen = channel.aussehen_stand
        if n != self._n:
            aelter = bool(n and self._n and _nr(n[0]) and _nr(n[0]) < _nr(self._n[0]))
            nah = self.offen and self.ende is not None and 0 < self._neuere <= self.KLEBEN and not self.auswahl \
                and bool(frisch) and jetzt - self._blaettern_um > self.KLEBEN_RUHE
            self._n = n
            if self._lade_bis and aelter:
                self._lade_bis = 0.0
                self._info = (ue("Ältere Nachrichten geladen – ↑ weiter"), TUERKIS, jetzt + 2000)
            self._bauen()
            if nah:                              # 28.12.: nur ein bis drei hochgeblättert -> von selbst zur neuesten
                self._ende_setzen(None)
            if eigene and frisch:
                self._einschieben(frisch, [self._wechsel.get(k, k) for k in eigene], hoehe, jetzt)
        if self._lade_bis and jetzt > self._lade_bis:
            self._lade_bis = 0.0
            self._info = (ue("Keine älteren Nachrichten"), GRAU, jetzt + 2500)
        m = (channel.meldung, channel.meldung_art)
        if self.gesendet_um and m[0] and m[:2] != self._meldung[:2] and jetzt - self.gesendet_um < 20000:
            self._meldung = (m[0], m[1], jetzt)
        self._tick(erzwingen=True)

    SCHUB = 300                                  # ms: so lange geht der Platz über der wartenden Nachricht auf
    SCHUB_VOR = 130                              # ms: erst dann blendet die neue darin ein (sonst läge sie auf der eigenen)
    _wechsel = {}                                # wartende -> echte Nachricht (letztes _warte_pruefen)

    def _einschieben(self, frisch: set, eigene: list, hoehe: float, jetzt: float) -> None:
        """1.2.3 (Wunsch 24.12.): Schreibt jemand, während deine Nachricht noch unterwegs ist, bleibt deine ganz unten
        stehen. Darüber geht weich Platz auf, die älteren gleiten hoch, dann blendet die neue ein."""
        keys = [b["key"] for b in self._bloecke]
        letzte = max((keys.index(k) for k in eigene if k in keys), default=-1)
        neu = [i for i in range(letzte) if keys[i] in frisch]
        if not neu:
            return
        d = sum(b["h"] for b in self._bloecke[neu[0]:letzte + 1]) - hoehe
        self._schub.append({"key": keys[neu[0]], "d": d, "seit": jetzt})
        for i in neu:
            self._erst[keys[i]] = jetzt + self.SCHUB_VOR

    def _schub_rest(self, key: str, jetzt: float) -> float:
        """So weit liegt alles über dieser Nachricht noch tiefer als am Ende."""
        rest = 0.0
        for x in self._schub:
            if x["key"] == key:
                a = max(0.0, min(1.0, (jetzt - x["seit"]) / self.SCHUB))
                rest += x["d"] * (1 - a * a * a * (a * (6 * a - 15) + 10))
        return rest

    _aussehen = 0                                # channel.aussehen_stand beim letzten Zeichnen
    TON_ABSTAND = 1500                           # ms: der leise „Plopp“ höchstens so oft (Schwall = ein Ton)
    _ton_um = 0.0

    def _ton(self, art: str, jetzt: float) -> None:
        """Wunsch 20.12.: sehr dezenter Ton bei neuen Nachrichten, markanter bei @Erwähnung / Antwort an dich.
        Eigene Nachrichten klingen nicht. Mit F7 zugeklappt klingt alles gedämpft."""
        if not art or not channel.ton_an():
            return
        from Lib import sounds
        dumpf = self.eingeklappt and not self.offen
        if art == "erwaehnt":
            sounds.chat_erwaehnt(dumpf)
        elif art == "gesuch":
            sounds.chat_gesuch(dumpf)
        elif jetzt - self._ton_um >= self.TON_ABSTAND:
            sounds.chat_neu(dumpf)
        else:
            return
        self._ton_um = jetzt

    def _liste(self) -> list:
        """Alle Nachrichten fürs Overlay (alt -> neu); von den reinen Einladungen nur die neueste."""
        n = self._n
        letzte = next((i for i in range(len(n) - 1, -1, -1) if nur_einladung(n[i])), -1)
        liste = [x for i, x in enumerate(n) if not nur_einladung(x) or i == letzte]
        for k, ueber in self._unter.items():             # 1.2.3: stand sie schon unter einer anderen, bleibt sie dort
            i = next((i for i, x in enumerate(liste) if schluessel(x) == k), -1)
            j = next((j for j, x in enumerate(liste) if schluessel(x) == ueber), -1)
            if 0 <= i < j:
                liste.insert(j, liste.pop(i))
        return liste + self._warte

    WARTE_MAX = 25000                            # ms: spätestens dann weg (Senden hat nicht geklappt)

    def ausstehend(self, text: str, bild: bool = False) -> None:
        """Wunsch 21.12.: abgeschickte Nachricht sofort unten zeigen – blass, mit kleiner Ladeschnecke –, bis sie
        wirklich im Kanal steht. Dann tritt die echte an ihre Stelle (gleiche Einblendzeit, kein zweites Aufblitzen)."""
        roh = " ".join((text or "").split())
        text = channel.namen_fest(roh) or (ue("🖼 Bild") if bild else "")
        if not text:
            return
        self._warte_nr += 1
        # 1.1.39: mit dem Namen, unter dem deine letzte Nachricht im Kanal steht (Server-Spitzname) – so sieht die
        # wartende genauso aus wie die echte danach. Noch keine eigene im Spiegel: Rockstar-Name, dann Discord-Name.
        zuletzt = next((x.get("autor", "") for x in reversed(self._n) if channel.von_mir(x)), "")
        autor = zuletzt or channel.rockstar_name() or channel.ich or ue("Du")
        w = {"id": f"warte:{self._warte_nr}", "autor": autor, "text": [text], "zeit": "", "seit": clock.jetzt(),
             "farbe_autor": zuletzt, "roh": roh, "bild": bild}
        self._warte.append(w)
        # 1.1.66: fliegt sie noch, erst bei der Ankunft einblenden (ihr Platz entsteht schon vorher)
        # 1.1.104: sonst gleich im ersten Bild ganz da, ohne Einblenden – hängt der PC danach kurz, sieht man sie trotzdem
        self._erst[w["id"]] = self._landung["an"] if self._landung and self._landung["key"] == w["id"] \
            else clock.jetzt() - self.EINBLENDEN
        self.ende = None
        self._bauen()
        self._tick(erzwingen=True)

    def ausstehend_weg(self) -> None:
        """Doch nicht abgeschickt: die zuletzt gezeigte wartende Nachricht wieder weg."""
        if self._warte:
            self._erst.pop(self._warte.pop()["id"], None)
            self._bauen()
            self._tick(erzwingen=True)

    def _warte_pruefen(self, n: list, jetzt: float) -> bool:
        """Wartende abhaken: echte eigene Nachricht mit gleichem Text da -> sie übernimmt die Einblendzeit.
        Senden fehlgeschlagen oder zu lange -> weg. True = etwas geändert."""
        self._wechsel = {}
        if not self._warte:
            return False
        def norm(x):
            return " ".join(" ".join(x.get("text") or []).split()).casefold()

        def gleich(x, w):
            """Dieselbe Nachricht? Discord macht aus „:D“ ein 😄 -> ohne Smileys vergleichen (1.1.75)."""
            if w["bild"] and not w["roh"]:
                return channel.von_mir(x) and (bool(x.get("bilder")) or x.get("text") == [channel._texte()["anhang"]])      # lädt noch
            if norm(x) == norm(w) or (norm(w) and norm(w) in norm(x)):
                return True
            kx, kw = (emojis.kern(" ".join(m.get("text") or [])) for m in (x, w))
            return kx == kw and (bool(kw) or channel.von_mir(x))   # nur Smileys: muss von dir sein
        alt = {schluessel(x) for x in self._n}
        # 1.1.34: nach dem TEXT zuordnen, nicht nach dem Namen – heißt man im Kanal anders als in Discord unten links
        # (Anzeigename), fand der Hub die eigene Nachricht nicht und die blasse blieb 25 s neben der echten stehen
        neu = [x for x in n if schluessel(x) not in alt and not nur_einladung(x)]
        neu.sort(key=lambda x: not channel.von_mir(x))             # eigene zuerst
        # 1.7.5: Macht Discord aus dem Text etwas anderes (Erwähnung, Link), passt er nicht mehr – dann zählt: neu, von dir und
        # zu keiner wartenden gehörig. Sonst drehte sich die Schnecke neben der echten Nachricht weiter
        juengste = max((channel._nr(x) for x in self._n), default=0)
        eigene = [x for x in neu if juengste and channel._nr(x) > juengste and channel.von_mir(x)
                  and not any(gleich(x, w) for w in self._warte)]
        bleibt, geaendert = [], False
        for w in self._warte:
            passend = [x for x in neu if gleich(x, w)]
            treffer = passend[0] if passend else eigene.pop(0) if eigene else None
            if treffer is not None:
                neu.remove(treffer)
                self._erst[schluessel(treffer)] = self._erst.pop(w["id"], jetzt)
                self._wechsel[w["id"]] = schluessel(treffer)
                if self._n:
                    self._unter = dict(list(self._unter.items())[-20:])
                    self._unter[schluessel(treffer)] = schluessel(self._n[-1])
                if self._landung and self._landung["key"] == w["id"]:    # schon im Kanal, fliegt aber noch
                    self._landung["key"] = schluessel(treffer)
                geaendert = True
                # eindeutig und nicht nur „ok“: unter diesem Namen schreibst du -> merken (Name, Ton, Erwähnungen)
                if not channel.von_mir(treffer) and len(passend) == 1 and len(norm(w)) >= 4 \
                        and norm(w) in norm(treffer):
                    channel.ich_lernen(treffer.get("autor", ""))
            elif jetzt - w["seit"] > self.WARTE_MAX or any(w["roh"] == t for t, _b in channel.nicht_raus) or (
                    not channel.sendet and channel.meldung_art in ("fehler", "warn") and jetzt - w["seit"] > 1500):
                self._erst.pop(w["id"], None)
                geaendert = True
            else:
                bleibt.append(w)
        self._warte = bleibt
        return geaendert

    def waehlbar(self) -> list:
        """Nachrichten zum Antworten, neueste zuerst (nur mit Autor und ID) – auch ältere als die gezeigten."""
        return [x for x in reversed(self._gefiltert)
                if (x.get("autor") or "").strip() and x.get("id") and not nur_einladung(x)]

    def autoren(self) -> list:
        """Wen man hier erwähnen kann, zuletzt geschrieben zuerst. Bots und alles, was kein Name ist, bleiben draußen."""
        erg = []
        for x in reversed(self._n or channel.daten["nachrichten"]):
            a = (x.get("autor") or "").strip()
            if a and a not in erg and len(a) <= NAME_MAX and "\n" not in a and not (x.get("aushang") or x.get("sitzung")):
                erg.append(a)
        return erg

    KLEBEN = 3                                   # so wenige Nachrichten hochgeblättert zählt noch als „unten“

    def setzen(self, offen=None, auswahl=None, merken: bool = False) -> None:
        """merken (beim Zumachen): nur rausgetabbt – beim nächsten Öffnen steht der Chat wieder an derselben Stelle.
        Dazwischen zeigt er wie immer die neuesten, sonst verpasst man beim Spielen etwas."""
        if offen is not None and offen != self.offen:
            if not offen:
                self._gemerkt = self.ende if merken and self._neuere > self.KLEBEN else None
                self._pfeil_hover = False
            self.offen = offen
            if offen and self._gemerkt in {schluessel(x) for x in self._gefiltert}:
                self.ende = self._gemerkt
                channel.verlauf_setzen(True)
            if offen:
                winapi.vorrang(True)
            self._klickbar(offen)
            self._dunkel_seit = clock.jetzt() if offen else 0.0
            self._zu_seit = 0.0 if offen else clock.jetzt()
            if not offen:                        # Eingabe zu: wieder unten, Browser wieder ganz nach unten
                self._hover = ""
                self._zu_sprung = True           # 1.1.52: nicht durch alle älteren gleiten – kurz nachrutschen
                self._ende_setzen(None)
                if self._scroll_alt is None:     # war gar nicht geblättert: nichts nachzurutschen
                    self._zu_sprung = False
            # (Fenster bleibt gleich groß – mit T gleitet nur die obere Kante hoch, siehe _oben_rand)
            self._bauen()                        # mit T: lange Nachrichten ganz, ohne T: gekürzt
            self._bilder_fertig()                # 19.12.: erst alles fertig zeichnen, DANN läuft die Animation los
            if offen:                            # (sonst fehlen ihr die ersten Bilder – sah nach zu wenig FPS aus)
                self._dunkel_seit = clock.jetzt()
            else:
                self._zu_seit = clock.jetzt()
        if auswahl is not None:
            self.auswahl = auswahl
            if auswahl:
                self._zeigen(auswahl)
            elif self.ende is not None and self.ende != self._gemerkt:
                self._ende_setzen(None)
        if self.offen:
            self._gemerkt = None
        self._tick(erzwingen=True)

    # --- Verlauf (blättern) ---------------------------------------------------------------------------------------
    def _ende_index(self) -> int:
        keys = [schluessel(x) for x in self._gefiltert]
        return keys.index(self.ende) if self.ende in keys else len(keys) - 1

    def _ende_setzen(self, i) -> None:
        """Unterste gezeigte Nachricht (Index) – None oder die neueste = wieder unten (live)."""
        if i is None or i >= len(self._gefiltert) - 1:
            neu = None
        else:
            neu = schluessel(self._gefiltert[max(0, i)])
        if neu == self.ende:
            return
        if not self.offen:                       # T gerade zu: gleich unten, rutscht nur sanft nach (siehe paintEvent)
            self._scroll_alt = {}
            self.ende = neu
            channel.verlauf_setzen(neu is not None)
            self._bauen()
            return
        jetzt = clock.jetzt()
        von, lage = self._ende_index(), self._unten + self._scroll_rest(jetzt)
        self.ende = neu
        channel.verlauf_setzen(neu is not None)
        self._bauen()
        if not self._streifen:
            return
        # Alle Nachrichten sind ein durchgehender Streifen: so weit liegt er noch neben seiner neuen Lage
        nach = self._ende_index()
        d = lage - self._unten - sum(self._nachbar(j)["h"] for j in range(nach + 1, von + 1)) \
            + sum(self._nachbar(j)["h"] for j in range(von + 1, nach + 1))
        weit = 1.5 * self.height()
        self._scroll_von = max(-weit, min(weit, d))
        self._scroll_seit = jetzt if abs(d) >= 1 else 0.0
        if self._uhr.isActive() and self._uhr.interval() != self._bildtakt:
            self._uhr.setInterval(self._bildtakt)            # sofort flüssig, nicht erst beim nächsten Takt

    def _nachbar(self, i: int) -> dict:
        """Block der Nachricht i (gemerkt) – auch für die, die beim Gleiten nur kurz durchs Bild laufen."""
        liste, keys, folge, letzter, links, breite, kurz = self._streifen
        weiter = i + 1 < len(liste) and folge[i + 1]
        ck = (keys[i], _inhalt_sig(liste[i]), folge[i], weiter, _name_sig(liste[i].get("autor", "")), kurz)
        b = self._bcache.get(ck)
        if b is None:
            b = self._bcache[ck] = self._block(liste[i], links, breite, folge[i], weiter, kurz)
        b["letzter"] = letzter[i]
        return b

    def weiter_halten(self) -> bool:
        """Gehaltene Taste: darf jetzt der nächste Schritt kommen? Sonst liefe das Ziel dem Bild davon."""
        jetzt = clock.jetzt()
        rest = abs(self._scroll_rest(jetzt))
        if rest > self.SCROLL_VORRAT * self._s or (rest < 1 and jetzt - self._schritt_um < self.TASTE_TAKT):
            return False
        self._schritt_um = jetzt
        return True

    def _zeigen(self, key: str) -> None:
        """Gewählte Nachricht muss zu sehen sein: nach unten bzw. Stück für Stück nach oben blättern."""
        if any(b["key"] == key and not b.get("teil") for b in self._bloecke):
            return                               # (oben nur angeschnitten zählt nicht – ganz ins Bild holen)
        keys = [schluessel(x) for x in self._gefiltert]
        if key not in keys:
            return
        i, e = keys.index(key), self._ende_index()
        if i > e:
            self._ende_setzen(i)
            return
        while e > i and not any(b["key"] == key and not b.get("teil") for b in self._bloecke):
            e -= 1
            self._ende_setzen(e)

    def _scroll_rest(self, jetzt: float) -> float:
        """Versatz, der vom letzten Blättern noch übrig ist. Das Tempo hängt nur vom Rest ab: kommt beim Halten der
        Taste ein Schritt dazu, läuft der Chat einfach gleich schnell weiter statt neu anzusetzen."""
        if not self._scroll_seit:
            return 0.0
        dt, d = max(0.0, jetzt - self._scroll_seit), abs(self._scroll_von)
        tempo = max(self.SCROLL_TEMPO * self._s, d / self.SCROLL_WEIT)
        knie = tempo * self.SCROLL_AUS
        t1 = max(0.0, d - knie) / tempo
        rest = d - tempo * dt if dt < t1 else min(d, knie) * math.exp((t1 - dt) / self.SCROLL_AUS)
        if rest < 0.4:
            self._scroll_seit = 0.0
            return 0.0
        return math.copysign(rest, self._scroll_von)

    def ganz_oben(self) -> bool:
        if not (self._bloecke and self._gefiltert):
            return False
        b = self._bloecke[0]                             # oben nur angeschnitten: erst noch dorthin blättern
        return b["key"] == schluessel(self._gefiltert[0]) and not b.get("teil")

    _blaettern_um = 0.0
    KLEBEN_RUHE = 1200                           # ms nach dem letzten Blättern: vorher zieht ihn keine neue Nachricht runter

    def nach_unten(self) -> None:
        """Pfeil unten: direkt zur neuesten Nachricht."""
        if self.auswahl and self.eingabe is not None:
            self.eingabe._waehlen(None)          # Antwort-Auswahl weiter oben loslassen
        self._ende_setzen(None)
        self._tick(erzwingen=True)

    def blaettern(self, schritte: int) -> None:
        """schritte > 0 = nach oben (älter). Oben angekommen: Discord ältere nachladen lassen."""
        self._blaettern_um = clock.jetzt()
        if not self._gefiltert:
            return
        if schritte > 0 and self.ganz_oben():
            self.aeltere()
            return
        self._ende_setzen(max(0, self._ende_index() - schritte))
        self._tick(erzwingen=True)

    def aeltere(self) -> None:
        if self._lade_bis:
            return
        if channel.aeltere_laden():
            self._lade_bis = clock.jetzt() + 4000
        else:
            self._info = (ue("Ältere Nachrichten sind gerade nicht verfügbar"), GRAU, clock.jetzt() + 2500)
        self._tick(erzwingen=True)

    # --- Maus (nur bei offener Eingabe) -------------------------------------------------------------------------
    def _klickbar(self, an: bool) -> None:
        """Eingabe offen: Maus aufs Overlay (sonst klickt alles durch zu GTA). Nie aktivieren (WS_EX_NOACTIVATE):
        ein Klick nimmt der Eingabe den Fokus nicht."""
        self._klick = an
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, not an)
        self.setMouseTracking(an)
        if not self.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
            return
        h = int(self.winId())
        ex = winapi.ex_style(h) | 0x08000000                # WS_EX_NOACTIVATE
        winapi.ex_style_setzen(h, (ex & ~0x20) if an else (ex | 0x20))   # WS_EX_TRANSPARENT

    def _block_bei(self, y: float):
        for b in self._bloecke:
            if b["y"] <= y < b["y"] + b.get("hs", b["h"]):
                return b
        return None

    def mousePressEvent(self, e) -> None:
        if not self.offen or self.eingabe is None:
            return
        if self._neuere and self._pfeil.contains(e.position()):
            if e.button() == Qt.MouseButton.LeftButton:
                self.nach_unten()
            return
        b = self._block_bei(e.position().y())
        if b is None or not b["waehlbar"]:
            return
        if e.button() == Qt.MouseButton.LeftButton:      # 1.7.6: Klick = antworten (vorher @Name, das wurde ungewollt ein Ping)
            self.eingabe.antworten_auf(b["n"])
        elif e.button() == Qt.MouseButton.RightButton:
            self.eingabe.erwaehnen(b["n"])

    def mouseMoveEvent(self, e) -> None:
        pfeil = self.offen and bool(self._neuere) and self._pfeil.contains(e.position())
        b = self._block_bei(e.position().y()) if self.offen and not pfeil else None
        k = b["key"] if b is not None and b["waehlbar"] else ""
        if k != self._hover or pfeil != self._pfeil_hover:
            self._hover, self._pfeil_hover = k, pfeil
            self.setCursor(Qt.CursorShape.PointingHandCursor if k or pfeil else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        if self._hover or self._pfeil_hover:
            self._hover, self._pfeil_hover = "", False
            self.update()

    def wheelEvent(self, e) -> None:
        self.rad(e.angleDelta().y())

    def rad(self, delta: int) -> None:
        """Mausrad (aus dem Maus-Hook oder direkt übers Overlay): 120 = eine Nachricht."""
        ein = getattr(self, "eingabe", None)
        if ein is not None and (ein.tafel.rad(delta) or ein.orte and ein.orte.rad(delta)):     # 1.1.84: Maus über der Smiley-Auswahl
            return
        if not self.offen:
            self._rad = 0
            return
        self._rad += delta
        while abs(self._rad) >= 120:
            self.blaettern(1 if self._rad > 0 else -1)
            self._rad -= 120 if self._rad > 0 else -120

    # --- Aufbau (Blöcke werden je Nachricht einmal gebaut und gemerkt) --------------------------------------------
    def _bauen(self) -> None:
        if not self._geo:
            return
        s = self._s
        w, h = self._geo[2], self._geo[3]
        if self._bgeo != (w, s) or getattr(self, "_estand", -1) != emojis.stand:
            self._bcache, self._bgeo = {}, (w, s)
            self._estand = emojis.stand                  # neues Smiley-Foto da -> Blöcke neu (Wunsch 20.12.)
        self._f = {"text": gta_schrift(17 * s), "name": gta_schrift(16 * s, "fett"), "zeit": gta_schrift(12.5 * s),
                   "klein": gta_schrift(13.5 * s), "chip": gta_schrift(11.5 * s, "kopf"), "kopf": gta_schrift(13 * s, "kopf"),
                   "erw": gta_schrift(15 * s, "fett")}
        links, rechts = 16 * s, 6 * s
        # Wunsch 18.12.: eine lange Nachricht soll den Chat nicht breit machen – sie bricht lieber um
        breite = (w - links - rechts) * self.TEXT_BREITE
        self._gefiltert = liste = self._liste()
        keys = [schluessel(x) for x in liste]
        if self.ende is not None and self.ende not in keys:
            self.ende = None
        e = keys.index(self.ende) if self.ende is not None else len(liste) - 1
        unten = self._hinweis_hoehe() if e < len(liste) - 1 else 0.0
        platz = h - self._kopf_hoehe() - 4 * s - unten
        # Gruppen: mehrere Nachrichten hintereinander vom selben Namen -> ein Name, eine Schiene, blenden zusammen aus
        folge = [i > 0 and folgt(liste[i - 1], liste[i]) for i in range(len(liste))]
        letzter = list(keys)
        for i in range(len(liste) - 2, -1, -1):
            if folge[i + 1]:
                letzter[i] = letzter[i + 1]

        kurz = not self.offen
        self._streifen = (liste, keys, folge, letzter, links, breite, kurz) if liste else None

        def block(i, als_folge):
            weiter = i + 1 < len(liste) and folge[i + 1]
            ck = (keys[i], _inhalt_sig(liste[i]), als_folge, weiter, _name_sig(liste[i].get("autor", "")), kurz)
            b = self._bcache.get(ck) or self._block(liste[i], links, breite, als_folge, weiter, kurz)
            genutzt[ck] = b
            b["letzter"] = letzter[i]
            return b

        bloecke, summe, genutzt = [], 0.0, {}
        # ohne T dürfen alte (kleinere) Nachrichten mehr Platz nutzen – gemalt wird von unten, was oben nicht passt, fällt weg
        platz_aufbau = platz if self.offen else platz / self.ALT_GROESSE
        for i in range(e, -1, -1):
            b = block(i, folge[i])
            if summe + b["h"] > platz_aufbau and bloecke:
                break
            bloecke.insert(0, (i, b))
            summe += b["h"]
            if len(bloecke) >= self.LETZTE and not self.offen:
                break
        while bloecke and bloecke[0][1]["folge"]:        # oben abgeschnitten: der oberste bekommt den Namen
            i, alt = bloecke[0]
            b = block(i, False)
            if summe - alt["h"] + b["h"] <= platz_aufbau or len(bloecke) == 1:
                bloecke[0] = (i, b)
                summe += b["h"] - alt["h"]
                break
            bloecke.pop(0)
            summe -= alt["h"]
        teil = None
        if self.offen and bloecke and bloecke[0][0] > 0:  # Wunsch 20.12.: oben eine angeschnittene (weich ausgeblendet)
            i0 = bloecke[0][0] - 1
            teil = dict(block(i0, folge[i0]))
            teil["teil"] = True
        bloecke = [b for _i, b in bloecke]
        for b in bloecke:
            b.pop("teil", None)
        self._bcache.update(genutzt)
        if len(self._bcache) > 300:
            behalten = {k[:2] for k in genutzt} | {(k, _inhalt_sig(x)) for k, x in zip(keys, liste)}
            self._bcache = {k: v for k, v in self._bcache.items() if k[:2] in behalten}
        y = round(h - 4 * s - unten - summe)               # ganze Pixel + ganze Höhen: Schienen stoßen nahtlos an
        if teil is not None:
            bloecke.insert(0, teil)
            y -= teil["h"]
        for b in bloecke:
            b["y"] = y
            y += b["h"]
        self._unten = round(h - 4 * s - unten)
        self._bloecke = bloecke
        self._neuere = len(liste) - 1 - e
        if not self.offen:                               # 19.12.: lange Fassung (T) schon im Leerlauf vorbereiten
            self._waerm = (liste, keys, folge, letzter, links, breite, e)
            self._waerm_i = e
        self._sig = None
        self.update()

    VORWAERMEN = 16              # so viele Nachrichten (von unten) bekommen ihre T-Fassung schon im Leerlauf
    WAERM_BUDGET = 6             # ms je Leerlauf-Takt (250 ms) – merkt man nicht

    def _vorwaermen(self) -> bool:
        """Wunsch 19.12. (ruckelt bei T): Mit T werden lange Nachrichten ganz gezeigt – diese Fassung samt farbigem
        und grauem Bild baute der Hub bisher erst im ersten Bild der Animation (≈ 50 ms = 3 Bilder weg). Jetzt
        stückchenweise im Leerlauf vorher. -> True, solange noch etwas zu tun ist."""
        w = getattr(self, "_waerm", None)
        if self.offen or not w:
            return False
        liste, keys, folge, letzter, links, breite, e = w
        ende = time.perf_counter() + self.WAERM_BUDGET / 1000
        i = self._waerm_i
        while i >= max(0, e - self.VORWAERMEN):
            if i < len(liste):
                weiter = i + 1 < len(liste) and folge[i + 1]
                for als_folge in (folge[i],):            # (oben abgeschnitten: Namens-Fassung baut _bauen selbst)
                    ck = (keys[i], _inhalt_sig(liste[i]), als_folge, weiter, _name_sig(liste[i].get("autor", "")), False)
                    b = self._bcache.get(ck)
                    if b is None:
                        b = self._bcache[ck] = self._block(liste[i], links, breite, als_folge, weiter, False)
                        b["letzter"] = letzter[i]
                    if not b.get("bild"):
                        self._block_bild(b)
                    if not b.get("grau"):
                        self._grau_bild(b)
            i -= 1
            self._waerm_i = i
            if time.perf_counter() > ende:
                return True
        self._waerm = None
        return False

    def _bilder_fertig(self) -> None:
        """Alle gezeigten Blöcke haben farbiges und graues Bild (vor dem Start einer Animation)."""
        for b in self._bloecke:
            if not b.get("bild"):
                self._block_bild(b)
            if not b.get("grau"):
                self._grau_bild(b)

    _oben_zu = 0

    def _oben_rand(self, jetzt: float) -> float:
        """Obere Kante des Chats im Fenster: ohne T so weit unten wie eingestellt, mit T ganz oben – dazwischen
        gleitet sie mit dem Auf-/Zugehen (gleiche Kurve wie die Größe der Nachrichten)."""
        return self._oben_zu * (1 - self._offen_anteil(jetzt))

    def _hinweis_hoehe(self) -> float:
        return 24 * self._s

    def _kopf_hoehe(self) -> float:
        return 22 * self._s

    def _block(self, n: dict, links: float, breite: float, folge: bool = False, weiter: bool = False,
               kurz: bool = False) -> dict:
        return _Block(self, n, links, breite, folge, weiter, kurz).bauen()

    # --- Zeit / Ausblenden --------------------------------------------------------------------------------------
    def _alpha(self, b: dict, jetzt: float) -> tuple:
        """-> (Deckkraft, Versatz nach unten beim Einblenden). Eine Gruppe (gleicher Name hintereinander) bleibt
        so lange stehen wie ihre neueste Nachricht – und blendet mit ihr wieder ein."""
        a, dy, _f = self._zustand(b, jetzt)
        return a, dy

    def _zustand(self, b: dict, jetzt: float) -> tuple:
        """-> (Deckkraft, Versatz beim Einblenden, Frische 1 = neu … 0 = alt). Frische steuert Größe und Farbe:
        neu = groß und bunt, alt = kleiner und grau (Wunsch 18.12.) – mit T alles groß und bunt."""
        t = jetzt - self._erst.get(b["key"], 0)
        l = b.get("letzter")
        t_gruppe = min(t, jetzt - self._erst.get(l, 0)) if l and l != b["key"] else t
        fg = self._frische_t(t_gruppe)
        if t_gruppe < self.EINBLENDEN <= t:              # neue Nachricht in der Gruppe: die alten wachsen weich mit
            fg = max(self._frische_t(t), 1 - (1 - max(0.0, t_gruppe / self.EINBLENDEN)) ** 3)
        f = max(fg, self._offen_anteil(jetzt))
        if t < self.EINBLENDEN:
            if self._landung and self._landung["key"] == b["key"]:   # gelandet: gleichmäßig vom Flug übernehmen
                return max(0.0, min(1.0, t / ChatFlug.UEBER)), 0.0, f
            a = 1 - (1 - max(0.0, t / self.EINBLENDEN)) ** 3
            return a, (1 - a) * 10 * self._s, f
        rest = 0.0 if self.ausblenden else self.RUHE
        return rest + (1 - rest) * f, 0.0, f

    def _frische_t(self, t: float) -> float:
        if t < self.SICHTBAR:
            return 1.0
        if t < self.SICHTBAR + self.AUSBLENDEN:
            a = 1 - (t - self.SICHTBAR) / self.AUSBLENDEN
            return a * a * (3 - 2 * a)
        return 0.0

    def _offen_anteil(self, jetzt: float) -> float:
        """T offen: 0 -> 1 in OFFEN_AUF ms; T gerade zu: 1 -> 0 in OFFEN_ZU ms (kein Springen).
        19.12.: weiche S-Kurve statt steiler Anfang – vorher war das erste Bild schon fast am Ziel (wirkte ruckelig)."""
        if self.offen:
            if not self._dunkel_seit:
                return 1.0
            a = (jetzt - self._dunkel_seit) / self.OFFEN_AUF
        elif self._zu_seit:
            a = 1 - (jetzt - self._zu_seit) / self.OFFEN_ZU
        else:
            return 0.0
        a = max(0.0, min(1.0, a))
        return a * a * a * (a * (6 * a - 15) + 10)       # „smootherstep“: sanft los, sanft an

    def _offen_laeuft(self, jetzt: float) -> bool:
        """T auf/zu gleitet gerade (auch im allerersten Bild, wo der Anteil noch genau 0 bzw. 1 ist)."""
        if self.offen:
            return bool(self._dunkel_seit) and jetzt - self._dunkel_seit < self.OFFEN_AUF
        return bool(self._zu_seit) and jetzt - self._zu_seit < self.OFFEN_ZU

    # --- Eingeklappt (F7): nur ein Punkt ------------------------------------------------------------------------
    def einklappen(self, an: bool) -> None:
        self.eingeklappt = an
        self._geklappt_um = clock.jetzt()            # beim Auf- wie Zuklappen gilt alles bis jetzt als gesehen
        self._tick(erzwingen=True)

    def _neu_seit_zu(self) -> float:
        """Eingeklappt: Zeit der neuesten Nachricht seit dem Einklappen (0 = nichts Neues). Eigene zählen nicht."""
        neu = [t for k, t in self._erst.items() if t > self._geklappt_um]
        return max(neu) if neu and not (self.gesendet_um and max(neu) - self.gesendet_um < 20000) else 0.0

    def _neu_anzahl(self) -> int:
        """Eingeklappt: so viele neue Nachrichten seit dem Einklappen (für die kleine Zahl am Hinweis)."""
        if not self._neu_seit_zu():
            return 0
        return sum(1 for t in self._erst.values() if t > self._geklappt_um and
                   not (self.gesendet_um and abs(t - self.gesendet_um) < 20000))

    def _punkt_mitte(self) -> QPointF:
        """Wunsch 19.12.: rechts am Rand, auf halber Höhe des GTA-Bilds (nicht mehr oben rechts im Chat)."""
        s = self._s
        r = getattr(self, "_gta_r", None)
        y = (r[1] + r[3] / 2 - self._geo[1]) if r and self._geo else self.height() / 2
        y = max(20 * s, min(self.height() - 20 * s, y))
        return QPointF(self.width() - 22 * s, y)

    def _punkt_malen(self, p: QPainter, jetzt: float) -> None:
        """F7 eingeklappt (Wunsch 19.12. „schöner“): kleine Glas-Plakette mit Sprechblase rechts auf halber Höhe.
        Ruhig = dunkel und dezent; neue Nachricht = türkiser Schein (pulsiert kurz) und die Anzahl als kleine Zahl."""
        from PySide6.QtGui import QRadialGradient
        s = self._s
        neu = self._neu_seit_zu()
        anzahl = self._neu_anzahl() if neu else 0
        m = self._punkt_mitte()
        r = 11 * s
        p.setPen(Qt.PenStyle.NoPen)
        if neu:                                           # weicher Schein, kurz pulsierend, dann ruhig leuchtend
            ab = jetzt - neu
            puls = 0.55 + 0.45 * math.cos(ab / 300) if ab < self.PUNKT_PULS else 0.75
            weit = min(r * 1.9, self.width() - m.x() - s)   # bis zum Rand, sonst wirkt er rechts abgeschnitten
            g = QRadialGradient(m, weit)
            g.setColorAt(0.5, farbe_a(TUERKIS, round(120 * puls)))
            g.setColorAt(1.0, farbe_a(TUERKIS, 0))
            p.setBrush(QBrush(g))
            p.drawEllipse(m, weit, weit)
        # Glas-Scheibe: dunkel, leicht durchsichtig, oben ein Hauch heller
        g = QLinearGradient(0, m.y() - r, 0, m.y() + r)
        g.setColorAt(0.0, QColor(34, 40, 52, 215 if neu else 150))
        g.setColorAt(1.0, QColor(10, 12, 18, 225 if neu else 160))
        p.setBrush(QBrush(g))
        p.setPen(QPen(farbe_a(TUERKIS if neu else "FFFFFF", 230 if neu else 55), 1.4 * s))
        p.drawEllipse(m, r, r)
        # Sprechblase
        bw, bh = 11 * s, 8 * s
        bx, by = m.x() - bw / 2, m.y() - bh / 2 - 1 * s
        blase = QPainterPath()
        blase.addRoundedRect(QRectF(bx, by, bw, bh), 2.6 * s, 2.6 * s)
        zipfel = QPainterPath()
        zipfel.moveTo(bx + 2.2 * s, by + bh - 0.5 * s)
        zipfel.lineTo(bx + 2.0 * s, by + bh + 3.2 * s)
        zipfel.lineTo(bx + 5.6 * s, by + bh - 0.5 * s)
        zipfel.closeSubpath()
        blase = blase.united(zipfel)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe_a(TUERKIS, 245) if neu else farbe_a("C8D0DC", 150))
        p.drawPath(blase)
        if not neu:
            return
        # Anzahl: kleine Pille oben links an der Scheibe (zur Bildmitte hin, nicht über den Rand hinaus)
        f = gta_schrift(10.5 * s, "kopf")
        txt = "9+" if anzahl > 9 else str(max(1, anzahl))
        fm = QFontMetricsF(f)
        pw = max(15 * s, fm.horizontalAdvance(txt) + 9 * s)
        ph = 15 * s
        pr = QRectF(m.x() - r * 0.95 - pw / 2, m.y() - r * 0.85 - ph / 2, pw, ph)
        p.setBrush(farbe_a("F8FAFC", 250))
        p.setPen(QPen(QColor(8, 10, 16, 200), 1.2 * s))
        p.drawRoundedRect(pr, ph / 2, ph / 2)
        p.setFont(f)
        p.setPen(QColor(8, 10, 16))
        p.drawText(pr, int(Qt.AlignmentFlag.AlignCenter), txt)

    def _tick(self, erzwingen: bool = False) -> None:
        jetzt = clock.jetzt()
        werte = tuple((round(a * 255), round(dy)) for a, dy in (self._alpha(b, jetzt) for b in self._bloecke))
        ruhe = round(self.RUHE * 255)
        bewegt = any((0 < a < 255 and a != ruhe) or dy for a, dy in werte)   # schwach stehende = ruhig (250 ms)
        ab = jetzt - self._meldung[2]
        meld = round(255 * max(0.0, min(1.0, (self.MELDUNG - ab) / 600))) if self._meldung[0] and ab < self.MELDUNG else 0
        info = round(255 * max(0.0, min(1.0, (self._info[2] - jetzt) / 400))) if self._info[0] and jetzt < self._info[2] else 0
        zu = self.eingeklappt and not self.offen
        neu = self._neu_seit_zu() if zu else 0.0
        puls = zu and neu and jetzt - neu < self.PUNKT_PULS
        if zu:                                   # eingeklappt: nur der Punkt zählt
            werte, bewegt = (round(jetzt / 16) if puls else self._neu_anzahl(),), bool(puls)
        oa = 0.0 if zu else self._offen_anteil(jetzt)          # T auf/zu: Größe/Farbe gleiten (Wunsch 18.12.)
        bewegt = bewegt or 0 < oa < 1 or (not zu and self._offen_laeuft(jetzt)) \
            or bool(self._scroll_seit) or bool(self._schub)
        sig = (werte, self.offen, self.auswahl, meld, info, bool(self._lade_bis), self._neuere, channel.sendet,
               round(self._dunkel(jetzt) * 255), round(oa * 2000), self.ausblenden,
               round(self._scroll_rest(jetzt), 1), self._scroll_alt is not None, self._pfeil_hover,
               channel.daten["kanal"], channel.daten["hinweis"])
        arbeit = () if zu else channel.rang_arbeit()       # 1.3.7: liest gerade Ränge nach
        laden = not zu and any(b.get("laedt") and w[0] and self._laedt(b["n"])
                               for b, w in zip(self._bloecke, werte))   # 1.1.105: Bild kommt noch
        laden = laden or bool(arbeit)
        # 1.3.8: GIFs laufen nur, solange die Nachricht frisch ist (oder T offen) – ausgeblasst bleiben sie stehen
        spielt = [] if zu or not self.isVisible() else [
            (t, b, gifs.takt(t[2])) for b, w in zip(self._bloecke, werte) if b.get("gifs") and w[0] and b.get("hs", 1)
            and self._zustand(b, jetzt)[2] >= 0.999 for t in b["gifs"]]
        gif_sig = tuple(int(jetzt / ms) for _t, _b, ms in spielt)
        sig += (laden, len(spielt))
        if erzwingen or sig != self._sig or self._warte or self._landung or self._schub or laden:
            self._sig = sig
            self.update()
        elif spielt and gif_sig != self._gif_sig:        # nur die GIFs neu malen, nicht den ganzen Chat
            for t, b, _ms in spielt:
                self.update(self._gif_feld(t[1], b).toAlignedRect().adjusted(-1, -1, 1, 1))
        self._gif_sig = gif_sig
        dunkel = self._dunkel(jetzt)
        if self._warte and self._warte_pruefen(self._n, jetzt):
            self._bauen()
        if self._schub:
            self._schub = [x for x in self._schub if jetzt < x["seit"] + self.SCHUB]
        if self._landung and jetzt > self._landung["an"] + self.EINBLENDEN:
            self._landung = None
            self._sig = None
        animiert = bewegt or channel.sendet or bool(self._warte or self._landung) or bool(self._lade_bis) or 0 < meld < 255 \
            or 0 < info < 255 or 0 < dunkel < 1
        soll = self._bildtakt if animiert else 33 if laden or spielt else 250
        if self._uhr.isActive() and self._uhr.interval() != soll:
            self._uhr.setInterval(soll)
        if not animiert and not self.offen:
            winapi.vorrang(False)
            self._vorwaermen()                   # Leerlauf: T-Fassung schon vorbereiten (ruckelfreies Aufgehen)

    # --- Malen --------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        if not self._geo:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        jetzt = clock.jetzt()
        if self.eingeklappt and not self.offen:          # F7: ganz versteckt – nur der Punkt
            self._punkt_malen(p, jetzt)
            p.end()
            return
        rand = self._oben_rand(jetzt)
        oben_min = rand + self._kopf_hoehe() - 2 * self._s
        lagen = self._lagen(jetzt, oben_min)
        if self._scroll_alt is not None:                 # T zu nach dem Blättern: direkt unten, nur sanft nachrutschen
            self._scroll_alt = None                      # (von etwas weiter oben herein: unten nie angeschnitten)
            self._zu_sprung = False
            self._scroll_von, self._scroll_seit = -18 * self._s, jetzt
            if self._uhr.isActive() and self._uhr.interval() != self._bildtakt:
                self._uhr.setInterval(self._bildtakt)
        versatz, raus = self._scroll_rest(jetzt), []
        if versatz:
            lagen = [(b, a, dy, f, sk, y + versatz) for b, a, dy, f, sk, y in lagen]
            for b, *_r, y in lagen:
                b["y"] = y
            if self.offen and lagen and self._streifen:
                raus = self._durchlaufende(lagen, versatz, rand, jetzt)
        if self.offen:                                   # unsichtbare Fläche: Klicks zwischen den Zeilen landen hier
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))
            self._dunkel_malen(p, self._dunkel(jetzt), 0.0, rand)
        alle = list(reversed(lagen)) + raus
        if self.offen or versatz or raus or any(y < oben_min for *_r, y in lagen):
            self._weich_malen(p, alle, oben_min, bool(versatz or raus or self._neuere), jetzt)
        else:
            self._nachrichten_malen(p, alle, jetzt)
        if self._neuere:
            self._neuere_malen(p)
        p.translate(0, rand)
        self._kopf_malen(p, 1.0, jetzt)
        p.end()

    def _groesse(self, f: float) -> float:
        """Alte Nachrichten sind kleiner (f: 1 = frisch, 0 = alt)."""
        return self.ALT_GROESSE + (1 - self.ALT_GROESSE) * f

    def _lagen(self, jetzt: float, oben_min: float) -> list:
        """[(Block, Deckung, Versatz, Frische, Größe, y)] von unten nach oben. Alte Nachrichten schrumpfen weich über die
        Ausblendzeit – die Lage ergibt sich jedes Bild neu, so rutscht dabei nichts, und neue unten fallen auf."""
        unten, lagen = self._unten, []
        for b in reversed(self._bloecke):
            a, dy, f = self._zustand(b, jetzt)
            sk = self._groesse(f)
            hs = b["h"] * sk if sk < 0.999 else b["h"]   # beim Gleiten nicht auf ganze Pixel runden (sonst ruckelt es)
            hs *= self._landung_platz(b["key"], jetzt)
            y = unten - hs
            unten = y + (self._schub_rest(b["key"], jetzt) if self._schub else 0.0)
            b["y"], b["hs"] = y, hs
            # Wunsch 20.12.: oben nicht mehr hart weg – angeschnitten zeigen, die Maske blendet weich aus
            if y + hs < oben_min - 2 * self._s and lagen:
                b["hs"] = 0                              # ganz oben raus
                continue
            lagen.append((b, a, dy, f, sk, y))
        return lagen

    def _durchlaufende(self, lagen: list, versatz: float, rand: float, jetzt: float) -> list:
        """1.1.74: was beim Blättern gerade durchläuft, füllt das Bild – nie leer."""
        keys, erg = self._streifen[1], []

        def dazu(i: int, y: float, hoch: bool) -> float:
            b = self._nachbar(i)
            a, _dy, f = self._zustand(b, jetzt)
            sk = self._groesse(f)
            hs = b["h"] * sk
            erg.append((b, a, 0.0, f, sk, y - hs if hoch else y))
            return y - hs if hoch else y + hs
        i, y = self._ende_index() + 1, self._unten + versatz
        while i < len(keys) and y < self.height():
            y = dazu(i, y, False)
            i += 1
        i, y = keys.index(lagen[-1][0]["key"]) - 1, lagen[-1][5]
        while i >= 0 and y > rand:
            y = dazu(i, y, True)
            i -= 1
        return erg

    def _weich_malen(self, p: QPainter, lagen: list, oben_min: float, unten_weich: bool, jetzt: float) -> None:
        """Wunsch 20.12.: Nachrichten auf eine eigene Ebene – oben (und unten beim Blättern) weich ausblenden"""
        dpr = self.devicePixelRatioF()
        ebene = QPixmap(math.ceil(self.width() * dpr), math.ceil(self.height() * dpr))
        ebene.setDevicePixelRatio(dpr)
        ebene.fill(Qt.GlobalColor.transparent)
        pe = QPainter(ebene)
        pe.setRenderHint(QPainter.RenderHint.Antialiasing)
        pe.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self._nachrichten_malen(pe, lagen, jetzt)
        kw, hh = self.KANTE_WEICH * self._s, float(self.height())
        o0, o1 = max(0.0, oben_min - 4 * self._s), oben_min + kw
        u1 = float(self._unten)
        u0 = u1 - (kw * 0.6 if unten_weich else 0.0)
        m = QLinearGradient(0, 0, 0, hh)
        for ort, deckt in ((0, 0), (min(1.0, o0 / hh), 0), (min(1.0, o1 / hh), 255), (max(o1 / hh, min(1.0, u0 / hh)), 255),
                           (max(o1 / hh, min(1.0, (u1 + (2 * self._s if u0 < u1 else kw * 0.5)) / hh)), 0), (1, 0)):
            m.setColorAt(ort, QColor(0, 0, 0, deckt))
        pe.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        pe.fillRect(QRectF(0, 0, self.width(), hh), QBrush(m))
        pe.end()
        p.drawPixmap(0, 0, ebene)

    def _nachrichten_malen(self, p: QPainter, lagen: list, jetzt: float) -> None:
        for b, a, dy, f, sk, y in lagen:
            if a <= 0.01:
                continue
            y += round(dy)
            if self.offen and b["key"] == self.auswahl:
                p.save()
                p.setOpacity(a)
                p.translate(0, y)
                self._auswahl_malen(p, b)
                p.restore()
            elif self.offen and b["key"] == self._hover:
                p.setOpacity(a)
                self._hover_malen(p, b, y)
            wartet = str(b["key"]).startswith("warte:")
            blass = 0.5 if wartet else 1.0               # noch nicht im Kanal
            self._bild_malen(p, b.get("bild") or self._block_bild(b), a * f, blass, y, b["rand"], sk)
            if f < 0.999:
                self._bild_malen(p, b.get("grau") or self._grau_bild(b), a * (1 - f), blass, y, b["rand"], sk)
            if b.get("laedt") and (wartet or self._laedt(b["n"])):
                self._schnecke(p, QPointF(b["laedt"][0] * sk, y + b["laedt"][1] * sk), a, jetzt)
            for t in b.get("gifs", ()):
                self._gif_malen(p, t, b, a * blass, f, jetzt, 0.0, y, sk)
        p.setOpacity(1.0)

    @staticmethod
    def _bild_malen(p: QPainter, pm: QPixmap, deckt: float, blass: float, y: float, rand: float, sk: float) -> None:
        """Fertig gezeichnete Nachricht hinmalen: in voller Größe auf ganze Pixel (scharf), sonst verkleinert."""
        if deckt <= 0.01:
            return
        p.setOpacity(deckt * blass)
        if sk >= 0.999:
            p.drawPixmap(0, round(y) - rand, pm)
            return
        dpr = pm.devicePixelRatio()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRectF(0.0, y - rand * sk, pm.width() / dpr * sk, pm.height() / dpr * sk), pm, QRectF(pm.rect()))

    # --- 1.3.8 (Wunsch 26.12.): GIFs, klein und bewegt ---------------------------------------------------------------
    _gif_sig = ()

    @staticmethod
    def _laedt(n: dict) -> bool:
        return gifs.laedt(n.get("id", "")) if n.get("art") == "gif" else emojis.anhang_laedt(n.get("id", ""))

    def _gif_feld(self, r: QRectF, b: dict) -> QRectF:
        """Wo das GIF gerade steht (zuletzt gemalt)."""
        x0, y, sk = b.get("gif_lage", (0.0, b.get("y", 0), 1.0))
        return QRectF(x0 + r.x() * sk, y + r.y() * sk, r.width() * sk, r.height() * sk)

    def _gif_malen(self, p, t, b, a: float, f: float, jetzt: float, x0: float, y: float, sk: float) -> None:
        b["gif_lage"] = (round(x0), round(y), sk) if sk >= 0.999 else (x0, y, sk)
        r, dpr = self._gif_feld(t[1], b), self.devicePixelRatioF() or 1.0
        bilder = gifs.bilder(t[2], round(t[1].width() * dpr), round(t[1].height() * dpr))
        rad = 5 * self._s * sk
        pfad = QPainterPath()
        pfad.addRoundedRect(r, rad, rad)
        p.save()
        p.setOpacity(a)
        if not bilder:                                   # die Bildchen entstehen gerade (Sekundenbruchteil)
            p.fillPath(pfad, QColor(255, 255, 255, 20))
            QTimer.singleShot(60, self.update)
        else:
            if f >= 0.999:
                b["gif_bild"] = int(jetzt / gifs.takt(t[2]))
            img = bilder[b.get("gif_bild", 0) % len(bilder)]
            p.setClipPath(pfad, Qt.ClipOperation.IntersectClip)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, sk < 0.999)
            if f > 0.01:
                p.setOpacity(a * f)
                p.drawImage(r, img)
            if f < 0.999:                                # alte Nachricht: grau wie der Text
                p.setOpacity(a * (1 - f))
                p.drawImage(r, img.convertToFormat(QImage.Format.Format_Grayscale8))
        p.restore()

    def _schnecke(self, p: QPainter, m: QPointF, a: float, jetzt: float) -> None:
        """Kleine Ladeschnecke (Wunsch 21.12.): Kreisbogen Türkis → Blau, dreht sich."""
        s = self._s
        r = 7 * s
        p.save()
        p.setOpacity(a)
        p.setPen(QPen(QColor(0, 0, 0, 150), 4.2 * s))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(m, r, r)
        p.setPen(QPen(QColor(255, 255, 255, 50), 2.2 * s))
        p.drawEllipse(m, r, r)
        g = QConicalGradient(m, -(jetzt * 0.42) % 360)
        g.setColorAt(0, farbe_a(TUERKIS, 255))
        g.setColorAt(0.6, farbe_a(BLAU, 120))
        g.setColorAt(1, farbe_a(BLAU, 0))
        stift = QPen(QBrush(g), 2.4 * s)
        stift.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(stift)
        p.drawArc(QRectF(m.x() - r, m.y() - r, 2 * r, 2 * r), int((-(jetzt * 0.42) % 360) * 16), 260 * 16)
        p.restore()

    DUNKEL_EIN = 180                             # ms – so schnell kommt die dunkle Fläche (T)

    def _dunkel(self, jetzt: float) -> float:
        if not self.offen or not self._dunkel_seit:
            return 0.0
        a = max(0.0, min(1.0, (jetzt - self._dunkel_seit) / self.DUNKEL_EIN))
        return 1 - (1 - a) ** 3                          # schnell hin, dann stehen (kein Nachzuckeln)

    def _dunkel_malen(self, p: QPainter, a: float, x0: float = 0.0, oben: float = 0.0) -> None:
        """Mit T: leicht dunkle, durchsichtige Fläche hinter dem Chat (besser lesbar) – nach oben weich auslaufend,
        keine harte Kante, GTA bleibt durchsichtig dahinter."""
        if a <= 0:
            return
        s = self._s
        r = QRectF(max(2 * s, x0), oben, self.width() - max(2 * s, x0) - 2 * s, self.height() - 2 * s - oben)
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0.0, QColor(6, 8, 14, 0))
        g.setColorAt(0.16, QColor(6, 8, 14, round(92 * a)))
        g.setColorAt(1.0, QColor(10, 8, 18, round(122 * a)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 10 * s, 10 * s)

    def _block_bild(self, b: dict) -> QPixmap:
        """Block einmal in ein Bild zeichnen – danach nur noch Bild + Deckkraft (ganze Pixel = scharf)."""
        s = self._s
        rand = math.ceil(6 * s)
        dpr = self.devicePixelRatioF() or 1.0
        bild = QPixmap(math.ceil(self.width() * dpr), math.ceil((b["h"] + 2 * rand) * dpr))
        bild.setDevicePixelRatio(dpr)
        bild.fill(Qt.GlobalColor.transparent)
        q = QPainter(bild)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        q.translate(0, rand)
        for t in b["teile"]:
            if t[0] == "t":
                text_malen(q, t[1], s)
            elif t[0] == "foto":
                img = self._foto_bild(t[2], round(t[1].width() * dpr), round(t[1].height() * dpr))
                if img is not None:
                    rad = 6 * self._s
                    pfad = QPainterPath()
                    pfad.addRoundedRect(t[1], rad, rad)
                    q.save()
                    q.setClipPath(pfad)
                    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                    q.drawImage(t[1], img)
                    q.restore()
                    q.setPen(QPen(QColor(255, 255, 255, 46), 1.0 * self._s))
                    q.setBrush(Qt.BrushStyle.NoBrush)
                    q.drawRoundedRect(t[1].adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
            elif t[0] == "bild":
                img = self._smiley_bild(t[2], round(t[1].width() * dpr))
                if img is not None:
                    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                    q.drawImage(t[1], img)
            elif t[0] == "schiene":
                r = t[1]
                oben_offen, unten_offen = (t[3], t[4]) if len(t) > 4 else (False, False)
                g = QLinearGradient(0, r.top(), 0, r.bottom())          # Gruppe: eine Schiene, blasst erst am Ende aus
                g.setColorAt(0, farbe_a(t[2], 200 if oben_offen else 255))
                g.setColorAt(1, farbe_a(t[2], 200 if unten_offen else 40))
                rad = r.width() / 2
                pfad = QPainterPath()
                pfad.setFillRule(Qt.FillRule.WindingFill)      # Überlappung = voll (gerade/ungerade gäbe ein Loch)
                pfad.addRoundedRect(r, rad, rad)
                if oben_offen:
                    pfad.addRect(QRectF(r.left(), r.top(), r.width(), rad))
                if unten_offen:
                    pfad.addRect(QRectF(r.left(), r.bottom() - rad, r.width(), rad))
                q.setPen(Qt.PenStyle.NoPen)
                q.setBrush(QBrush(g))
                q.drawPath(pfad.simplified())
            elif t[0] == "erw":                                    # @Erwähnung: Chip wie „EINLADUNG“
                erw_pille_malen(q, t[1], t[2], self._s)
            elif t[0] == "dich":
                dich_schimmer_malen(q, t[1], self._s)
            elif t[0] == "karte":
                gesuch_karte_malen(q, t[1], self._s)
            elif t[0] == "zeichen":
                chaticons.malen(q, t[1], t[2], KARTE_DICH[:2] if t[2] == "antwort" else ("FFD978", "F0A92E"))
            elif t[0] == "strich":
                q.fillRect(t[1], farbe_a(KARTE_DICH[1], 150))
            elif t[0] == "rang":
                ranks.malen(q, t[1], t[2], t[3], s * ranks.groesse(t[2]), text_malen)
            elif t[0] == "chip":
                pille_malen(q, t[1], t[2], hell(t[2], 0.35).name()[1:], 230)
                tt = t[3]
                schrift(q, tt.x, tt.y, tt.text, tt.font, tt.farbe)
        q.end()
        b["bild"], b["rand"] = bild, rand
        return bild

    def _foto_masse(self, p: str):
        """-> (Breite, Höhe) des abgelegten Bilds (gemerkt) oder None."""
        from PySide6.QtGui import QImageReader
        if not hasattr(self, "_fmasse"):
            self._fmasse = {}
        if p not in self._fmasse:
            g = QImageReader(p).size()
            self._fmasse[p] = (g.width(), g.height()) if g.isValid() and g.width() > 0 else None
        return self._fmasse[p]

    def _foto_bild(self, p: str, b: int, h: int):
        """Bild aus einer Nachricht, schon hochwertig auf die gezeichnete Größe gebracht (gemerkt)."""
        from PySide6.QtGui import QImage
        if not hasattr(self, "_fotos"):
            self._fotos = {}
        k = (p, b, h)
        if k not in self._fotos:
            if len(self._fotos) > 120:
                self._fotos.clear()
            img = QImage(p)
            if not img.isNull() and b > 0 and h > 0 and (img.width() != b or img.height() != h):
                img = img.scaled(b, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self._fotos[k] = None if img.isNull() else img
        return self._fotos[k]

    def _smiley_bild(self, name: str, kante: int = 0):
        """Server-Smiley (QImage, gemerkt) – schon hochwertig auf die gezeichnete Größe gebracht (eine scharfe
        128-px-Fassung flimmert sonst beim einfachen Verkleinern) – oder None."""
        from PySide6.QtGui import QImage
        if not hasattr(self, "_smileys"):
            self._smileys = {}
        p = emojis.pfad(name)
        k = (p, kante)
        if k not in self._smileys:
            img = QImage(p) if p else QImage()
            if not img.isNull() and kante > 0 and img.width() != kante:
                img = img.scaled(kante, kante, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
            self._smileys[k] = None if img.isNull() else img
        return self._smileys[k]

    def _grau_bild(self, b: dict) -> QPixmap:
        """Dasselbe Bild in Grau (alte Nachrichten ohne Farben, Wunsch 18.12.) – Helligkeit bleibt, Alpha bleibt."""
        import numpy as np
        from PySide6.QtGui import QImage
        bild = b.get("bild") or self._block_bild(b)
        img = bild.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        w, h = img.width(), img.height()
        a = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(h, img.bytesPerLine())[:, :w * 4]
        a = a.reshape(h, w, 4).astype(np.float32)
        l = (a[:, :, 2] * 0.30 + a[:, :, 1] * 0.59 + a[:, :, 0] * 0.11) * 0.92
        g = np.empty((h, w, 4), np.uint8)
        g[:, :, 0] = g[:, :, 1] = g[:, :, 2] = np.clip(l, 0, 255)
        g[:, :, 3] = a[:, :, 3]
        neu = QImage(g.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
        pm = QPixmap.fromImage(neu)
        pm.setDevicePixelRatio(bild.devicePixelRatio())
        b["grau"] = pm
        return pm

    def _hover_malen(self, p: QPainter, b: dict, y: float) -> None:
        s = self._s
        o = 1 * s if b.get("folge") else 4 * s
        lx = 2 * s
        r = QRectF(lx, y + o, self.width() - lx - 2 * s, b["h"] - o + 1 * s)
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, QColor(255, 255, 255, 34))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 6 * s, 6 * s)

    def _neuere_malen(self, p: QPainter) -> None:
        """Hochgeblättert: Knopf unten – runder Pfeil und „N neuere“, ein Klick springt zur neuesten Nachricht."""
        s, hover = self._s, self._pfeil_hover
        f = self._f["klein"]
        fm = QFontMetricsF(f)
        t = ue("{1} neuere", self._neuere)
        h = min(self._hinweis_hoehe() - 2 * s, 24 * s)
        r = QRectF(14 * s, self.height() - 4 * s - self._hinweis_hoehe() / 2 - h / 2, h + 7 * s + fm.horizontalAdvance(t) + 11 * s, h)
        self._pfeil = r.adjusted(-4 * s, -3 * s, 4 * s, 3 * s)
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, QColor("#6EE7A0"))
        g.setColorAt(1, QColor("#22D3EE"))
        p.setPen(QPen(QBrush(g), (1.6 if hover else 1.1) * s))
        p.setBrush(QColor(14, 40, 42, 245) if hover else QColor(10, 16, 20, 225))
        p.drawRoundedRect(r, h / 2, h / 2)
        m, d = QPointF(r.left() + h / 2, r.center().y()), h * 0.17
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(m, h / 2 - 3 * s, h / 2 - 3 * s)
        p.setPen(QPen(QColor(6, 20, 20), 1.9 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(m.x(), m.y() - d * 1.25), QPointF(m.x(), m.y() + d * 1.2))
        p.drawPolyline([QPointF(m.x() - d, m.y() + d * 0.25), QPointF(m.x(), m.y() + d * 1.25), QPointF(m.x() + d, m.y() + d * 0.25)])
        p.setFont(f)
        p.setPen(QColor("#FFFFFF" if hover else "#DCE2EA"))
        p.drawText(QRectF(r.left() + h + 4 * s, r.top(), r.width(), h),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), t)

    def _auswahl_malen(self, p: QPainter, b: dict) -> None:
        s = self._s
        o = 1 * s if b.get("folge") else 4 * s
        lx = 2 * s
        r = QRectF(lx, o, self.width() - lx - 2 * s, b["h"] - o + 1 * s)
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, farbe_a(b["farbe"], 120))
        g.setColorAt(0.55, farbe_a(b["farbe"], 40))
        g.setColorAt(1, farbe_a(b["farbe"], 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 6 * s, 6 * s)
        p.setBrush(farbe_a(b["farbe"], 230))              # ausgewählt: kräftige Kante links
        p.drawRoundedRect(QRectF(r.left(), r.top(), 3 * s, r.height()), 1.5 * s, 1.5 * s)
        # kein „↩ ANTWORTEN“-Schild mehr (überdeckte Text) – die Zeile über dem Feld zeigt, worauf du antwortest

    def _kopf_malen(self, p: QPainter, alpha: float, jetzt: float) -> None:
        """Kein Kanalname, keine Pille – nur kurze Hinweise, wenn etwas los ist: sendet …, ✓ Gesendet, Warnung."""
        s, d = self._s, channel.daten
        fk = self._f["klein"]
        fm = QFontMetricsF(fk)
        x, base = 16 * s, 3 * s + fm.ascent()
        maxb = self.width() - x - 4 * s
        meld = self._meldung[0] if self._meldung[0] and jetzt - self._meldung[2] < self.MELDUNG else ""
        if channel.sendet:
            p.setOpacity(0.55 + 0.45 * abs(((jetzt / 600) % 2) - 1))
            text_malen(p, _T(x, base, ue("sendet …"), fk, TUERKIS), s, 0.8)
        elif self._lade_bis:
            p.setOpacity(0.55 + 0.45 * abs(((jetzt / 600) % 2) - 1))
            text_malen(p, _T(x, base, "↑ " + ue("lädt ältere …"), fk, TUERKIS), s, 0.8)
        elif self._info[0] and jetzt < self._info[2]:
            p.setOpacity(max(0.0, min(1.0, (self._info[2] - jetzt) / 400)))
            text_malen(p, _T(x, base, fm.elidedText(self._info[0], Qt.TextElideMode.ElideRight, maxb), fk, self._info[1]), s, 0.8)
        elif meld:
            ab = jetzt - self._meldung[2]
            p.setOpacity(max(0.0, min(1.0, (self.MELDUNG - ab) / 600)))
            fb = {"ok": GRUEN, "warn": GELB, "fehler": "F06A6A"}.get(self._meldung[1], WEISS)
            text_malen(p, _T(x, base, fm.elidedText(("✓ " if self._meldung[1] == "ok" else "") + meld,
                                                    Qt.TextElideMode.ElideRight, maxb), fk, fb), s, 0.8)
        elif d["hinweis"]:
            p.setOpacity(1.0 if self.offen else 0.85)
            text_malen(p, _T(x, base, fm.elidedText(d["hinweis"], Qt.TextElideMode.ElideRight, maxb), fk, GELB), s, 0.8)
        elif self.offen and not d["kanal"]:
            text_malen(p, _T(x, base, ue("Liest Discord …"), fk, GRAU), s, 0.8)
        elif channel.rang_arbeit():
            self._arbeit_malen(p, x, base, maxb, jetzt)

    SPRUCH = 4200                                # ms je Spruch
    SPRUCH_WEICH = 500                           # … davon Ein- und Ausblenden

    def _arbeit_malen(self, p: QPainter, x: float, base: float, maxb: float, jetzt: float) -> None:
        """1.3.7 (Wunsch 26.12.: „coole Animation, motivierende Nachrichten, aber dezent“): blasse Zeile ganz oben, solange
        der Hub in einem ruhigen Moment Ränge nachliest. Drei Punkte wandern, die Sprüche wechseln weich."""
        s, (seit, ende), fk = self._s, channel.rang_arbeit(), self._f["klein"]
        fm = QFontMetricsF(fk)
        rahmen = max(0.0, min(1.0, (jetzt - seit) / self.SPRUCH_WEICH, (ende - jetzt) / self.SPRUCH_WEICH))
        for i, fb in enumerate((TUERKIS, "9D86F0", "E0559F")):
            hub = max(0.0, math.sin((jetzt / 260 - i * 0.9))) ** 2
            p.setOpacity(rahmen * (0.35 + 0.4 * hub))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#" + fb))
            r = (1.9 + 0.7 * hub) * s
            p.drawEllipse(QPointF(x + (2 + i * 8) * s, base - fm.ascent() * 0.32), r, r)
        nr, t = divmod(jetzt - seit, self.SPRUCH)
        sprueche = rang_sprueche()
        p.setOpacity(rahmen * 0.6 * max(0.0, min(1.0, t / self.SPRUCH_WEICH, (self.SPRUCH - t) / self.SPRUCH_WEICH)))
        text = sprueche[(int(seit) // 1000 + int(nr)) % len(sprueche)]
        text_malen(p, _T(x + 27 * s, base, fm.elidedText(text, Qt.TextElideMode.ElideRight, maxb - 27 * s), fk, "C3CBD6"), s, 0.7)
        p.setOpacity(1.0)


class _EingabeFeld(QLineEdit):
    def __init__(self, eltern, tasten):
        super().__init__(eltern)
        self._tasten = tasten
        self._s, self._ab, self._pre, self._an, self._anker = 1.0, 0.0, "", True, 0
        self._takt = QTimer(self)                        # Schreibmarke blinkt; beim Tippen bleibt sie an
        self._takt.setInterval(530)
        self._takt.timeout.connect(self._blinken)
        self.cursorPositionChanged.connect(lambda *_a: self._wach())
        self.textChanged.connect(lambda _t: self._wach())

    # --- 1.1.77 (Wunsch 22.12.): Schrift genau wie im Chat – gleiche Größe, Kontur und Schatten, @Namen hellblau -----
    def _blinken(self) -> None:
        self._an = not self._an
        self.update()

    def _wach(self) -> None:
        self._an = True
        if self.isVisible():
            self._takt.start()
        self.update()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._wach()

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        self._takt.stop()

    def inputMethodEvent(self, e) -> None:               # Akzente/IME: noch nicht fertiges Zeichen mitzeichnen
        super().inputMethodEvent(e)
        self._pre = e.preeditString()
        self.update()

    def _stuecke(self, text: str, y: float = 0.0) -> list:
        """[(Anfang, _T)] nebeneinander ab x = 0: Text weiß, @Namen hellblau, Emojis farbig."""
        erg, i, x = [], 0, 0.0
        lang = [re.escape(a) for a in self.namen() if " " in a] if "@" in text else []     # „@Night Rider“ gehört ganz dazu
        namen = f"@(?:{'|'.join(sorted(lang, key=len, reverse=True))})(?!\\w)|" if lang else ""
        for teil in re.split(rf"((?i:{namen}@[^\s@]+)|:[A-Za-z0-9_~\-]{{2,40}}:)", text):
            sm = self._smiley(teil)
            if sm is not None:
                erg.append((i, x, sm))
                i, x = i + len(teil), x + sm.breite
                continue
            for w, emo in _teile(teil):
                t = _T(0, y, w, self.font(), ERWAEHNUNG if teil.startswith("@") else WEISS, emoji=emo)
                erg.append((i, x, t))
                i, x = i + len(w), x + t.breite
        return erg

    bild_einfuegen = staticmethod(lambda: False)         # setzt ChatEingabe: Strg + V mit einem Bild
    namen = staticmethod(lambda: [])                     # wer im Kanal schreibt, setzt ChatEingabe
    bild = None                                          # (Name, Kante) -> QImage | None, setzt ChatEingabe

    def _smiley(self, teil: str):
        if self.bild is None or not emojis.GANZ.match(teil):
            return None
        kante = round(24 * self._s)
        img = self.bild(teil, round(kante * self.devicePixelRatioF()))
        return None if img is None else _Smiley(teil, img, kante, 3 * self._s)

    def _smiley_neben(self, vor: bool) -> str:
        """Smiley direkt vor bzw. hinter der Schreibmarke – es zählt als ein Zeichen."""
        t, c = self.text(), _py_index(self.text(), self.cursorPosition())
        for a, _x, st in self._stuecke(t):
            if isinstance(st, _Smiley) and (a < c <= a + len(st.text) if vor else a <= c < a + len(st.text)):
                return st.text
        return ""

    def _smiley_taste(self, e) -> bool:
        """←/→/Rücktaste/Entf über ein ganzes Smiley (die Zeichen von :name: sieht man ja nicht)."""
        k, K = e.key(), Qt.Key
        if k not in (K.Key_Left, K.Key_Right, K.Key_Backspace, K.Key_Delete) or ":" not in self.text():
            return False
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return False
        loeschen, vor = k in (K.Key_Backspace, K.Key_Delete), k in (K.Key_Left, K.Key_Backspace)
        if loeschen and self.hasSelectedText():
            return False
        n = self._smiley_neben(vor)
        if not n:
            return False
        halten = loeschen or bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if vor:
            self.cursorBackward(halten, len(n))
        else:
            self.cursorForward(halten, len(n))
        if loeschen:
            self.del_()
            self.textEdited.emit(self.text())
        return True

    def _x_bei(self, stuecke: list, i: int) -> float:
        """Abstand vom Textanfang bis vor das i-te Zeichen."""
        for a, x, t in reversed(stuecke):
            if i >= a:
                n = i - a
                return x + (t.breite if n >= len(t.text) else 0.0 if n <= 0 or isinstance(t, _Smiley) else
                            t.breite * n / len(t.text) if t.emoji else QFontMetricsF(t.font).horizontalAdvance(t.text[:n]))
        return 0.0

    def _zeichen_bei(self, px: float) -> int:
        """Mausstelle -> Python-Index."""
        text, st = self.text(), self._stuecke(self.text())
        ziel = px + self._ab - 3 * self._s               # 3 × Maßstab = Rand links (wie beim Zeichnen)
        return min(range(len(text) + 1), key=lambda i: abs(self._x_bei(st, i) - ziel))

    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(e)
            return
        self._anker = _qt_index(self.text(), self._zeichen_bei(e.position().x()))
        self.setCursorPosition(self._anker)

    def mouseMoveEvent(self, e) -> None:
        if e.buttons() & Qt.MouseButton.LeftButton:
            ziel = _qt_index(self.text(), self._zeichen_bei(e.position().x()))
            self.setSelection(self._anker, ziel - self._anker)

    def paintEvent(self, e) -> None:
        s = self._s
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        fm = QFontMetricsF(self.font())
        b, mitte = self.width(), self.height() / 2
        base = mitte + (fm.ascent() - fm.descent()) / 2
        text, c = self.text(), _py_index(self.text(), self.cursorPosition())
        voll = text[:c] + self._pre + text[c:]
        c += len(self._pre)
        st = self._stuecke(voll, base)
        ende = (st[-1][1] + st[-1][2].breite) if st else 0.0
        cx = self._x_bei(st, c)
        # langer Text: so verschieben, dass die Schreibmarke zu sehen ist
        rand = 3 * s
        self._ab = min(self._ab, max(0.0, ende - b + 2 * rand), cx)
        self._ab = max(self._ab, cx - b + 2 * rand, 0.0)
        p.translate(rand - self._ab, 0)
        if self.hasSelectedText():
            von = _py_index(text, self.selectionStart())
            x0, x1 = self._x_bei(st, von), self._x_bei(st, von + len(self.selectedText()))
            r = QRectF(x0 - 1 * s, mitte - fm.height() / 2, x1 - x0 + 2 * s, fm.height())
            g = QLinearGradient(r.left(), 0, r.right(), 0)
            g.setColorAt(0, farbe_a(TUERKIS, 110))
            g.setColorAt(1, farbe_a("9D86F0", 130))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, 4 * s, 4 * s)
        if not voll:
            text_malen(p, _T(0, base, fm.elidedText(self.placeholderText(), Qt.TextElideMode.ElideRight, b - 2 * rand),
                             self.font(), "98A2B3"), s, 0.8)
        for _a, x, t in st:
            if x + t.breite >= self._ab - rand and x <= self._ab + b:     # nur, was zu sehen ist
                p.save()
                p.translate(round(x), 0)
                if isinstance(t, _Smiley):
                    d = self.devicePixelRatioF()
                    bb, bh = t.img.width() / d, t.img.height() / d
                    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                    p.drawImage(QRectF(round((t.breite - bb) / 2), round(mitte - bh / 2), bb, bh), t.img)
                else:
                    text_malen(p, t, s)
                p.restore()
        if self._an and self.hasFocus() and not self.hasSelectedText():
            g = QLinearGradient(0, mitte - fm.height() * 0.42, 0, mitte + fm.height() * 0.42)
            g.setColorAt(0, QColor("#" + TUERKIS))
            g.setColorAt(1, QColor("#9D86F0"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(round(cx) - 0.2 * s, mitte - fm.height() * 0.42, max(1.6, 1.8 * s), fm.height() * 0.84), s, s)
        p.end()

    def event(self, e) -> bool:
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.Type.KeyPress and e.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self._tasten("tab")
            return True
        return super().event(e)

    def keyPressEvent(self, e) -> None:
        k = {Qt.Key.Key_Escape: "esc", Qt.Key.Key_Up: "hoch", Qt.Key.Key_Down: "runter",
             Qt.Key.Key_PageUp: "seite_hoch", Qt.Key.Key_PageDown: "seite_runter"}.get(e.key())
        if k is None and self.pfeile is not None and self.pfeile():
            k = {Qt.Key.Key_Left: "links", Qt.Key.Key_Right: "rechts"}.get(e.key())     # Smiley-Tafel offen
        if k:
            self._tasten(k, e.isAutoRepeat())
            return
        if self._smiley_taste(e) or e.matches(QKeySequence.StandardKey.Paste) and self.bild_einfuegen():
            return
        super().keyPressEvent(e)

    pfeile = None                                        # pfeile() -> gehören ←/→ gerade der Smiley-Tafel?


def _py_index(t: str, q: int) -> int:
    """Qt-Position (UTF-16-Einheiten) -> Python-Index (Zeichen)."""
    n = 0
    for i, ch in enumerate(t):
        if n >= q:
            return i
        n += 2 if ord(ch) > 0xFFFF else 1
    return len(t)


def _qt_index(t: str, i: int) -> int:
    """Python-Index -> Qt-Position (UTF-16-Einheiten)."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in t[:i])


class ChatFlug(QWidget):
    """1.1.80 (Wunsch 23.12.): Fragt der Hub im Chat, gleitet die fertige Nachricht vom Kasten „Im Chat gefragt“ oben
    nach rechts unten auf ihren Platz im Chat. Es ist von Anfang an dasselbe Bild, das der Chat danach zeigt – nichts
    verwandelt sich, sie landet pixelgenau. (Bis 1.1.79 tippte sie sich unten ins Eingabefeld und stieg als Pille auf.)
    Das Fenster ist nur so groß wie die Nachricht und wird nur verschoben. Klickt durch, nimmt nie den Fokus."""
    WARTEN, FLUG, UEBER = 160, 1000, 140                 # ms: Kasten steht erst kurz · Gleiten · Übergabe an den Chat
    ANKUNFT = WARTEN + FLUG
    PLATZ_AB, PLATZ = 330, 380                           # Chat macht Platz – fertig, bevor sie unten einschwenkt

    def __init__(self, overlay):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("GTA Hub Kanal – Nachricht")
        self.overlay, self.bild, self._seit, self._start, self._quer = overlay, None, 0.0, QPointF(), 0.25
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._uhr.timeout.connect(self._tick)

    def starten(self, kasten) -> bool:
        """kasten = Fenster des grünen Kastens (die Nachricht kommt dahinter hervor). False = geht nicht."""
        z = self.overlay.landeplatz()
        if z is None:
            return False
        bild, _ziel, _deck, breite = z
        g, dpr = kasten.geometry(), bild.devicePixelRatio()
        # links am Chat vorbei: nie über andere Nachrichten hinweg (Chat sehr breit -> normal einreihen)
        x = min(g.x() + (g.width() - breite) / 2, self.overlay.x() - breite - 8)
        if x < g.x() - breite * 0.4:
            return False
        self._start = QPointF(x, g.y() + (g.height() - bild.height() / dpr) / 2)
        # breiter Chat fängt fast unter dem Kasten an: dann erst ganz hinunter, danach zur Seite
        frei = (self.overlay.x() - x - breite) / max(1.0, self.overlay.x() - x)
        self._quer = 0.25 if frei >= 0.35 else 0.55
        self._seit = clock.jetzt()
        self.setWindowOpacity(0.0)
        self._setzen(0.0)
        self.show()
        kasten.raise_()                                  # sie gleitet hinter dem Kasten hervor
        self._uhr.start(16)
        return True

    def _setzen(self, t: float) -> bool:
        z = self.overlay.landeplatz()
        if z is None or not self.overlay.isVisible():
            return False
        bild, ziel, deck, _breite = z                    # jedes Mal frisch: kommt etwas dazu, wandert das Ziel mit
        if bild is not self.bild:
            self.bild = bild
            dpr = bild.devicePixelRatio()
            self.resize(round(bild.width() / dpr), round(bild.height() / dpr))
            self.update()
        a = max(0.0, min(1.0, (t - self.WARTEN) / self.FLUG))
        # Bogen: erst hinunter, dann nach rechts in die freie Zeile (beides sanft los, sanft an, überlappend)
        kx, ky = (v * v * v * (v * (6 * v - 15) + 10) for v in (max(0.0, (a - self._quer) / (1 - self._quer)), min(1.0, a / 0.6)))
        self.move(round(self._start.x() + (ziel.x() - self._start.x()) * kx),
                  round(self._start.y() + (ziel.y() - self._start.y()) * ky))
        ein = min(1.0, a / 0.18)
        blass = max(0.0, (a - 0.55) / 0.45)              # landet so blass, wie sie bis zum Ankommen im Kanal ist
        weg = max(0.0, min(1.0, (t - self.ANKUNFT) / self.UEBER))
        self.setWindowOpacity(ein * (1 + (deck - 1) * blass) * (1 - weg))
        return True

    def _tick(self) -> None:
        t = clock.jetzt() - self._seit
        if t > self.ANKUNFT + self.UEBER or not self._setzen(t):
            self._uhr.stop()
            self.hide()
            self.bild = None

    def paintEvent(self, e) -> None:
        if self.bild is not None:
            p = QPainter(self)
            p.drawPixmap(0, 0, self.bild)
            p.end()


class ChatEingabe(_Zeiger, QWidget):
    """T in GTA: Eingabe unter dem Overlay. ↑/↓ = Nachricht zum Antworten wählen (über die gezeigten hinaus: blättern,
    ganz oben: ältere nachladen), Bild↑/↓ = blättern, @ + Tab = Namen ergänzen, Enter = senden (gibt GTA den Fokus
    zurück), Esc = Antwort verwerfen bzw. zu. Maus aufs Overlay: Klick = antworten, Rechtsklick = @Name."""

    def __init__(self, overlay: ChatOverlay | None = None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("GTA Hub Kanal – schreiben")
        self.overlay = overlay
        self.erlaubt = lambda h: False           # Karte bei T: diese Fenster dürfen vorne sein, ohne dass T zugeht
        self.bei_zu = None                       # Hub: Karte wieder verstecken
        if overlay is not None:
            overlay.eingabe = self
        self.feld = _EingabeFeld(self, self._taste)
        self.feld.textChanged.connect(lambda _t: channel.getippt())      # 1.3.15: solange keine Fotos im Browser
        self.feld.setMaxLength(channel.MAX_ZEICHEN)
        self.feld.returnPressed.connect(self._enter)
        self.feld.textEdited.connect(lambda _t: self._vorschlaege_neu())
        self.feld.cursorPositionChanged.connect(lambda *_a: self._vorschlaege_neu())
        from .smileypanel import SmileyKnopf, SmileyTafel
        self._bilder = None                      # Bildspeicher ohne Overlay (Tests)
        self.feld.bild = self._smiley_bild
        self.tafel = SmileyTafel(self._smiley_bild, self.smiley_einfuegen)
        self.knopf = SmileyKnopf(self, self.tafel_umschalten)
        from .snapshot import KameraKnopf
        self.kamera = KameraKnopf(self, self.foto_machen)
        self.kamera.setToolTip(ue("Screenshot aus GTA mitschicken"))
        self.orte = None                         # Teleporter-Fenster, vom Hub gesetzt (bekommt das Mausrad, wenn die Maus darüber steht)
        self.bild = self._bild_fertig = None     # angehängter Screenshot: QImage, (PNG, DIB)
        self._bild_feld = QRectF()               # Vorschau im Feld, Klick nimmt das Bild wieder weg
        self._foto = None                        # solange der Bereich aufgezogen wird
        self.feld.bild_einfuegen = self._einfuegen
        self.feld.namen = lambda: self.overlay.autoren() if self.overlay else []
        self.feld.pfeile = lambda: self.tafel.isVisible() or self._im_zyklus()
        self._smiley_vor = []                    # „:kek“ getippt: passende Smileys als Chips über dem Feld
        self._smiley_chips = []                  # [(QRectF, Name)] fürs Anklicken
        self.gta = 0
        self.antwort = None                      # gewählte Nachricht (dict)
        self._vorschlaege = []
        self._zyklus = None                      # (Präfix, Index) beim wiederholten Tab
        self._s = 1.0
        self.rad = None                          # rad(an): Maus-Hook soll das Rad abfangen (Hub setzt das)
        self._offen_seit = 0.0
        self._wache = QTimer(self)               # Alt+Tab & Co.: Eingabe nicht ohne Fokus stehen lassen
        self._wache.setInterval(200)
        self._wache.timeout.connect(self._wache_pruefen)

    # --- öffnen / schließen -------------------------------------------------------------------------------------
    TEXT_AB = 20                                 # so weit rechts vom Rand fängt der Text an (das Feld ist dort rund)
    chat = True                                  # False = T ohne Discord-Chat: nur Teleporter und Karte, kein Schreibfeld
    ist_offen = False                            # 1.1.57: für den Ton-Thread (GTA gilt bei offener Eingabe als vorne)

    def _ohne_chat(self, r) -> None:
        """Nur die Hinweiszeile unten in der Mitte; das Fenster hält den Fokus, damit die Maus frei ist und Esc schließt."""
        self._s = s = max(0.6, r[3] / 1080)
        self._kz, self._fh = round(30 * s), 0
        b = round(260 * s)
        self.setGeometry(r[0] + (r[2] - b) // 2, r[1] + r[3] - self._kz - round(40 * s), b, self._kz)
        self.bild = self.antwort = None
        self._vorschlaege, self._smiley_vor = [], []

    def oeffnen(self, gta: int, r, chat: bool = True) -> None:
        self.gta, self.gta_rechteck, self.chat = gta, r, chat
        for w in (self.feld, self.knopf, self.kamera):
            w.setVisible(chat)
        if not chat:
            self._ohne_chat(r)
            self._zeigen()
            return
        g = channel.overlay_groesse()
        self._s = s = max(0.6, r[3] / 1080 * g["schrift"] / 100)
        x, y, w, h = (self.overlay or ChatOverlay()).flaeche(r)
        self._kz = round(26 * s)                 # Zeile über dem Feld (Antwort / Vorschläge / Hilfe)
        self._fh = round(36 * s)                 # Wunsch 18.12.: Feld schlanker, passt zur Chat-Schrift
        hoch = self._kz + self._fh + round(4 * s)
        self.setGeometry(x, min(y + h + round(4 * s), r[1] + r[3] - hoch - 4), w, hoch)
        text, self._bild_fertig = channel.nicht_raus[-1] if channel.nicht_raus else ("", None)     # ging nicht raus: gleich wieder da
        self.bild = self._bild_fertig and QImage.fromData(self._bild_fertig[0])
        self.stil()                              # erst jetzt: neben einem Bild fängt das Feld weiter rechts an
        self.feld.setText(text)
        channel.nicht_raus.clear()
        self.antwort, self._vorschlaege, self._zyklus, self._smiley_vor = None, [], None, []
        self.tafel_zu()
        if self.overlay:
            self.overlay.setzen(offen=True, auswahl="")
        self._zeigen()

    def _zeigen(self) -> None:
        self.ist_offen = True
        self.show()
        self.raise_()
        self.activateWindow()
        winapi.aktivieren(int(self.winId()))
        (self.feld if self.chat else self).setFocus()
        self._offen_seit = clock.jetzt()
        self._wache.start()
        if self.rad:
            self.rad(True)

    def stil(self) -> None:
        """Lage und Schrift des Felds – dieselbe Schrift und Größe wie der Text im Chat (1.1.77)."""
        s = self._s
        kn = self._fh - round(6 * s)
        self.knopf.setGeometry(self.width() - round(8 * s) - kn, self._kz + round(3 * s), kn, kn)
        self.kamera.setGeometry(self.knopf.x() - kn, self._kz + round(3 * s), kn, kn)
        links, self._bild_feld = round(self.TEXT_AB * s), QRectF()
        if self.bild is not None:                # Vorschau links im Feld
            bh = kn - 4 * s
            bb = min(120 * s, bh * self.bild.width() / max(1, self.bild.height()))
            self._bild_feld = QRectF(links, self._kz + 5 * s, bb, bh)
            links += round(bb + 6 * s)
        self.feld.setGeometry(links, self._kz + round(3 * s), self.kamera.x() - links - round(2 * s), kn)
        self.feld._s = s
        self.feld.setFont(gta_schrift(17 * s))
        self.feld.setStyleSheet("QLineEdit { background: transparent; border: none; padding: 0; }")
        self.feld.setPlaceholderText(ue("Nachricht an # {1}", channel.daten["kanal"] or "…"))

    def _zu(self, merken: bool = False) -> None:
        self.ist_offen = False
        self._wache.stop()
        if self.rad:
            self.rad(False)
        self.tafel_zu()
        self.hide()
        if self.overlay and self.chat:
            self.overlay.setzen(offen=False, auswahl="", merken=merken)
        if self.bei_zu:
            self.bei_zu()

    def _wache_pruefen(self) -> None:
        """Weder Eingabe noch Overlay vorne (Alt+Tab, Win-Taste …) -> zu. Sonst bliebe ein Feld ohne Fokus über GTA
        stehen, in das man nicht schreiben kann. Gleich nach dem Öffnen darf GTA noch kurz vorne sein."""
        if not self.isVisible():
            self._wache.stop()
            return
        if self.tafel.isVisible():
            self.tafel.auffrischen()             # Ladebild fertig?
        if self._foto is not None:
            return
        if channel.sendet:                       # der Browser zuckt beim Senden kurz nach vorne: offen bleiben
            return
        vorne = winapi.vordergrund()
        if vorne == int(self.winId()):
            return
        ov = self.overlay
        if ov is not None and ov.isVisible() and vorne == int(ov.winId()):
            return
        if self.erlaubt(vorne):
            return
        if channel.nachlesen_vorne(vorne):
            self._fokus()
            return
        if vorne == self.gta and clock.jetzt() - self._offen_seit < 600:
            return
        self._zu(merken=True)

    def wheelEvent(self, e) -> None:
        if self.overlay is not None:
            self.overlay.rad(e.angleDelta().y())

    # --- Screenshot (1.7.0) ------------------------------------------------------------------------------------
    def foto_machen(self) -> None:
        from .snapshot import Ausschnitt, aufnehmen
        img = aufnehmen(self.gta)
        if img is None or self._foto is not None:
            return
        self.tafel_zu()
        self._foto = Ausschnitt(img, self.gta_rechteck, self._s, self._foto_fertig)
        self._foto.auf()

    def _foto_fertig(self, bild) -> None:
        self._foto = None
        if bild is not None:
            self.bild_setzen(bild)
        self._offen_seit = clock.jetzt()
        self._fokus()

    def bild_setzen(self, bild) -> None:
        """Bild anhängen (None = wieder weg)."""
        from .snapshot import verpacken
        self.bild = bild if bild is not None and not bild.isNull() else None
        self._bild_fertig = verpacken(self.bild) if self.bild is not None else None
        self.stil()
        self.update()

    def _einfuegen(self) -> bool:
        """Strg + V mit einem Bild in der Zwischenablage (z. B. aus dem Snipping Tool)."""
        q = QApplication.clipboard()
        if q.mimeData().hasText() or not q.mimeData().hasImage():
            return False
        self.bild_setzen(q.image())
        return True

    # --- Smileys (1.1.84) ---------------------------------------------------------------------------------------
    def _smiley_bild(self, name: str, kante: int = 0):
        if self.overlay is not None:
            return self.overlay._smiley_bild(name, kante)
        self._bilder = self._bilder or type("_Ablage", (), {})()
        return ChatOverlay._smiley_bild(self._bilder, name, kante)

    def tafel_umschalten(self) -> None:
        if self.tafel.isVisible():
            self.tafel_zu()
        else:
            s = self._s
            g = getattr(self, "gta_rechteck", None)
            channel.smileys_pruefen()                  # was darf dieses Konto verschicken? (beim ersten Mal mit Ladebild)
            self.tafel.auf(self.x(), self.y() - round(1 * s), self.width(), s, (g[1] + round(8 * s)) if g else 0,
                           channel.smileys_laden, channel.smileys_stand)
            self.knopf.offen = True
            self.knopf.update()
            self._vorschlaege_neu()
        self.update()
        self._fokus()

    def tafel_zu(self) -> None:
        if self.tafel.isVisible():
            self.tafel.zu()
        self.knopf.offen = False
        self.knopf.update()
        self._vorschlaege_neu()
        self.update()

    def smiley_einfuegen(self, name: str) -> None:
        """An der Schreibstelle einsetzen (ein angefangenes „:kek“ wird ersetzt), Leerzeichen drumherum."""
        t, c = self.feld.text(), self._cursor()
        if not name.startswith(":"):                         # normales Emoji: einfach ein Zeichen mehr
            if len(t) + len(name) <= channel.MAX_ZEICHEN:
                self.feld.insert(name)
            self._fokus()
            return
        m = re.search(r":[A-Za-z0-9_~\-]*$", t[:c])
        a = m.start() if m and (m.start() == 0 or t[m.start() - 1] == " ") else c
        neu = ("" if a == 0 or t[a - 1] == " " else " ") + name + " "
        rest = t[c:].lstrip(" ")
        if len(t[:a] + neu + rest) <= channel.MAX_ZEICHEN:
            self.feld.setText(t[:a] + neu + rest)
            self._cursor_setzen(a + len(neu))
            self._vorschlaege_neu()
        self._fokus()

    def mousePressEvent(self, e) -> None:
        if self._bild_feld.contains(e.position()):
            self.bild_setzen(None)
            return
        for r, name in self._smiley_chips:
            if r.contains(e.position()):
                self.smiley_einfuegen(name)
                return
        super().mousePressEvent(e)

    def abbrechen(self) -> None:
        self._zu()
        self._gta_vor()

    def _gta_vor(self):
        """GTA wieder nach vorne, im Hintergrund – das Zugehen läuft sofort weich (1.1.53). 1.7.7: gleich beim Zugehen statt
        in der Sende-Reihe, und nie, wenn T schon wieder offen ist. Sonst verlor der Chat beim Tippen den Fokus."""
        faden = threading.Thread(target=winapi.zurueckgeben, args=(self.gta,), kwargs={"gilt": lambda: not self.ist_offen}, daemon=True)
        if self.gta and winapi.existiert(self.gta):
            faden.start()
            return faden
        return None

    RUHE_ZU = 320                                # ms nach Enter: so lange gehört der Prozessor dem Zuklappen
    PULS = 40                                    # 1.3.15: … außer die Oberfläche ist flott – dann geht es gleich los.
    PULS_FLOTT = 110                             # Kommt der Puls (nach 40 ms bestellt) bis dahin an, hängt der PC nicht.

    def _puls(self) -> None:
        self._puls_um = clock.jetzt()

    def _ruhe_abwarten(self, um: float) -> None:
        """Im Sende-Thread: auf einem flotten PC nur den Puls abwarten, sonst wie bisher bis zum Ende des Zuklappens."""
        while clock.jetzt() - um < self.RUHE_ZU:
            if um < self._puls_um:
                if self._puls_um - um <= self.PULS_FLOTT:
                    return
                break
            clock.schlafen(5)
        clock.schlafen(max(0.0, self.RUHE_ZU - (clock.jetzt() - um)))

    def _enter(self) -> None:
        """1.1.104 (Video vom Bruder, 24.12.: 3 s bis zur blassen Nachricht): Sie wird als Allererstes gezeichnet, erst
        danach geht die Eingabe zu und das Senden los. Sein PC hatte zwischen Enter und dem nächsten Bild 2 s keine
        Rechenzeit für die Oberfläche – GTA nach vorne holen und Discord lesen liefen genau dann. Beides macht der
        Sende-Thread, das Lesen erst, wenn der Chat fertig zugeklappt ist."""
        um, t = clock.jetzt(), self.feld.text().strip()
        bild = self._bild_fertig
        gezeigt = bool(self.overlay) and channel.kann_senden(t, bild)
        if gezeigt:
            self.overlay.ausstehend(t, bool(bild))
            self.overlay.repaint()                   # gleich jetzt zeichnen, nicht erst im nächsten Takt
        antwort = {"id": self.antwort.get("id", ""), "autor": self.antwort.get("autor", "")} if self.antwort else None
        gta = self.gta if self.gta and winapi.existiert(self.gta) else 0
        self._puls_um = 0.0
        self._zu()
        zurueck = self._gta_vor()                    # 1.3.5: GTA sofort zurück, auch bei einer Antwort
        QTimer.singleShot(self.PULS, self._puls)
        if (t or bild) and self.overlay:
            self.overlay.gesendet_um = clock.jetzt()
        def vorher() -> None:
            if zurueck:
                zurueck.join(1)
            emojis.benutzt_merken(t)                 # schreibt eine Datei
            self._ruhe_abwarten(um)
        geschickt = bool(t or bild) and channel.senden(t, gta, antwort, vorher=vorher, bild=bild)
        if gezeigt and not geschickt:
            self.overlay.ausstehend_weg()

    def changeEvent(self, e) -> None:
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.Type.ActivationChange and self.isVisible() and not self.isActiveWindow():
            QTimer.singleShot(150, self._noch_vorne)
        super().changeEvent(e)

    def _noch_vorne(self) -> None:
        """Fokus weg: aufs Overlay geklickt -> Fokus zurück; woanders hingeklickt -> zu, ohne zu senden."""
        if not self.isVisible() or self.isActiveWindow() or self._foto is not None:
            return
        ov = self.overlay
        if ov is not None and ov.isVisible() and winapi.vordergrund() == int(ov.winId()):
            self._fokus()
            return
        if self.erlaubt(winapi.vordergrund()):           # in die Karte geklickt: T bleibt offen
            return
        if channel.nachlesen_vorne(winapi.vordergrund()):
            self._fokus()
            return
        self._zu(merken=True)

    def _fokus(self) -> None:
        if not self.isActiveWindow():
            winapi.aktivieren(int(self.winId()))
        (self.feld if self.chat else self).setFocus()

    def keyPressEvent(self, e) -> None:
        """Nur ohne Chat: dann hat kein Feld den Fokus. Esc oder nochmal T schließt."""
        if not self.chat and e.key() in (Qt.Key.Key_Escape, Qt.Key.Key_T) and not e.isAutoRepeat():
            self.abbrechen()

    # --- Tasten -------------------------------------------------------------------------------------------------
    def _taste(self, k: str, gehalten: bool = False) -> None:
        if self.tafel.isVisible():               # 1.1.84: Pfeile, Tab und Esc gehören der Smiley-Auswahl
            if k == "esc":
                self.tafel_zu()
            elif k == "tab":
                n = self.tafel.markiert()
                if n:
                    self.smiley_einfuegen(n)
            else:
                self.tafel.taste(k)
            return
        if gehalten and k != "esc" and self.overlay and not self.overlay.weiter_halten():
            return                               # Taste gehalten: erst weiter, wenn der Chat hinterhergekommen ist
        if k == "esc":
            if self._smiley_vor:
                self._smiley_vor = []
                self.update()
            elif self._vorschlaege:
                self._vorschlaege = []
                self.update()
            elif self.antwort:
                self._waehlen(None)
            else:
                self.abbrechen()
        elif k in ("hoch", "runter"):
            liste = self.overlay.waehlbar() if self.overlay else []
            keys = [schluessel(x) for x in liste]
            i = keys.index(schluessel(self.antwort)) if self.antwort and schluessel(self.antwort) in keys else -1
            if k == "hoch":
                if i >= len(liste) - 1:              # ganz oben: Discord ältere nachladen lassen
                    if self.overlay:
                        self.overlay.aeltere()
                    return
                i += 1
            else:
                i = max(-1, i - 1)
            self._waehlen(liste[i] if i >= 0 else None)
        elif k in ("seite_hoch", "seite_runter"):
            if self.overlay:
                self.overlay.blaettern(5 if k == "seite_hoch" else -5)
        elif k == "tab":
            self._tab()
        elif k in ("links", "rechts"):
            self._tab(1 if k == "rechts" else -1, pfeil=True)

    def _im_zyklus(self) -> bool:
        """Gehören ←/→ gerade den @Namen? Nur wenn welche angeboten werden und der Cursor direkt dahinter steht."""
        if not self._vorschlaege:
            return False
        _a, c, wort = self._wort_am_cursor()
        return wort.startswith("@") and not self.feld.text()[c:].strip()

    def _waehlen(self, n) -> None:
        self.antwort = n
        if self.overlay:
            self.overlay.setzen(auswahl=schluessel(n) if n else "")
        self.update()

    def antworten_auf(self, n) -> None:
        """Klick auf eine Nachricht: darauf antworten (nochmal = doch nicht)."""
        gleich = self.antwort is not None and schluessel(self.antwort) == schluessel(n)
        self._waehlen(None if gleich else n)
        self._fokus()

    def erwaehnen(self, n) -> None:
        """Rechtsklick auf eine Nachricht: @Name an der Schreibstelle einfügen."""
        name = (n.get("autor") or "").strip()
        if name:
            t, c = self.feld.text(), self._cursor()
            self.feld.insert(("" if c == 0 or t[c - 1] == " " else " ") + "@" + name + " ")
            self._vorschlaege_neu()
        self._fokus()

    def _cursor(self) -> int:
        """Cursor als Python-Index: Qt zählt UTF-16-Einheiten, ein Emoji (🔥) sind dort 2."""
        return _py_index(self.feld.text(), self.feld.cursorPosition())

    def _cursor_setzen(self, i: int) -> None:
        t = self.feld.text()
        self.feld.setCursorPosition(_qt_index(t, min(len(t), max(0, i))))

    def _wort_am_cursor(self) -> tuple:
        """-> (Anfang, Ende, Wort) vor dem Cursor. Direkt nach einer Tab-Ergänzung („@Name “) zählt dieser Name, und ein
        Name mit Leerzeichen zählt ganz, auch halb getippt („@Night Ri“)."""
        t, c = self.feld.text(), self._cursor()
        at = t.rfind("@", 0, c)
        if at >= 0 and (at == 0 or t[at - 1] == " ") and " " in t[at:c]:
            if self._zyklus and t[c - 1] == " " and t[at + 1:c - 1] in self._kandidaten(self._zyklus[0]):
                return at, c, t[at:c - 1]
            if any(a.lower().startswith(t[at + 1:c].lower()) for a in self.feld.namen()):
                return at, c, t[at:c]
        a = c
        while a > 0 and t[a - 1] != " ":
            a -= 1
        return a, c, t[a:c]

    def _kandidaten(self, praefix: str) -> list:
        alle = self.overlay.autoren() if self.overlay else []
        p = praefix.lower()
        vorne = [a for a in alle if a.lower().startswith(p)]
        drin = [a for a in alle if p and p in a.lower() and a not in vorne]
        return vorne + drin

    def _vorschlaege_neu(self) -> None:
        _a, _c, wort = self._wort_am_cursor()
        auf = self.tafel.isVisible()                         # offen: „:kek“ filtert die Tafel, sonst Chips
        if auf:
            self.tafel.suchen(wort[1:] if re.match(r"^:[A-Za-z0-9_~\-]*$", wort) else "")
        chips = emojis.auswahl(wort)[1][:6] if not auf and re.match(r"^:[A-Za-z0-9_~\-]{2,}$", wort) else []
        if chips != self._smiley_vor:
            self._smiley_vor = chips
            self.update()
        neu = self._kandidaten(wort[1:]) if wort.startswith("@") else []
        if self._zyklus and wort.startswith("@") and wort[1:] in self._kandidaten(self._zyklus[0]):
            return                                       # gerade per Tab ergänzt – Liste stehen lassen
        self._zyklus = None
        if neu != self._vorschlaege:
            self._vorschlaege = neu
            self.update()

    def _tab(self, schritt: int = 1, pfeil: bool = False) -> None:
        """Tab setzt den markierten Namen ein und geht dann weiter. ←/→ gehen gleich einen weiter (2.0)."""
        if self._smiley_vor and not pfeil:
            self.smiley_einfuegen(self._smiley_vor[0])
            return
        a, c, wort = self._wort_am_cursor()
        t = self.feld.text()
        if wort.startswith("@"):
            if self._zyklus:
                praefix, i = self._zyklus
                kand = self._kandidaten(praefix)
                i = (i + schritt) % len(kand) if kand else 0
            else:
                praefix = wort[1:]
                kand = self._kandidaten(praefix)
                i = schritt % len(kand) if pfeil and kand else 0
            if not kand:
                return
            name = kand[i]
            self._zyklus = (praefix, i)
        else:
            name = (self.antwort or {}).get("autor") or next(iter(self.overlay.autoren() if self.overlay else []), "")
            if not name:
                return
            self._zyklus = None
        ende = c
        while ende < len(t) and t[ende] == " ":
            ende += 1
        neu = t[:a] + "@" + name + " " + t[ende:]
        self.feld.setText(neu[:channel.MAX_ZEICHEN])
        self._cursor_setzen(a + len(name) + 2)
        self._vorschlaege = self._kandidaten(self._zyklus[0]) if self._zyklus else []
        self.update()

    # --- Malen --------------------------------------------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.chat:
            self._zeile_tasten(p, False)
            return
        self._feld_malen(p)
        if self.bild is not None:
            self._vorschau_malen(p)
        self._smiley_chips = []
        tafel = self.tafel.isVisible()
        if self._smiley_vor and not tafel:
            self._zeile_smileys(p)
        elif self._vorschlaege:
            self._zeile_namen(p)
        elif self.antwort and not tafel:
            self._zeile_antwort(p)
        else:
            self._zeile_tasten(p, tafel)
        p.end()

    def _feld_malen(self, p: QPainter) -> None:
        """Getöntes Glas mit Verlaufsrand (kein schwarzer Kasten)"""
        s = self._s
        r = QRectF(1.5 * s, self._kz + 1.5 * s, self.width() - 3 * s, self._fh - 3 * s)
        g, rand = QLinearGradient(r.left(), 0, r.right(), 0), QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, QColor(17, 19, 28, 232))
        g.setColorAt(0.6, QColor(24, 20, 36, 226))
        g.setColorAt(1, QColor(34, 20, 40, 220))
        rand.setColorAt(0, QColor("#" + TUERKIS))
        rand.setColorAt(0.5, QColor("#9D86F0"))
        rand.setColorAt(1, QColor("#E0559F"))
        p.setPen(QPen(QBrush(rand), 1.6 * s))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        innen = r.adjusted(2.2 * s, 2.2 * s, -2.2 * s, -2.2 * s)          # feiner Glanz innen
        p.setPen(QPen(QColor(255, 255, 255, 16), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(innen, innen.height() / 2, innen.height() / 2)

    def _vorschau_malen(self, p: QPainter) -> None:
        """Angehängter Screenshot, mit ✕ in der Ecke: Klick nimmt ihn weg"""
        s, f = self._s, self._bild_feld
        weg = QPainterPath()
        weg.addRoundedRect(f, 4 * s, 4 * s)
        p.save()
        p.setClipPath(weg)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        hoch = f.width() * self.bild.height() / max(1, self.bild.width())
        p.drawImage(QRectF(f.left(), f.center().y() - hoch / 2, f.width(), hoch) if hoch > f.height() else f, self.bild)
        p.restore()
        p.setPen(QPen(QColor("#" + TUERKIS), 1.2 * s))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(weg)
        d = 5.5 * s
        m, k = QPointF(f.right() - d * 0.6, f.top() + d * 0.6), d * 0.42
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(14, 17, 24, 240))
        p.drawEllipse(m, d, d)
        p.setPen(QPen(QColor("#F1F4F8"), 1.4 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(m.x() - k, m.y() - k), QPointF(m.x() + k, m.y() + k))
        p.drawLine(QPointF(m.x() - k, m.y() + k), QPointF(m.x() + k, m.y() - k))

    # --- die Zeile über dem Feld: Smiley-Chips, Namen, worauf geantwortet wird oder die Tasten
    def _zeilenschrift(self) -> tuple:
        """-> (Schrift, Maße, Mitte der Zeile, Grundlinie)"""
        f = gta_schrift(13.5 * self._s)
        fm, mitte = QFontMetricsF(f), self._kz / 2
        return f, fm, mitte, mitte + (fm.ascent() - fm.descent()) / 2

    def _zeile_smileys(self, p: QPainter) -> None:
        s, w = self._s, self.width()
        f, fm, mitte, base = self._zeilenschrift()
        x, dpr, k = 6 * s, self.devicePixelRatioF(), round(20 * s)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for i, name in enumerate(self._smiley_vor):
            img = self._smiley_bild(name, round(k * dpr))
            t = fm.elidedText(name.strip(":"), Qt.TextElideMode.ElideRight, 110 * s)
            b = k + fm.horizontalAdvance(t) + 17 * s
            if img is None or x + b > w - 34 * s:
                break
            chip = QRectF(x, mitte - fm.height() / 2 - 3 * s, b, fm.height() + 6 * s)
            if i == 0:
                pille_malen(p, chip, TUERKIS, "9D86F0", 235)
            else:
                pille_malen(p, chip, "14181F", "221A2C", 235, rand="9D86F0")
            bb, bh = img.width() / dpr, img.height() / dpr
            p.drawImage(QRectF(round(chip.left() + 6 * s + (k - bb) / 2), round(mitte - bh / 2), bb, bh), img)
            if i == 0:
                schrift(p, chip.left() + k + 10 * s, base, t, f, "0B1220")
            else:
                text_malen(p, _T(chip.left() + k + 10 * s, base, t, f, WEISS), s, 0.7)
            self._smiley_chips.append((chip, name))
            x += b + 6 * s
        text_malen(p, _T(x + 2 * s, base, ue("Tab"), f, "DCE2EA"), s, 0.7)

    def _zeile_namen(self, p: QPainter) -> None:
        s = self._s
        f, fm, mitte, base = self._zeilenschrift()
        x, gewaehlt = 6 * s, self._zyklus[1] % len(self._vorschlaege) if self._zyklus else 0
        text, rand = "← →  " + ue("Tab"), self.width() - 90 * s
        breiten = [fm.horizontalAdvance("@" + n) + 16 * s for n in self._vorschlaege]
        ab = 0                                       # so weit weiterrücken, dass der gewählte immer ganz zu sehen ist
        while ab < gewaehlt and sum(breiten[ab:gewaehlt + 1]) + 6 * s * (gewaehlt - ab + 1) > rand:
            ab += 1
        for i, name in enumerate(self._vorschlaege):
            t, farbe, b = "@" + name, autor_farbe(name), breiten[i]
            if i < ab:
                continue
            if i > ab and x + b > rand:
                break
            chip = QRectF(x, mitte - fm.height() / 2 - 2 * s, b, fm.height() + 4 * s)
            if i == gewaehlt:
                pille_malen(p, chip, farbe, hell(farbe, 0.4).name()[1:], 235)
                schrift(p, chip.left() + 8 * s, base, t, f, "0B1220")
            else:
                pille_malen(p, chip, farbe, farbe, 40, rand=farbe)
                text_malen(p, _T(chip.left() + 8 * s, base, t, f, WEISS), s, 0.7)
            x += b + 6 * s
        text_malen(p, _T(x + 2 * s, base, text, f, "DCE2EA"), s, 0.7)

    def _zeile_antwort(self, p: QPainter) -> None:
        s, w, autor = self._s, self.width(), self.antwort.get("autor", "")
        f, _fm, mitte, base = self._zeilenschrift()
        fc, farbe = gta_schrift(11.5 * s, "kopf"), autor_farbe(autor)
        fmc, t = QFontMetricsF(fc), "↩ " + ue("ANTWORT AN")
        chip = QRectF(6 * s, mitte - fmc.height() / 2 - 2 * s, fmc.horizontalAdvance(t) + 14 * s, fmc.height() + 4 * s)
        pille_malen(p, chip, farbe, hell(farbe, 0.4).name()[1:], 235)
        schrift(p, chip.left() + 7 * s, mitte + (fmc.ascent() - fmc.descent()) / 2, t, fc, "0B1220")
        x = chip.right() + 8 * s
        name = _T(x, base, autor, gta_schrift(14 * s, "fett"), farbe, verlauf=namensverlauf(autor) or farbe)
        text_malen(p, name, s, 0.8)
        x += name.breite + 8 * s
        schnipsel = " ".join(z for z in (self.antwort.get("text") or []) if not ist_einladung(z))
        if not schnipsel or x >= w - 30 * s:
            return
        for t in zitat_teile("„" + schnipsel + "“", x, base, f, "C3CBD6", w - x - 6 * s, self.antwort.get("id", "")):
            if t[0] == "t":
                text_malen(p, t[1], s, 0.7)
                continue
            img = self._smiley_bild(t[2], round(t[1].width() * self.devicePixelRatioF()))
            if img is not None:
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                p.drawImage(t[1], img)

    def _zeile_tasten(self, p: QPainter, tafel: bool) -> None:
        """Wunsch 20.12.: nur was wirklich geht, als kleine Tasten-Chips + Wort – mittig, nie abgeschnitten (passt es nicht,
        fällt der letzte Hinweis weg statt mit „…“ zu enden)"""
        s, w = self._s, self.width()
        f, fm, mitte, base = self._zeilenschrift()
        fk = gta_schrift(12 * s, "fett")
        fmk = QFontMetricsF(fk)
        luecke, innen, nach = 14 * s, 7 * s, 5 * s
        teile = [("Esc", ue("schließen"))] if not self.chat else [(ue("Klick"), ue("einfügen")), ("Enter", ue("senden")), ("Esc", ue("schließen"))] if tafel else \
            [("↑ ↓", ue("antworten")), ("@ + Tab", ue("erwähnen")), (ue("Mausrad"), ue("scrollen"))]

        def breite() -> float:
            return sum(fmk.horizontalAdvance(k) + 2 * innen + nach + fm.horizontalAdvance(wort) for k, wort in teile) \
                + luecke * (len(teile) - 1)
        while len(teile) > 1 and breite() > w - 20 * s:
            teile.pop()
        x, hoch = max(10 * s, (w - breite()) / 2), fmk.height() + 3 * s
        for k, wort in teile:
            r = QRectF(x, mitte - hoch / 2, fmk.horizontalAdvance(k) + 2 * innen, hoch)
            p.setPen(QPen(QColor(255, 255, 255, 70), 1.0 * s))
            p.setBrush(QColor(14, 17, 24, 200))
            p.drawRoundedRect(r, 5 * s, 5 * s)
            schrift(p, r.left() + innen, mitte + (fmk.ascent() - fmk.descent()) / 2, k, fk, "F1F4F8")
            x = r.right() + nach
            t = _T(x, base, wort, f, "DCE2EA")
            text_malen(p, t, s, 0.7)
            x += t.breite + luecke


# --- Karte bei T (Wunsch 18.12.) -----------------------------------------------------------------------------------
class KartenLeiste(_Zeiger, QWidget):
    """Dünne Glas-Leiste über der Karte (Wunsch 20.12.): „📌 Minimap“ (an = was du bei T zuletzt auf der Karte siehst,
    steht danach als Minimap über GTA), „✂ Ausschnitt“ (Minimap-Ausschnitt per Rahmen) und ein schmaler Griff zum
    Verschieben. Nimmt nie den Fokus – Klicks gehen trotzdem (WS_EX_NOACTIVATE)."""

    def __init__(self, klick):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("GTA Hub Karte")
        self.setMouseTracking(True)
        self.klick = klick
        self._s = 1.0
        self._hover = ""
        self._felder = []
        self.hinweis = ""
        self.ziehen = None               # ziehen(art, dx, dy): "start" / "bewegen" / "ende" – der Hub verschiebt die Karte
        self._zug = None

    def ueber(self, x: int, y: int, b: int, s: float) -> None:
        # Wunsch 20.12.: schlank und schick statt klobig – eine dünne Glas-Leiste
        self._s = s
        h = round(24 * s)
        self.setGeometry(x, y - h - round(5 * s), b, h)

    def _schrift(self):
        return gta_schrift(12.5 * self._s, "fett")

    def _bauen(self) -> list:
        s, h = self._s, self.height()
        fm = QFontMetricsF(self._schrift())
        an = getattr(self, "minimap_an", False)
        aus = getattr(self, "ausschnitt_an", False)
        breite = lambda *ts: max(fm.horizontalAdvance(ue(x)) for x in ts) + 22 * s   # noqa: E731
        pin = ue("📌  Angeheftet") if an else ue("📌  Minimap")
        if an and self._hover == "pin":
            pin = ue("✕  Lösen")
        x = 0.0
        b = breite("📌  Angeheftet", "📌  Minimap", "✕  Lösen")
        felder = [("pin", QRectF(x, 0, b, h), pin)]
        x += b + 5 * s
        # Wunsch 20.12.: Minimap-Ausschnitt auch bei T (der sichtbare Bereich nur im Hub)
        b = breite("✓  Übernehmen", "✂  Ausschnitt")
        felder.append(("aus", QRectF(x, 0, b, h), ue("✓  Übernehmen") if aus else ue("✂  Ausschnitt")))
        x += b + 5 * s
        if aus:
            felder.append(("abbr", QRectF(x, 0, h, h), "✕"))
            x += h + 5 * s
        if x < self.width() - 30 * s:                    # Rest: dünner Griff zum Verschieben der Karte
            felder.append(("ziehen", QRectF(x, 0, self.width() - x, h), ""))
        return felder

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s, f = self._s, self._schrift()
        fm = QFontMetricsF(f)
        self._felder = self._bauen()
        an = getattr(self, "minimap_an", False)
        aus = getattr(self, "ausschnitt_an", False)
        for k, r, t in self._felder:
            hov = self._hover == k
            if k == "ziehen":
                # dünne Glas-Schiene mit Griff-Punkten in der Mitte; Hinweise klein daneben
                zug = hov or self._zug is not None
                sch = QRectF(r.left(), r.center().y() - r.height() * 0.32, r.width(), r.height() * 0.64)
                p.setPen(QPen(farbe_a(WEISS, 60 if zug else 30), 1))
                p.setBrush(farbe_a("0F1319", 185 if zug else 120))
                p.drawRoundedRect(sch, sch.height() / 2, sch.height() / 2)
                d = 4.2 * s
                mx, my = (sch.right() - 2 * d - 12 * s, sch.center().y()) if self.hinweis else (sch.center().x(), sch.center().y())
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(farbe_a(TUERKIS if zug else "C3CBD6", 235 if zug else 170))
                for i in range(-2, 3):
                    for j in (-0.5, 0.5):
                        p.drawEllipse(QPointF(mx + i * d, my + j * d), 1.15 * s, 1.15 * s)
                if self.hinweis:
                    fk = gta_schrift(11.5 * s)
                    fmk = QFontMetricsF(fk)
                    platz = mx - 3 * d - sch.left() - 22 * s
                    t2 = fmk.elidedText(self.hinweis, Qt.TextElideMode.ElideRight, platz)
                    if t2:
                        schrift(p, sch.left() + 12 * s,
                                sch.top() + (sch.height() + fmk.ascent() - fmk.descent()) / 2, t2, fk,
                                GRUEN if t2.startswith("✓") else "DCE2EA")
                continue
            rand = farbe_a(WEISS, 45)
            if k == "pin" and an:                        # angeheftet: türkis (klebt); drüberfahren rot = „lösen“
                g1, g2, schr, rand = ("F0603A", "C2410C", WEISS, None) if hov else (TUERKIS, hell(TUERKIS, 0.3).name()[1:],
                                                                                    "0B1220", None)
            elif k == "aus" and aus:                     # Rahmen offen: grün = übernehmen
                g1, g2, schr, rand = GRUEN, hell(GRUEN, 0.3).name()[1:], "0B1220", None
            else:                                        # Glas
                g1 = g2 = "262C37" if hov else "0F1319"
                schr = WEISS
            grad = QLinearGradient(r.left(), 0, r.right(), 0)
            grad.setColorAt(0, farbe_a(g1, 225))
            grad.setColorAt(1, farbe_a(g2, 225))
            p.setPen(QPen(rand, 1) if rand else Qt.PenStyle.NoPen)
            p.setBrush(QBrush(grad))
            rr = r.adjusted(0.5, 0.5, -0.5, -0.5)
            p.drawRoundedRect(rr, rr.height() / 2, rr.height() / 2)
            tx = r.center().x() - fm.horizontalAdvance(t) / 2
            schrift(p, tx, r.top() + (r.height() + fm.ascent() - fm.descent()) / 2, t, f, schr)
        p.end()

    def _wo(self, pos) -> str:
        return next((k for k, r, _t in self._felder if r.contains(pos)), "")

    def mouseMoveEvent(self, e) -> None:
        if self._zug is not None:
            g = e.globalPosition()
            if self.ziehen:
                self.ziehen("bewegen", round(g.x() - self._zug.x()), round(g.y() - self._zug.y()))
            return
        h = self._wo(e.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.SizeAllCursor if h == "ziehen" else
                           Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e) -> None:
        if self._zug is None:
            self._hover = ""
            self.update()

    def mousePressEvent(self, e) -> None:
        k = self._wo(e.position())
        if k == "ziehen":
            self._zug = e.globalPosition()
            if self.ziehen:
                self.ziehen("start", 0, 0)
        elif k:
            self.klick(k)

    def mouseReleaseEvent(self, e) -> None:
        if self._zug is not None:
            self._zug = None
            if self.ziehen:
                self.ziehen("ende", 0, 0)
            self.update()


class KartenGriff(_Zeiger, QWidget):
    """Ecke unten rechts an der Karte: ziehen = Karte größer/kleiner (Wunsch 18.12.). Nimmt nie den Fokus."""

    def __init__(self, ziehen):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("GTA Hub Karte")
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.ziehen = ziehen
        self._zug = None

    def an_ecke(self, x: int, y: int, b: int, h: int, s: float) -> None:
        g = round(26 * s)
        self.setGeometry(x + b - g, y + h - g, g, g)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe_a("1B1F27", 200))
        weg = QPainterPath()
        weg.moveTo(w, 0)
        weg.lineTo(w, w)
        weg.lineTo(0, w)
        weg.closeSubpath()
        p.drawPath(weg)
        p.setPen(QPen(farbe_a(TUERKIS, 230 if self._zug else 170), max(1.5, w / 14)))
        for k in (0.35, 0.6, 0.85):
            p.drawLine(QPointF(w * k, w - 3), QPointF(w - 3, w * k))
        p.end()

    def mousePressEvent(self, e) -> None:
        self._zug = e.globalPosition()
        self.ziehen("start", 0, 0)
        self.update()

    def mouseMoveEvent(self, e) -> None:
        if self._zug is not None:
            g = e.globalPosition()
            self.ziehen("groesse", round(g.x() - self._zug.x()), round(g.y() - self._zug.y()))

    def mouseReleaseEvent(self, e) -> None:
        if self._zug is not None:
            self._zug = None
            self.ziehen("ende", 0, 0)
            self.update()


class Minimap(QWidget):
    """Angeheftetes Bild der Karte über GTA – klickt durch, nimmt nie den Fokus (wie der Chat)."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("GTA Hub Minimap")
        self.bild = None
        self._geo = None

    def laden(self, datei: str) -> bool:
        from PySide6.QtGui import QPixmap
        pm = QPixmap(datei)
        self.bild = pm if not pm.isNull() else None
        self._geo = None
        self.update()
        return self.bild is not None

    def platzieren(self, r, lage) -> None:
        if self.bild is None:
            return
        x, y, b, h = r
        w = int(b * lage[2])
        hh = int(w * self.bild.height() / max(1, self.bild.width()))
        hh = min(hh, int(h * 0.6))
        geo = (x + int(b * lage[0]), y + int(h * lage[1]), w, hh)
        if geo != self._geo:
            self._geo = geo
            self.setGeometry(*geo)
            self.update()

    def paintEvent(self, e) -> None:
        if self.bild is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        weg = QPainterPath()
        weg.addRoundedRect(r, 8, 8)
        p.setClipPath(weg)
        p.setOpacity(0.93)
        p.drawPixmap(r, self.bild, QRectF(self.bild.rect()))
        p.setClipping(False)
        p.setOpacity(1.0)
        p.setPen(QPen(farbe_a(WEISS, 90), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 8, 8)
        p.end()


class KartenHalter(_Zeiger, QWidget):
    """Rahmen für die Karte bei T (Wunsch 18.12.): die Karte steckt als Kind darin, alles außerhalb (Titelleiste,
    Kopf/Fuß der Seite) wird abgeschnitten. Nimmt nie den Fokus – Klicks/Mausrad gehen an die Karte."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.setWindowTitle("GTA Hub Karte")
        self.setStyleSheet("background:#1b1b1b;")
        self.resize(400, 300)

    def hwnd(self) -> int:
        h = int(self.winId())
        ex = winapi.ex_style(h)
        if not ex & 0x08000000:
            winapi.ex_style_setzen(h, ex | 0x08000000 | 0x80)          # NOACTIVATE, TOOLWINDOW
        return h


class InfoMeldung(QWidget):
    """Wunsch 20.12.: Hinweise des Hubs nie mehr als Text am Mauszeiger – ist GTA vorne, kommt eine Karte im Stil der
    Commend-Meldung: dunkles Glas, Verlaufsrahmen Türkis → Blau, „i“-Abzeichen, bis zu 3 Zeilen Text. Oben mittig
    unter der Commend-Karte, blendet weich ein und aus, klickt durch, nimmt nie den Fokus."""
    EIN, AUS = 220, 380              # ms
    OBEN = 0.085

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("GTA Hub Hinweis")
        self.zeilen, self._s, self._seit, self._stehen = [], 1.0, 0.0, 2500
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._uhr.timeout.connect(self._tick)

    def _fonts(self):
        s = self._s
        return gta_schrift(13 * s, "kopf"), gta_schrift(17 * s, "fett")

    def zeigen(self, r, text: str, ms: int = 2500, unter: int = 0) -> None:
        """r = GTA-Innenbereich (x, y, b, h); unter = so weit tiefer (Platz für eine Commend-Karte darüber)."""
        x, y, b, h = r
        s = max(0.7, h / 1080)
        self._s = s
        _fk, ft = self._fonts()
        fm = QFontMetricsF(ft)
        platz = min(b * 0.36, 620 * s)
        zeilen = []
        for absatz in str(text).split("\n"):
            zeilen += [z for _x, z in umbrechen_text(absatz, fm, platz)] or [""]
        if len(zeilen) > 3:
            zeilen = zeilen[:3]
            zeilen[-1] = fm.elidedText(zeilen[-1] + " …", Qt.TextElideMode.ElideRight, platz)
        self.zeilen = zeilen
        breite = int(max(300 * s, max(fm.horizontalAdvance(z) for z in zeilen) + 100 * s))
        hoehe = int(56 * s + len(zeilen) * fm.height())
        self.setGeometry(x + (b - breite) // 2, y + int(h * self.OBEN) + unter, breite, hoehe)
        self._stehen = max(1200, int(ms) + 400)          # in GTA etwas länger – man liest es aus dem Augenwinkel
        self._seit = clock.jetzt()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._uhr.start(16)
        self.update()

    def _tick(self) -> None:
        t = clock.jetzt() - self._seit
        if t < self.EIN:
            a = 1 - (1 - t / self.EIN) ** 3
        elif t < self.EIN + self._stehen:
            a = 1.0
        elif t < self.EIN + self._stehen + self.AUS:
            a = 1 - (t - self.EIN - self._stehen) / self.AUS
        else:
            self._uhr.stop()
            self.hide()
            return
        self.setWindowOpacity(a)
        self.update()

    def paintEvent(self, e) -> None:
        s = self._s
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        t = clock.jetzt() - self._seit
        heben = (1 - min(1.0, t / self.EIN)) ** 3 * 8 * s
        r = QRectF(3 * s, 3 * s - heben, self.width() - 6 * s, self.height() - 6 * s)
        rund = 14 * s
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, QColor(*KARTE_GLAS[0]))        # 1.1.29: Glas im Hub-Thema
        g.setColorAt(1, QColor(*KARTE_GLAS[1]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, rund, rund)
        schein = QLinearGradient(r.left(), 0, r.left() + r.width() * 0.5, 0)
        schein.setColorAt(0, farbe_a(PETROL, 34))
        schein.setColorAt(1, farbe_a(PETROL, 0))
        p.setBrush(QBrush(schein))
        p.drawRoundedRect(r, rund, rund)
        rg = QLinearGradient(r.left(), 0, r.right(), 0)
        rg.setColorAt(0, farbe_a(PETROL, 230))
        rg.setColorAt(1, farbe_a(PETROL2, 170))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QBrush(rg), max(1.5, 2.0 * s)))
        p.drawRoundedRect(r, rund, rund)
        # Abzeichen: Kreis mit „i“
        d = 30 * s
        kreis = QRectF(r.left() + 16 * s, r.top() + 14 * s, d, d)
        kg = QLinearGradient(kreis.topLeft(), kreis.bottomRight())
        kg.setColorAt(0, farbe_a(PETROL, 255))
        kg.setColorAt(1, farbe_a(PETROL2, 255))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(kg))
        p.drawEllipse(kreis)
        stift = QPen(QColor("#FFFFFF"), max(2.0, 3.4 * s))
        stift.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(stift)
        cx, cy = kreis.center().x(), kreis.center().y()
        p.drawLine(QPointF(cx, cy - 1 * s), QPointF(cx, cy + 7 * s))
        p.drawPoint(QPointF(cx, cy - 7 * s))
        fk, ft = self._fonts()
        x = kreis.right() + 14 * s
        tk = _T(x, r.top() + 16 * s + QFontMetricsF(fk).ascent(), "GTA HUB", fk, WEISS, verlauf=PETROL)
        text_malen(p, tk, s, 0.7)
        fm = QFontMetricsF(ft)
        y = r.top() + 26 * s + QFontMetricsF(fk).height() + fm.ascent()
        for z in self.zeilen:
            schrift(p, x, y, z, ft, "E3E8EE")
            y += fm.height()
        p.end()


def umbrechen_text(text: str, fm: QFontMetricsF, breite: float) -> list:
    """Einfacher Wort-Umbruch -> [(0, Zeile), …]."""
    zeilen, z = [], ""
    for w in text.split(" "):
        probe = (z + " " + w) if z else w
        if z and fm.horizontalAdvance(probe) > breite:
            zeilen.append((0, z))
            z = w
        else:
            z = probe
    if z:
        zeilen.append((0, z))
    return zeilen


class CommendMeldung(QWidget):
    """Wunsch 20.12.: Ergebnis von F11 / „Crew commenden“ als Karte über GTA – oben mittig, mit Rahmen statt nur
    grünem Text. Gesendet = grün-türkiser Verlaufsrahmen mit ✓, sonst ein ruhiger grauer Rahmen. Blendet weich ein,
    bleibt kurz stehen und blendet wieder aus. Klickt durch und nimmt nie den Fokus."""
    EIN, AUS = 280, 450              # ms
    STEHEN_OK, STEHEN_NEIN = 4500, 6000
    OBEN = 0.085                     # Abstand oben (Anteil der GTA-Höhe) – unter der Missionsanzeige oben

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("GTA Hub Commend")
        self.ok, self.titel, self.text = True, "", ""
        self._quelle = None
        self._frist = 0.0
        self._s, self._seit, self._stehen = 1.0, 0.0, self.STEHEN_OK
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._uhr.timeout.connect(self._tick)

    LADEN_MAX = 90000                # ms: so lange dreht die Schnecke höchstens (falls nie ein Ergebnis kommt)

    def laden(self, r, titel: str, text: str, quelle=None, laeuft=None, ohne_ende: bool = False) -> None:
        """Wunsch 21.12.: während des Commendens dieselbe Karte mit drehender Schnecke – man sieht, dass etwas passiert.
        quelle() liefert laufend die zweite Zeile (was gerade passiert). Das Ergebnis (zeigen) ersetzt sie nahtlos."""
        self._quelle, self._laeuft, self._aus_seit, self._frist = quelle, laeuft, 0.0, 0.0
        self._karte(r, None, titel, text, float("inf") if ohne_ende else self.LADEN_MAX)

    def weg(self) -> None:
        """Sofort weg (GTA ist nicht mehr vorne)."""
        self._uhr.stop()
        self.hide()

    def zeigen(self, r, ok: bool, titel: str, text: str, frist: float = 0.0) -> None:
        """r = GTA-Innenbereich (x, y, b, h). frist (ms, 1.1.44): so lange gilt ein Angebot („F10 nochmal …“) – die
        Karte steht genau so lange, im Abzeichen läuft ein Ring mit den restlichen Sekunden herunter."""
        self._quelle, self._frist = None, max(0.0, frist)
        self._karte(r, ok, titel, text, self._frist or (self.STEHEN_OK if ok else self.STEHEN_NEIN))

    def _karte(self, r, ok, titel: str, text: str, stehen: float) -> None:
        x, y, b, h = r
        s = max(0.7, h / 1080)
        # 1.1.80: steht schon eine Karte da (Schnecke, „F10 nochmal …“), nahtlos austauschen statt neu einblenden
        lief = self.isVisible() and self._uhr.isActive() and (self.ok is None or self.windowOpacity() > 0.95)
        self.ok, self.titel, self.text, self._s = ok, titel, text, s
        fk, ft = gta_schrift(25 * s, "kopf"), gta_schrift(17 * s, "fett")
        breite = max(QFontMetricsF(fk).horizontalAdvance(titel.upper()) + 8 * s,
                     min(QFontMetricsF(ft).horizontalAdvance(text), b * 0.42)) + 112 * s
        breite = int(max(330 * s, min(breite, b * 0.5)))
        if ok is None:                                # Schnecke: Platz für die wechselnden Schritte (Wunsch 21.12.)
            breite = max(breite, int(min(b * 0.34, 560 * s)))
        hoehe = int(86 * s)
        if lief:                                      # Schnecke lief schon: nicht schmaler werden, nicht neu einblenden
            breite = max(breite, self.width())
        self.setGeometry(x + (b - breite) // 2, y + int(h * self.OBEN), breite, hoehe)
        self._stehen = stehen
        self._seit = clock.jetzt() - (self.EIN if lief else 0)
        if not lief:
            self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._uhr.start(16)
        self.update()

    def _tick(self) -> None:
        if self.ok is None and getattr(self, "_laeuft", None) is not None:
            try:                                         # Lauf ohne Ergebnis zu Ende: kurz warten, dann ausblenden
                fertig = not self._laeuft()
            except Exception:
                fertig = True
            if not fertig:
                self._aus_seit = 0.0
            elif not self._aus_seit:
                self._aus_seit = clock.jetzt()
            elif clock.jetzt() - self._aus_seit > 1500:
                self._laeuft = None
                self._stehen = max(0.0, clock.jetzt() - self._seit - self.EIN)
        t = clock.jetzt() - self._seit
        if t < self.EIN:
            a = t / self.EIN
            a = 1 - (1 - a) ** 3                              # weich auslaufend
        elif t < self.EIN + self._stehen:
            a = 1.0
        elif t < self.EIN + self._stehen + self.AUS:
            a = 1 - (t - self.EIN - self._stehen) / self.AUS
        else:
            self._uhr.stop()
            self.hide()
            return
        self.setWindowOpacity(a)
        self.update()

    def paintEvent(self, e) -> None:
        s = self._s
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        t = clock.jetzt() - self._seit
        heben = (1 - min(1.0, t / self.EIN)) ** 3 * 10 * s   # gleitet beim Einblenden ein Stück von oben herein
        r = QRectF(3 * s, 3 * s - heben, self.width() - 6 * s, self.height() - 6 * s)
        laedt = self.ok is None
        if laedt and self._quelle is not None:
            try:
                self.text = self._quelle() or self.text
            except Exception:
                pass
        # Blau: laden Türkis -> Blau, Erfolg Grün -> Türkis, sonst grau. 1.1.36 Nachtgrün genauso aufgebaut:
        # Rahmen immer der Hub-Verlauf Mint -> Türkis, Erfolg zeigt ein grünes Abzeichen und einen Schein.
        if KARTE_NACHT:
            rahmen = (PETROL, PETROL2) if laedt or self.ok else KARTE_GRAU
            zeichen = (PETROL, PETROL2) if laedt else (OK1, OK2) if self.ok else rahmen
        else:
            rahmen = zeichen = (TUERKIS, BLAU) if laedt else (GRUEN, TUERKIS) if self.ok else KARTE_GRAU
        self._glas(p, r, rahmen, zeichen[0])
        d = 46 * s
        kreis = QRectF(r.left() + 20 * s, r.center().y() - d / 2, d, d)
        if laedt:
            self._laden(p, kreis)
        elif self._frist:
            self._ring(p, kreis, max(0.0, self._frist - max(0.0, t - self.EIN)))
        else:
            self._abzeichen(p, kreis, zeichen)

        # Text: Titel groß in Großbuchstaben, darunter Namen bzw. Grund
        x = kreis.right() + 18 * s
        platz = r.right() - x - 20 * s
        fk, ft = gta_schrift(25 * s, "kopf"), gta_schrift(17 * s, "fett")
        titel = QFontMetricsF(fk).elidedText(self.titel.upper(), Qt.TextElideMode.ElideRight, platz)
        text = QFontMetricsF(ft).elidedText(self.text, Qt.TextElideMode.ElideRight, platz)
        text_malen(p, _T(x, r.center().y() - 3 * s, titel, fk, WEISS, verlauf=zeichen[0] if self.ok or laedt else None), s, 0.8)
        schrift(p, x, r.center().y() + 21 * s, text, ft, KARTE_TEXT if self.ok or laedt else GRAU)
        p.end()

    def _glas(self, p: QPainter, r: QRectF, rahmen: tuple, schein_farbe: str) -> None:
        """Glas: dunkles Petrol, leicht durchscheinend, oben ein Hauch heller; Rahmen im Verlauf, bei Erfolg ein sanfter
        Farbschein von links."""
        s, rund = self._s, 16 * self._s
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        g.setColorAt(0, QColor(*KARTE_GLAS[0]))
        g.setColorAt(1, QColor(*KARTE_GLAS[1]))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, rund, rund)
        if self.ok:
            schein = QLinearGradient(r.left(), 0, r.left() + r.width() * 0.6, 0)
            schein.setColorAt(0, farbe_a(schein_farbe, 46))
            schein.setColorAt(1, farbe_a(schein_farbe, 0))
            p.setBrush(QBrush(schein))
            p.drawRoundedRect(r, rund, rund)
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, farbe_a(rahmen[0], 235))
        g.setColorAt(1, farbe_a(rahmen[1], 200 if self.ok else 150))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QBrush(g), max(1.5, 2.0 * s)))
        p.drawRoundedRect(r, rund, rund)

    def _laden(self, p: QPainter, kreis: QRectF) -> None:
        """Schnecke: dunkler Kreis, ein Bogen im Verlauf dreht sich"""
        s = self._s
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawEllipse(kreis)
        w = -(clock.jetzt() * 0.36) % 360
        g = QConicalGradient(kreis.center(), w)
        g.setColorAt(0, farbe_a(PETROL, 255))
        g.setColorAt(0.65, farbe_a(PETROL2, 140))
        g.setColorAt(1, farbe_a(PETROL2, 0))
        p.setPen(QPen(QBrush(g), max(2.5, 4.4 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(kreis.adjusted(5 * s, 5 * s, -5 * s, -5 * s), int(w * 16), 270 * 16)

    def _ring(self, p: QPainter, kreis: QRectF, rest: float) -> None:
        """1.1.44: Angebot mit Frist – der Ring läuft herunter, in der Mitte die Sekunden"""
        s, anteil = self._s, rest / self._frist
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 16))
        p.drawEllipse(kreis)
        ib = kreis.adjusted(4 * s, 4 * s, -4 * s, -4 * s)
        p.setPen(QPen(QColor(255, 255, 255, 30), max(2.0, 3.6 * s)))
        p.drawEllipse(ib)
        g = QLinearGradient(ib.topLeft(), ib.bottomRight())
        g.setColorAt(0, farbe_a(PETROL, 255))
        g.setColorAt(1, farbe_a(PETROL2, 255))
        p.setPen(QPen(QBrush(g), max(2.5, 4.0 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if anteil > 0.004:
            p.drawArc(ib, 90 * 16, int(anteil * 360 * 16))   # von 12 Uhr aus, schrumpft im Uhrzeigersinn
        f = gta_schrift(17 * s, "kopf")
        fm, zahl = QFontMetricsF(f), str(math.ceil(rest / 1000))
        schrift(p, kreis.center().x() - fm.horizontalAdvance(zahl) / 2,
                kreis.center().y() + (fm.ascent() - fm.descent()) / 2, zahl, f, "FFFFFF")

    def _abzeichen(self, p: QPainter, kreis: QRectF, farben: tuple) -> None:
        """Kreis mit ✓ (geklappt) oder –"""
        s, m = self._s, kreis.center()
        g = QLinearGradient(kreis.topLeft(), kreis.bottomRight())
        g.setColorAt(0, farbe_a(farben[0], 255))
        g.setColorAt(1, farbe_a(farben[1], 255))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(kreis)
        p.setPen(QPen(QColor("#FFFFFF"), max(2.5, 4.2 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if self.ok:
            haken = QPainterPath(QPointF(m.x() - 10 * s, m.y() + 1 * s))
            haken.lineTo(m.x() - 3 * s, m.y() + 8 * s)
            haken.lineTo(m.x() + 11 * s, m.y() - 8 * s)
            p.drawPath(haken)
        else:
            p.drawLine(QPointF(m.x() - 9 * s, m.y()), QPointF(m.x() + 9 * s, m.y()))
