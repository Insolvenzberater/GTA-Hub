"""Anruf in GTA erkennen und wegdrücken (Wunsch 31.12.): Nach Verkäufen oder einfach so ruft jemand an. Der Anruf frisst die
erste Rücktaste, und bis das Handy wieder weg ist, geht es nicht neu auf – Skripte tippten dann ins Leere.

Erkannt wird ohne Text, also in jeder Sprache: unten rechts der rote Hörer und darüber das große Frucht-Logo. Am normal
offenen Handy sitzt dort ein roter Pfeil, der ist höher als breit. Der eigene Anruf beim Mechaniker sieht genauso aus –
darum nur nachsehen, bevor ein Skript das Handy selbst benutzt."""
import cv2
import numpy as np

from . import clock, vision
from .log import protokoll

HOCH = 900                       # auf diese Bildhöhe gerechnet stimmen die Maße unten
LOGO_AB = 0.55                   # Übereinstimmung mit dem Logo, 1 = gleich
WEG_MAX = 5000                   # ms: so lange höchstens wegdrücken
RUHE = 600                       # ms: danach ist das Handy ganz unten und geht wieder auf


def _logo() -> np.ndarray:
    """Frucht-Logo des Anruf-Bildschirms, grob nachgezeichnet: zwei Kugeln in einer Schale, darüber ein Blatt."""
    b = np.full((112, 104), 255, np.uint8)
    for x in (33, 71):
        cv2.circle(b, (x, 40), 20, 0, -1)
    cv2.ellipse(b, (52, 59), (45, 45), 0, 0, 180, 0, -1)
    cv2.ellipse(b, (76, 14), (24, 7), -15, 0, 360, 0, -1)
    return cv2.GaussianBlur(b, (5, 5), 0)


_LOGO = _logo()


def anruf(bgr) -> bool:
    """Ist gerade ein Anruf auf dem GTA-Handy (klingelt oder läuft)?"""
    if bgr is None or not bgr.size:
        return False
    h, w = bgr.shape[:2]
    x0, y0 = int(w * .4), int(h * .6)
    f = HOCH / h
    b = cv2.resize(bgr[y0:, x0:, :3], None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
    oben = int(HOCH * .24)                             # Hörer: nur im untersten Streifen
    s = b[oben:].astype(np.int16)
    rot = ((s[:, :, 2] > 110) & (s[:, :, 2] - s[:, :, 1] > 70) & (s[:, :, 2] - s[:, :, 0] > 70)).astype(np.uint8)
    if not rot.any():
        return False
    rot = cv2.dilate(rot, np.ones((3, 3), np.uint8))   # die Enden des Hörers hängen nur lose am Bogen
    _n, _l, teile, _m = cv2.connectedComponentsWithStats(rot)
    for x, y, br, ho, _f in teile[1:]:
        if 17 <= br <= 32 and 8 <= ho <= 18 and br >= 1.4 * ho:
            mx, my = x + br // 2, oben + y + ho // 2
            feld = b[max(0, my - 155):max(0, my - 25), max(0, mx - 130):max(0, mx + 10)]
            if feld.shape[0] > _LOGO.shape[0] and feld.shape[1] > _LOGO.shape[1] and \
                    float(cv2.matchTemplate(feld.max(axis=2), _LOGO, cv2.TM_CCOEFF_NORMED).max()) >= LOGO_AB:
                return True
    return False


def wegdruecken(g, zurueck, weiter=lambda: True) -> bool:
    """Klingelt oder läuft ein Anruf: Rücktaste (zurueck()), bis er weg ist, und warten, bis das Handy unten ist.
    Ohne Anruf kostet es nur ein Bild. -> True, wenn einer weggedrückt wurde."""
    def da() -> bool:
        a = vision.fenster(g) if g else None
        return a is not None and anruf(a.bgra)
    if not da():
        return False
    ende = clock.jetzt() + WEG_MAX
    while weiter() and clock.jetzt() < ende:
        zurueck()
        clock.schlafen(400)
        if not da():
            clock.schlafen(RUHE)
            protokoll("GTA-Handy: Anruf weggedrückt")
            return True
    protokoll("GTA-Handy: Anruf ließ sich nicht wegdrücken")
    return True
