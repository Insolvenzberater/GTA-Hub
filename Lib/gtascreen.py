"""Was zeigt GTA gerade? – unabhängig von Auflösung, Seitenverhältnis und Bildschirmtyp (25.12.).

Bis 1.2 suchte der GTA-Start kleine Bildschnipsel, die nur bei 1920×1080 stimmten; GTA musste dafür extra
umgestellt werden. Jetzt:
  leiste()  – die grüne Lebensleiste unter der Minimap: Farbe und Lage im Verhältnis zur Bildhöhe
  Sicht     – alle Texte im Bild (Windows-Texterkennung) und welche davon weiß hinterlegt = markiert sind
Gemessen an 1024×768; die Leiste ist überall 0,123 × Bildhöhe breit (1024×768: 94 px, 1920×1080: 133 px).
"""
import re

import cv2
import numpy as np

from . import ocr

LEISTE = (77, 145, 77)           # B, G, R der vollen Lebensleiste
LEISTE_TOL = 24
HOEHE_MAX = 1080                 # größere Bilder vor der Texterkennung verkleinern (schneller, liest gleich gut)


def leiste(bgr) -> bool:
    """Ist die Lebensleiste zu sehen? (= man steht in der Spielwelt, kein Ladebildschirm, kein Menü)"""
    if bgr is None or not bgr.size:
        return False
    h, w = bgr.shape[:2]
    feld = bgr[int(h * .88):, :int(w * .45), :3].astype(np.int16)
    m = (np.abs(feld - np.array(LEISTE, np.int16)) <= LEISTE_TOL).all(axis=2)
    n = m.sum(axis=1)
    zeilen = 0
    for y in np.where(n >= max(8, h * .05))[0]:
        xs = np.where(m[y])[0]
        if xs[-1] - xs[0] + 1 <= n[y] * 1.2 and n[y] <= h * .16:      # am Stück und nicht breiter als die Leiste
            zeilen += 1
    return 2 <= zeilen <= max(4, h * .02)                              # dünner Streifen, keine grüne Fläche


class Sicht:
    """Ein gelesenes Bild: zeilen = [(Text, x, y, b, h, markiert)], Lage als Anteil von Bildbreite/-höhe."""

    def __init__(self, bgr):
        self.bgr = bgr
        self.zeilen = []
        self.gelesen = False
        if bgr is None or not bgr.size:
            return
        b = bgr[:, :, :3]
        if b.shape[0] > HOEHE_MAX:
            f = HOEHE_MAX / b.shape[0]
            b = cv2.resize(b, (round(b.shape[1] * f), HOEHE_MAX), interpolation=cv2.INTER_AREA)
        else:
            b = b.copy()
        roh = ocr.zeilen(b)
        self.gelesen = roh is not None
        hoch, breit = b.shape[:2]
        for t, x, y, br, h in roh or []:
            x, y, br, h = int(x), int(y), int(br), int(h)
            feld = b[max(0, y - 3):y + h + 3, max(0, x - 6):x + br + 6].min(axis=2)
            an = bool(feld.size) and float(np.median(feld)) > 170       # dunkle Schrift auf weißem Balken
            self.zeilen.append((t.strip(), x / breit, y / hoch, br / breit, h / hoch, an))

    def hat(self, muster, oben: float = 0.0, unten: float = 1.0):
        """Erste Zeile, auf die muster passt (Höhe zwischen oben und unten, 0–1) oder None."""
        return next((z for z in self.zeilen if oben <= z[2] <= unten and re.search(muster, z[0], re.I)), None)

    def markiert(self, muster="", oben: float = 0.0, unten: float = 1.0):
        return next((z for z in self.zeilen if z[5] and oben <= z[2] <= unten and re.search(muster, z[0], re.I)), None)

    def text(self, n: int = 160) -> str:
        return " | ".join(z[0] for z in self.zeilen)[:n]

    def hell(self) -> float:
        return float(self.bgr[::4, ::4, :3].mean()) if self.bgr is not None and self.bgr.size else 0.0


# --- Bildschirme (Deutsch, Englisch, dazu die Wörter der anderen Spielsprachen mit lateinischer Schrift) ---
STORY = r"story|histoire|hist[oó]ria|storia|fabul"      # nicht „Store“ (Reiter im Pausenmenü)
ONLINE = r"^\W*online\W*$"
GTA_ONLINE = r"gta online|neue sitzung|new session|nouvelle session|nueva sesi|nuova sessione|nova sess"
EINLADUNG = r"einladung|invit|zaprosz"
SICHER = r"fortschritt|progres|sicher|\bsure\b|avanza"
UEBERSPRINGEN = r"^\W*(überspringen|uberspringen|skip|passer|omitir|salta|pular|pomiń)\b"


def hauptmenue(s: Sicht) -> bool:
    """Hauptmenü mit den Reitern ONLINE · GTA+ · STORY-MODUS (der Ladetext „Story-Modus wird gestartet“ steht unten)."""
    return not pausenmenue(s) and (bool(s.hat(r"online", 0, .35) and s.hat(STORY, 0, .35))
                                   or bool(s.markiert(STORY, 0, .35)))


# Rockstar-Overlay mit dem Store (echtes Geld). 26.12.2026 im Live-Test beim blinden Drücken im Pausenmenü aufgegangen.
_PREIS = re.compile(r"\d[.,]\d{2}\s*(?:€|£|\$|EUR|USD|GBP|PLN|zł)|[€£$]\s*\d+[.,]\d{2}\b", re.I)
_OVERLAY = re.compile(r"overlay\s*sch|close\s*overlay|aktivierungscode|activation\s*code", re.I)
# Wörter, die in lateinischen Spielsprachen im Pausenmenü stehen: Dann ist es lesbar, und blind wird nie gedrückt
LESBAR = r"einstellung|setting|param[eè]tr|ajust|impost|ustawien|stat|brief|karte|\bmap|carte|store|shop|sitzung|session|sesi"


def laden(s) -> bool:
    """Ist der Rockstar-Store / das Rockstar-Overlay offen? Dort darf der Hub nie etwas bestätigen."""
    t = [z[0] for z in s.zeilen]
    return any(_OVERLAY.search(x) for x in t) or sum(bool(_PREIS.search(x)) for x in t) >= 2 \
        or sum("cashcard" in x.lower().replace(" ", "") for x in t) >= 3


def pausenmenue(s: Sicht) -> str:
    """"online" / "story" = Pausenmenü offen (Titel „Grand Theft Auto Online“ bzw. „… V“), "" = nicht offen."""
    z = s.hat(r"grand\s*theft\s*auto", 0, .35)
    if not z:
        return _an_reitern(s)
    return "online" if re.search(r"online", z[0], re.I) else "story"


_REITER = r"^\W*(karte|map|mapa|carte|mappa|online|info|brief|freunde|friends|store|shop|statisti|stats|einstellungen|settings|spiel|game)"
_KARRIERE = r"^\W*(karriere|career|carri[eè]r|carrera|carreira|kariera)"


def _an_reitern(s) -> str:
    """Titel nicht zu lesen (weiße Schrift vor hellem Hintergrund, 26.12.2026 vor einer Lampe): an der Reiterleiste erkennen.
    Mindestens drei bekannte Reiter auf gleicher Höhe, einer davon weiß markiert. „Karriere“ gibt es nur in GTA Online,
    „Spiel“ nur im Story-Modus."""
    oben = [z for z in s.zeilen if .1 < z[2] < .3 and re.search(_REITER + "|" + _KARRIERE, z[0], re.I)]
    for m in (z for z in oben if z[5]):
        reihe = [z for z in oben if abs(z[2] - m[2]) < .015]
        if len(reihe) >= 3:
            if any(re.search(_KARRIERE, z[0], re.I) for z in reihe):
                return "online"
            if any(re.search(r"^\W*(spiel|game)\W*$", z[0], re.I) for z in reihe):
                return "story"
    return ""


# 1.4.2 (Bild 26.12.): „Wegen zu langer Untätigkeit aus der Sitzung geworfen. Kehre zurück zu GTA Online.“ + Fortfahren.
# Es müssen beide Wörter dastehen: warum (untätig) und was (geworfen). Außer Deutsch ist der Wortlaut geraten.
_UNTAETIG = r"unt[äa]tig|\bidl(?:e|ing)\b|ina(?:c)?ti[vf]|inattiv|bezczynn|nieaktywn"
_GEWORFEN = r"geworfen|entfernt|kicked|removed|exclu|expuls|espuls|rimoss|removid|wyrzuc|usuni"
RAUSWURF = re.compile(rf"(?:{_UNTAETIG}).{{0,90}}(?:{_GEWORFEN})|(?:{_GEWORFEN}).{{0,90}}(?:{_UNTAETIG})", re.I | re.S)
DUNKEL = 45                      # mittlere Helligkeit der schwarzen Hinweisseiten (gemessen 5)


def rausgeworfen(s: Sicht) -> bool:
    """AFK-Bildschirm: schwarze Seite, in der Mitte steht, dass GTA dich wegen Untätigkeit rausgeworfen hat. Die Warnung
    vorher steht im laufenden Spiel und zählt nicht (nicht schwarz)."""
    return s.hell() < DUNKEL and bool(RAUSWURF.search(" ".join(z[0] for z in s.zeilen if .3 < z[2] < .7)))


def rausgeworfen_bild(bgr) -> bool:
    """Dasselbe für ein rohes Bild; liest nur, wenn es überhaupt dunkel genug ist (sonst ~1 ms)."""
    if bgr is None or not bgr.size or float(bgr[::4, ::4, :3].mean()) >= DUNKEL or leiste(bgr):
        return False
    return rausgeworfen(Sicht(bgr))


def hinweisseite(s: Sicht) -> bool:
    """Schwarze Seite mit Text in der Mitte und „Ok“/„Weiter“/„Abbrechen“ unten rechts (Warnung, Verbindungsfehler,
    „Bist du sicher?“)."""
    if rausgeworfen(s):                     # „Fortfahren“ ist im kleinen Fenster manchmal nicht zu lesen
        return True
    mitte = [z for z in s.zeilen if .3 < z[2] < .7 and abs(z[1] + z[3] / 2 - .5) < .04]
    return bool(mitte) and s.hell() < 45 and any(z[2] > .9 and z[1] > .5 for z in s.zeilen) and not pausenmenue(s) \
        and not hauptmenue(s)
